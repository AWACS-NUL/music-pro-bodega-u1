"""
API interna v0 - Endpoints de OPERACIÓN para la SPA React unificada (Evaluación 4).

Complementa views_v0.py (autenticación y CRUD de productos) con:

    GET    /api/v0/dashboard/                       -> KPIs y 8 productos más críticos   (autenticado)
    GET    /api/v0/despachos/                       -> órdenes paginadas (25), ?estado=  (autenticado)
    POST   /api/v0/despachos/                       -> crea orden con sus ítems          (autenticado)
    GET    /api/v0/despachos/<id>/                  -> detalle de la orden               (autenticado)
    POST   /api/v0/despachos/<id>/despachar/        -> descuenta stock y la despacha     (Supervisor+)
    GET    /api/v0/integracion/bitacora/            -> últimos 25 registros + URL aliada (Supervisor+)
    POST   /api/v0/integracion/ejecutar/            -> delega en ClienteBodegaAliada     (Supervisor+)
                                                       (BeatPay Virtual: cuenta_propia, validar_cuenta,
                                                        transferir, estado_transferencia)
    GET    /api/v0/usuarios/                        -> cuentas paginadas (25), ?search=  (Administrador)
    POST   /api/v0/usuarios/                        -> crea cuenta (contraseña PBKDF2)   (Administrador)
    PATCH  /api/v0/usuarios/<id>/                   -> cambia rol / activa / desactiva   (Administrador)

Todas las listas usan paginación de 25 y select_related() para no saturar la memoria
con la base de datos de más de 1.000.000 de productos.
"""
import re

from django.conf import settings
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Count, F, Q, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from bodega.models import DetalleDespacho, OrdenDespacho, Producto, SucursalDestino
from .cliente_v1 import ClienteBodegaAliada
from .models import BitacoraIntegracion
from .permisos import EsAdministrador, EsSupervisor
from .views_v0 import obtener_rol
from .views_web import SISTEMA_LOCAL, como_lista

LIMITE_CRITICOS = 8
LIMITE_BITACORA = 25
LIMITE_CATALOGO_REMOTO = 100

# IDs de cuentas y movimientos de BeatPay: letras, números, guion y guion bajo (máx. 64)
PATRON_ID_REMOTO = re.compile(r'^[A-Za-z0-9_-]{1,64}$')
MODOS_TRANSFERENCIA = ('saliente', 'entrante')


def paginar(request, view, consulta, convertir):
    """Pagina la consulta (PAGE_SIZE = 25) y convierte cada objeto con la función indicada."""
    paginador = PageNumberPagination()
    pagina = paginador.paginate_queryset(consulta, request, view=view)
    return paginador.get_paginated_response([convertir(objeto) for objeto in pagina])


# ==================== DASHBOARD ====================

class DashboardView(APIView):
    """KPIs agregados: se calculan con COUNT en SQL, nunca se cargan los productos en memoria."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        # F('stock_minimo') compara dos columnas de la misma fila directamente en SQL
        criticos = Producto.objects.filter(stock_actual__lte=F('stock_minimo'))

        mas_criticos = (criticos.select_related('categoria', 'marca')
                        .order_by('stock_actual', 'id')[:LIMITE_CRITICOS])

        return Response({
            'total_productos': Producto.objects.count(),
            'productos_stock_critico': criticos.count(),
            'ordenes_pendientes': OrdenDespacho.objects.filter(estado='PENDIENTE').count(),
            'total_usuarios': User.objects.count(),
            'total_integraciones': BitacoraIntegracion.objects.count(),
            'productos_criticos': [
                {
                    'id': p.id,
                    'sku': p.codigo,
                    'nombre': p.nombre,
                    'categoria': p.categoria.nombre,
                    'marca': p.marca.nombre,
                    'stock_actual': p.stock_actual,
                    'stock_minimo': p.stock_minimo,
                }
                for p in mas_criticos
            ],
        }, status=status.HTTP_200_OK)


# ==================== ÓRDENES DE DESPACHO ====================

def orden_resumen(orden):
    """Fila del listado. total_items y total_unidades vienen del annotate de la consulta."""
    return {
        'id': orden.id,
        'numero_guia': orden.numero_guia,
        'estado': orden.estado,
        'estado_nombre': orden.get_estado_display(),
        'sucursal_id': orden.sucursal_destino_id,
        'sucursal': f'{orden.sucursal_destino.codigo_sucursal} - {orden.sucursal_destino.nombre}',
        'fecha_creacion': orden.fecha_creacion.isoformat(),
        'total_items': orden.total_items,
        'total_unidades': orden.total_unidades or 0,
    }


def orden_detalle(orden):
    """Orden completa con sus líneas (se usa con prefetch_related('detalles__producto'))."""
    return {
        'id': orden.id,
        'numero_guia': orden.numero_guia,
        'estado': orden.estado,
        'estado_nombre': orden.get_estado_display(),
        'sucursal_id': orden.sucursal_destino_id,
        'sucursal': f'{orden.sucursal_destino.codigo_sucursal} - {orden.sucursal_destino.nombre}',
        'fecha_creacion': orden.fecha_creacion.isoformat(),
        'items': [
            {
                'producto_id': d.producto_id,
                'sku': d.producto.codigo,
                'nombre': d.producto.nombre,
                'cantidad': d.cantidad_solicitada,
                'stock_actual': d.producto.stock_actual,
            }
            for d in orden.detalles.all()
        ],
    }


def buscar_orden(pk):
    """Orden con su sucursal y líneas en 3 consultas (evita N+1). Lanza 404 si no existe."""
    consulta = (OrdenDespacho.objects.select_related('sucursal_destino')
                .prefetch_related('detalles__producto'))
    return get_object_or_404(consulta, pk=pk)


class DespachoListCreateView(APIView):
    """GET listado paginado (filtro opcional ?estado=) / POST crea una orden PENDIENTE."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        ordenes = (OrdenDespacho.objects.select_related('sucursal_destino')
                   .annotate(total_items=Count('detalles'),
                             total_unidades=Sum('detalles__cantidad_solicitada'))
                   .order_by('-id'))  # -id usa la clave primaria: orden estable y rápido

        estado = request.query_params.get('estado', '').strip().upper()
        if estado:
            ordenes = ordenes.filter(estado=estado)

        return paginar(request, self, ordenes, orden_resumen)

    def post(self, request):
        datos = request.data
        errores = {}

        # 1) Cabecera: número de guía (opcional, se genera si viene vacío) y sucursal
        numero_guia = str(datos.get('numero_guia') or '').strip()
        if not numero_guia:
            numero_guia = f'INT-{timezone.now():%Y%m%d-%H%M%S%f}'
        elif len(numero_guia) > 30:
            errores['numero_guia'] = ['Máximo 30 caracteres.']

        sucursal = SucursalDestino.objects.filter(pk=datos.get('sucursal_destino') or 0).first()
        if sucursal is None:
            errores['sucursal_destino'] = ['Seleccione una sucursal de destino válida.']

        # 2) Ítems: lista de {sku, cantidad}; se valida cada línea
        items = datos.get('items')
        lineas = []
        if not isinstance(items, list) or len(items) == 0:
            errores['items'] = ['Debe agregar al menos un ítem a la orden.']
        else:
            errores_items = []
            for posicion, item in enumerate(items, start=1):
                sku = str((item or {}).get('sku', '')).strip() if isinstance(item, dict) else ''
                try:
                    cantidad = int(item.get('cantidad'))
                except (AttributeError, TypeError, ValueError):
                    cantidad = 0
                if not sku or cantidad <= 0:
                    errores_items.append(f'Ítem {posicion}: requiere SKU y cantidad entera mayor a 0.')
                    continue
                # codigo es UNIQUE: la búsqueda usa el índice aunque haya 1.000.000 de filas
                producto = Producto.objects.filter(codigo=sku).first()
                if producto is None:
                    errores_items.append(f'Ítem {posicion}: el SKU {sku} no existe.')
                    continue
                lineas.append((producto, cantidad))
            if errores_items:
                errores['items'] = errores_items

        if errores:
            return Response(errores, status=status.HTTP_400_BAD_REQUEST)

        if OrdenDespacho.objects.filter(numero_guia=numero_guia).exists():
            return Response({'detail': f'Ya existe una orden con la guía {numero_guia}.'},
                            status=status.HTTP_409_CONFLICT)

        # 3) La orden y sus líneas se guardan juntas (todo o nada). El stock NO se descuenta
        #    aquí: se descuenta al procesar el despacho (/despachar/).
        with transaction.atomic():
            orden = OrdenDespacho.objects.create(numero_guia=numero_guia, sucursal_destino=sucursal)
            for producto, cantidad in lineas:
                DetalleDespacho.objects.create(orden=orden, producto=producto, cantidad_solicitada=cantidad)

        return Response(orden_detalle(buscar_orden(orden.pk)), status=status.HTTP_201_CREATED)


class DespachoDetailView(APIView):
    """GET detalle de una orden con sus ítems (200 / 404)."""
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        return Response(orden_detalle(buscar_orden(pk)), status=status.HTTP_200_OK)


class DespacharView(APIView):
    """
    POST /api/v0/despachos/<id>/despachar/ (Supervisor o Administrador).

    - 404 si la orden no existe.
    - 409 si la orden ya no está PENDIENTE (no se puede despachar dos veces).
    - 400 si algún producto no tiene stock suficiente (no se modifica nada).
    - 200 si se descontó el stock y la orden pasó a DESPACHADO.
    """
    permission_classes = [IsAuthenticated, EsSupervisor]

    def post(self, request, pk):
        with transaction.atomic():
            # select_for_update bloquea la orden mientras se procesa (en SQLite bloquea la BD completa)
            orden = get_object_or_404(OrdenDespacho.objects.select_for_update(), pk=pk)
            if orden.estado != 'PENDIENTE':
                return Response(
                    {'detail': f'La orden {orden.numero_guia} está en estado {orden.estado} y no puede despacharse.'},
                    status=status.HTTP_409_CONFLICT,
                )

            # Se suman las cantidades por producto (una orden podría repetir un SKU)
            cantidades = {}
            for detalle in orden.detalles.all():
                cantidades[detalle.producto_id] = cantidades.get(detalle.producto_id, 0) + detalle.cantidad_solicitada

            if not cantidades:
                return Response({'detail': 'La orden no tiene ítems para despachar.'},
                                status=status.HTTP_400_BAD_REQUEST)

            # 1) Validar TODO el stock antes de modificar cualquier fila
            productos = Producto.objects.select_for_update().in_bulk(list(cantidades.keys()))
            faltantes = []
            for producto_id, cantidad in cantidades.items():
                producto = productos[producto_id]
                if producto.stock_actual < cantidad:
                    faltantes.append(
                        f'SKU {producto.codigo}: stock insuficiente '
                        f'(requerido {cantidad}, disponible {producto.stock_actual}).'
                    )
            if faltantes:
                return Response({'detail': 'Stock insuficiente para despachar la orden.', 'items': faltantes},
                                status=status.HTTP_400_BAD_REQUEST)

            # 2) Descontar con F(): la resta la hace la BD, sin condiciones de carrera
            for producto_id, cantidad in cantidades.items():
                Producto.objects.filter(pk=producto_id).update(stock_actual=F('stock_actual') - cantidad)

            orden.estado = 'DESPACHADO'
            orden.save(update_fields=['estado'])

        return Response(orden_detalle(buscar_orden(pk)), status=status.HTTP_200_OK)


# ==================== INTEGRACIÓN BILATERAL (puente hacia /api/v1/ de la aliada) ====================

def registro_bitacora(registro):
    return {
        'id': registro.id,
        'fecha': registro.fecha.isoformat(),
        'direccion': registro.direccion,
        'servicio': registro.servicio,
        'sistema_remoto': registro.sistema_remoto,
        'codigo_http': registro.codigo_http,
        'exitoso': registro.exitoso,
        'payload_enviado': registro.payload_enviado,
        'respuesta_resumen': registro.respuesta_resumen,
    }


class BitacoraIntegracionView(APIView):
    """GET últimos 25 intercambios (entrantes y salientes) + URL activa de la bodega aliada."""
    permission_classes = [IsAuthenticated, EsSupervisor]

    def get(self, request):
        registros = BitacoraIntegracion.objects.order_by('-fecha')

        direccion = request.query_params.get('direccion', '').strip()
        if direccion in ('entrante', 'saliente'):
            registros = registros.filter(direccion=direccion)

        return Response({
            'partner_api_url': settings.PARTNER_API_URL,
            'registros': [registro_bitacora(r) for r in registros[:LIMITE_BITACORA]],
        }, status=status.HTTP_200_OK)


class EjecutarIntegracionView(APIView):
    """
    POST {'accion': ..., ...}

    Acciones BeatPay Virtual (prueba bilateral en vivo):
        'cuenta_propia'                                         -> cuenta y saldo propios
        'validar_cuenta'       {cuenta_id}                      -> valida una cuenta destino
        'transferir'           {modo, cuenta_destino, monto, identificador_externo,
                                descripcion, cuenta_origen?}     -> registra el pago
        'estado_transferencia' {transferencia_id}               -> estado del movimiento
    Acciones del contrato de bodegas (se mantienen): 'catalogo', 'stock', 'solicitar', 'estado'.

    Valida los datos localmente (400) y delega en ClienteBodegaAliada, que nunca lanza
    excepciones. Si el aliado responde con error o está caído se devuelve
    502 Bad Gateway con el mensaje controlado: nunca un 500.
    """
    permission_classes = [IsAuthenticated, EsSupervisor]

    def post(self, request):
        datos = request.data
        accion = str(datos.get('accion', '')).strip()
        cliente = ClienteBodegaAliada()

        # ---------- BeatPay Virtual ----------
        if accion == 'cuenta_propia':
            resultado = cliente.consultar_cuenta_propia()

        elif accion == 'validar_cuenta':
            cuenta_id = str(datos.get('cuenta_id', '')).strip()
            if not PATRON_ID_REMOTO.match(cuenta_id):
                return Response({'cuenta_id': ['Ingrese un ID de cuenta válido (letras, números, - o _).']},
                                status=status.HTTP_400_BAD_REQUEST)
            resultado = cliente.validar_cuenta(cuenta_id)

        elif accion == 'transferir':
            transferencia, errores = self.armar_transferencia(datos)
            if errores:
                return Response(errores, status=status.HTTP_400_BAD_REQUEST)
            resultado = cliente.crear_transferencia(**transferencia)

        elif accion == 'estado_transferencia':
            transferencia_id = str(datos.get('transferencia_id', '')).strip()
            if not PATRON_ID_REMOTO.match(transferencia_id):
                return Response({'transferencia_id': ['Ingrese un ID de movimiento válido.']},
                                status=status.HTTP_400_BAD_REQUEST)
            resultado = cliente.consultar_estado_transferencia(transferencia_id)

        # ---------- Contrato de bodegas (panel anterior) ----------
        elif accion == 'catalogo':
            resultado = cliente.listar_productos(nombre=str(datos.get('nombre', '')).strip())
            if resultado['ok']:
                # El catálogo remoto puede venir paginado; se entregan como máximo 100 filas
                resultado['data'] = como_lista(resultado['data'])[:LIMITE_CATALOGO_REMOTO]

        elif accion == 'stock':
            sku = str(datos.get('sku', '')).strip()
            if not sku:
                return Response({'sku': ['Ingrese un SKU para consultar el stock remoto.']},
                                status=status.HTTP_400_BAD_REQUEST)
            resultado = cliente.consultar_stock(sku)

        elif accion == 'solicitar':
            payload, errores = self.armar_solicitud(datos)
            if errores:
                return Response(errores, status=status.HTTP_400_BAD_REQUEST)
            resultado = cliente.crear_solicitud(payload)

        elif accion == 'estado':
            solicitud_id = str(datos.get('solicitud_id', '')).strip()
            if not solicitud_id.isdigit():
                return Response({'solicitud_id': ['El ID de la solicitud debe ser un número entero.']},
                                status=status.HTTP_400_BAD_REQUEST)
            resultado = cliente.consultar_solicitud(int(solicitud_id))

        else:
            return Response({'accion': ['Acción no reconocida. Use cuenta_propia, validar_cuenta, transferir, '
                                        'estado_transferencia, catalogo, stock, solicitar o estado.']},
                            status=status.HTTP_400_BAD_REQUEST)

        respuesta = {
            'accion': accion,
            'ok': resultado['ok'],
            'status_remoto': resultado['status'],
            'data': resultado['data'],
            'error': resultado['error'],
        }
        codigo = status.HTTP_200_OK if resultado['ok'] else status.HTTP_502_BAD_GATEWAY
        return Response(respuesta, status=codigo)

    @staticmethod
    def armar_transferencia(datos):
        """
        Valida el formulario de pago y devuelve (argumentos_para_crear_transferencia, errores).
        El monto es en CLP, por eso debe ser un entero mayor a 0 (el peso chileno no usa decimales).
        """
        errores = {}
        modo = str(datos.get('modo', 'saliente')).strip() or 'saliente'
        cuenta_destino = str(datos.get('cuenta_destino', '')).strip()
        cuenta_origen = str(datos.get('cuenta_origen', '') or '').strip() or None
        identificador = str(datos.get('identificador_externo', '')).strip()
        descripcion = str(datos.get('descripcion', '')).strip()[:200]

        if modo not in MODOS_TRANSFERENCIA:
            errores['modo'] = ['Modalidad inválida. Use saliente o entrante.']
        if not PATRON_ID_REMOTO.match(cuenta_destino):
            errores['cuenta_destino'] = ['Ingrese un ID de cuenta destino válido.']
        if cuenta_origen and not PATRON_ID_REMOTO.match(cuenta_origen):
            errores['cuenta_origen'] = ['ID de cuenta origen inválido.']
        if not identificador or len(identificador) > 64:
            errores['identificador_externo'] = ['Campo obligatorio (máximo 64 caracteres).']

        monto_texto = str(datos.get('monto', '')).strip()
        if monto_texto.isdigit() and int(monto_texto) > 0:
            monto = int(monto_texto)
        else:
            monto = 0
            errores['monto'] = ['El monto debe ser un número entero de pesos (CLP) mayor a 0.']

        argumentos = {
            'cuenta_destino': cuenta_destino,
            'monto': monto,
            'descripcion': descripcion,
            'identificador_externo': identificador,
            'cuenta_origen': cuenta_origen,
            'modo': modo,
        }
        return argumentos, errores

    @staticmethod
    def armar_solicitud(datos):
        """Construye el payload del contrato v1 a partir del JSON recibido. Devuelve (payload, errores)."""
        errores = {}
        referencia = str(datos.get('referencia_externa', '')).strip()
        sucursal = str(datos.get('sucursal_codigo', '')).strip()
        if not referencia:
            errores['referencia_externa'] = ['Campo obligatorio.']
        if not sucursal:
            errores['sucursal_codigo'] = ['Campo obligatorio.']

        items = []
        for posicion, item in enumerate(datos.get('items') or [], start=1):
            try:
                sku = str(item.get('sku', '')).strip()
                cantidad = int(item.get('cantidad'))
            except (AttributeError, TypeError, ValueError):
                sku, cantidad = '', 0
            if not sku or cantidad <= 0:
                errores.setdefault('items', []).append(
                    f'Ítem {posicion}: requiere SKU y cantidad entera mayor a 0.')
            else:
                items.append({'sku': sku, 'cantidad': cantidad})
        if not items and 'items' not in errores:
            errores['items'] = ['Debe ingresar al menos un ítem.']

        payload = {
            'sistema_origen': SISTEMA_LOCAL,
            'referencia_externa': referencia,
            'sucursal_codigo': sucursal,
            'observaciones': str(datos.get('observaciones', '')).strip(),
            'items': items,
        }
        return payload, errores


# ==================== GESTIÓN DE USUARIOS (solo Administrador) ====================

ROLES_VALIDOS = ('administrador', 'supervisor', 'operador')


def usuario_a_dict(usuario):
    return {
        'id': usuario.id,
        'username': usuario.username,
        'email': usuario.email,
        'first_name': usuario.first_name,
        'last_name': usuario.last_name,
        'rol': obtener_rol(usuario),
        'is_staff': usuario.is_staff,
        'is_superuser': usuario.is_superuser,
        'is_active': usuario.is_active,
        'last_login': usuario.last_login.isoformat() if usuario.last_login else None,
        'date_joined': usuario.date_joined.isoformat(),
    }


def aplicar_rol(usuario, rol):
    """Traduce el rol de la SPA a los flags de Django (inverso de obtener_rol)."""
    usuario.is_superuser = rol == 'administrador'
    usuario.is_staff = rol in ('administrador', 'supervisor')


class UsuarioListCreateView(APIView):
    """GET listado paginado (?search=) / POST crea una cuenta con contraseña hasheada (PBKDF2)."""
    permission_classes = [IsAuthenticated, EsAdministrador]

    def get(self, request):
        usuarios = User.objects.order_by('id')
        busqueda = request.query_params.get('search', '').strip()
        if busqueda:
            usuarios = usuarios.filter(
                Q(username__icontains=busqueda) | Q(email__icontains=busqueda)
                | Q(first_name__icontains=busqueda) | Q(last_name__icontains=busqueda)
            )
        return paginar(request, self, usuarios, usuario_a_dict)

    def post(self, request):
        datos = request.data
        username = str(datos.get('username', '')).strip()
        password = str(datos.get('password', ''))
        email = str(datos.get('email', '')).strip()
        rol = str(datos.get('rol', 'operador')).strip()

        errores = {}
        if not username:
            errores['username'] = ['El nombre de usuario es obligatorio.']
        elif len(username) > 150:
            errores['username'] = ['Máximo 150 caracteres.']
        if rol not in ROLES_VALIDOS:
            errores['rol'] = ['Rol inválido. Use administrador, supervisor u operador.']
        if not password:
            errores['password'] = ['La contraseña es obligatoria.']
        else:
            # Validadores de AUTH_PASSWORD_VALIDATORS (largo, comunes, solo números, similitud)
            try:
                validate_password(password, user=User(username=username, email=email))
            except DjangoValidationError as exc:
                errores['password'] = list(exc.messages)
        if errores:
            return Response(errores, status=status.HTTP_400_BAD_REQUEST)

        if User.objects.filter(username__iexact=username).exists():
            return Response({'detail': f'El usuario "{username}" ya existe.'}, status=status.HTTP_409_CONFLICT)

        # create_user aplica set_password: la contraseña se guarda con hash PBKDF2, nunca en texto plano
        usuario = User.objects.create_user(
            username=username, password=password, email=email,
            first_name=str(datos.get('first_name', '')).strip()[:150],
            last_name=str(datos.get('last_name', '')).strip()[:150],
        )
        aplicar_rol(usuario, rol)
        usuario.save(update_fields=['is_staff', 'is_superuser'])
        return Response(usuario_a_dict(usuario), status=status.HTTP_201_CREATED)


class UsuarioDetailView(APIView):
    """GET detalle / PATCH cambia rol, is_active, email o nombre (200 / 400 / 404)."""
    permission_classes = [IsAuthenticated, EsAdministrador]

    def get(self, request, pk):
        return Response(usuario_a_dict(get_object_or_404(User, pk=pk)), status=status.HTTP_200_OK)

    def patch(self, request, pk):
        usuario = get_object_or_404(User, pk=pk)
        datos = request.data
        es_mismo = usuario.pk == request.user.pk

        # Protección: el administrador no puede bloquearse ni quitarse privilegios a sí mismo
        if es_mismo and datos.get('is_active') is False:
            return Response({'detail': 'No puedes desactivar tu propia cuenta.'},
                            status=status.HTTP_400_BAD_REQUEST)
        if es_mismo and 'rol' in datos and datos.get('rol') != 'administrador':
            return Response({'detail': 'No puedes quitarte a ti mismo el rol de Administrador.'},
                            status=status.HTTP_400_BAD_REQUEST)

        if 'rol' in datos:
            if datos['rol'] not in ROLES_VALIDOS:
                return Response({'rol': ['Rol inválido. Use administrador, supervisor u operador.']},
                                status=status.HTTP_400_BAD_REQUEST)
            aplicar_rol(usuario, datos['rol'])

        if 'is_active' in datos:
            if not isinstance(datos['is_active'], bool):
                return Response({'is_active': ['Debe ser true o false.']}, status=status.HTTP_400_BAD_REQUEST)
            usuario.is_active = datos['is_active']

        for campo in ('email', 'first_name', 'last_name'):
            if campo in datos:
                setattr(usuario, campo, str(datos[campo]).strip()[:150])

        usuario.save()
        return Response(usuario_a_dict(usuario), status=status.HTTP_200_OK)
