"""
API Externa Bilateral v1 (Evaluación 4) - Rol PROVEEDOR.

Estos endpoints los consume la bodega aliada con un token JWT Bearer.
Cada llamada queda registrada en BitacoraIntegracion con dirección 'entrante'.

Rutas:
    POST /api/v1/auth/login/                     -> access + refresh (AllowAny)
    POST /api/v1/auth/refresh/                   -> nuevo access (AllowAny)
    GET  /api/v1/productos/?sku=&nombre=&categoria=&limit=   -> máximo 100 productos
    GET  /api/v1/productos/stock/?sku=           -> 200 / 400 (sin sku) / 404
    GET  /api/v1/inventario/                     -> primeros 100 productos con stock > 0
    GET  /api/v1/solicitudes-productos/          -> últimas 50 órdenes de despacho
    POST /api/v1/solicitudes-productos/          -> crea OrdenDespacho + DetalleDespacho (201)
    GET  /api/v1/solicitudes-productos/<id>/     -> detalle y estado de la orden (200 / 404)
"""
import json

from django.db import transaction
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication

from bodega.models import DetalleDespacho, OrdenDespacho, Producto, SucursalDestino
from .models import BitacoraIntegracion

# Límite duro de filas por respuesta: protege la BD de más de 1.000.000 de productos
LIMITE_MAXIMO_PRODUCTOS = 100
LIMITE_SOLICITUDES = 50


# ==================== FUNCIONES DE APOYO ====================

def producto_a_dict(producto):
    """
    Formato JSON común del contrato con la bodega aliada.
    Se entregan nombres duplicados (sku/codigo, precio/precio_unitario)
    para que el sistema remoto use el que espere.
    """
    return {
        'id': producto.id,
        'sku': producto.codigo,
        'codigo': producto.codigo,
        'nombre': producto.nombre,
        'categoria': producto.categoria.nombre,
        'precio': str(producto.precio_unitario),
        'precio_unitario': str(producto.precio_unitario),
        'stock_actual': int(producto.stock_actual),
        'stock_minimo': int(producto.stock_minimo),
        'disponible': producto.stock_actual > 0,
        'activo': True,
    }


def orden_a_dict(orden):
    """Formato JSON de una solicitud (OrdenDespacho) con sus líneas de detalle."""
    return {
        'id': orden.id,
        'numero_guia': orden.numero_guia,
        'estado': orden.estado,
        'sucursal_codigo': orden.sucursal_destino.codigo_sucursal,
        'fecha_creacion': orden.fecha_creacion.isoformat(),
        'items': [
            {
                'sku': detalle.producto.codigo,
                'nombre': detalle.producto.nombre,
                'cantidad': detalle.cantidad_solicitada,
            }
            for detalle in orden.detalles.all()
        ],
    }


def productos_base():
    """select_related('categoria') trae el nombre de la categoría en el mismo JOIN (evita N+1)."""
    return Producto.objects.select_related('categoria').order_by('id')


def obtener_limite(request):
    """Lee ?limit= y lo acota entre 1 y 100. Si es inválido usa 100."""
    try:
        limite = int(request.query_params.get('limit', LIMITE_MAXIMO_PRODUCTOS))
    except ValueError:
        limite = LIMITE_MAXIMO_PRODUCTOS
    return max(1, min(limite, LIMITE_MAXIMO_PRODUCTOS))


class VistaProveedorV1(APIView):
    """
    Clase base de todos los endpoints /api/v1/ del rol Proveedor:
    exige JWT Bearer y ofrece un método para registrar la llamada en la bitácora.
    """
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def registrar(self, request, codigo_http, respuesta='', payload=None, sistema=None):
        if payload is None:
            payload = request.META.get('QUERY_STRING', '')
        if sistema is None:
            sistema = f'{request.user.username} ({request.META.get("REMOTE_ADDR", "-")})'
        BitacoraIntegracion.registrar(
            direccion='entrante',
            servicio=f'{request.method} {request.path}',
            sistema_remoto=sistema,
            codigo_http=codigo_http,
            payload=payload,
            respuesta=respuesta,
        )


# ==================== PRODUCTOS E INVENTARIO ====================

class ProductosView(VistaProveedorV1):
    """GET /api/v1/productos/ con filtros opcionales ?sku=, ?nombre=, ?categoria= y ?limit=."""

    def get(self, request):
        productos = productos_base()

        sku = request.query_params.get('sku', '').strip()
        nombre = request.query_params.get('nombre', '').strip()
        categoria = request.query_params.get('categoria', '').strip()

        if sku:
            productos = productos.filter(codigo=sku)
        if nombre:
            productos = productos.filter(nombre__icontains=nombre)
        if categoria:
            productos = productos.filter(categoria__nombre__icontains=categoria)

        # sku usa coincidencia exacta para aprovechar el índice UNIQUE de "codigo".
        # El slice se traduce a LIMIT en SQL: nunca se cargan más de 100 filas
        datos = [producto_a_dict(p) for p in productos[:obtener_limite(request)]]

        self.registrar(request, 200, f'{len(datos)} productos entregados')
        return Response(datos, status=status.HTTP_200_OK)


class InventarioView(VistaProveedorV1):
    """GET /api/v1/inventario/: primeros 100 productos con stock disponible."""

    def get(self, request):
        productos = productos_base().filter(stock_actual__gt=0)[:LIMITE_MAXIMO_PRODUCTOS]
        datos = [producto_a_dict(p) for p in productos]

        self.registrar(request, 200, f'{len(datos)} productos con stock entregados')
        return Response(datos, status=status.HTTP_200_OK)


class StockView(VistaProveedorV1):
    """GET /api/v1/productos/stock/?sku=<SKU>: 400 si falta sku, 404 si no existe."""

    def get(self, request):
        sku = request.query_params.get('sku', '').strip()

        if not sku:
            self.registrar(request, 400, 'Falta el parámetro sku')
            return Response({'detail': 'Debe indicar el parámetro ?sku='},
                            status=status.HTTP_400_BAD_REQUEST)

        producto = productos_base().filter(codigo=sku).first()
        if producto is None:
            self.registrar(request, 404, f'SKU {sku} no existe')
            return Response({'detail': f'No existe un producto con SKU {sku}.'},
                            status=status.HTTP_404_NOT_FOUND)

        datos = producto_a_dict(producto)
        self.registrar(request, 200, f'SKU {sku}: stock {datos["stock_actual"]}')
        return Response(datos, status=status.HTTP_200_OK)


# ==================== SOLICITUDES DE PRODUCTOS ====================

class SolicitudesView(VistaProveedorV1):
    """GET lista las últimas 50 órdenes / POST crea una solicitud de transferencia."""

    def get(self, request):
        # prefetch_related trae todos los detalles y sus productos en 2 consultas extra
        ordenes = (OrdenDespacho.objects
                   .select_related('sucursal_destino')
                   .prefetch_related('detalles__producto')
                   .order_by('-fecha_creacion')[:LIMITE_SOLICITUDES])
        datos = [orden_a_dict(o) for o in ordenes]

        self.registrar(request, 200, f'{len(datos)} solicitudes entregadas')
        return Response(datos, status=status.HTTP_200_OK)

    def post(self, request):
        datos = request.data
        payload_texto = json.dumps(datos, ensure_ascii=False, default=str)
        sistema_origen = str(datos.get('sistema_origen', '')).strip() or request.user.username

        # Función local para responder un error y dejarlo en la bitácora en un solo paso
        def error(codigo, detalle):
            self.registrar(request, codigo, json.dumps(detalle, ensure_ascii=False),
                           payload=payload_texto, sistema=sistema_origen)
            return Response(detalle, status=codigo)

        # 1) Validar la cabecera
        referencia = str(datos.get('referencia_externa', '')).strip()
        sucursal_codigo = str(datos.get('sucursal_codigo', '')).strip()
        items = datos.get('items')

        errores = {}
        if not referencia:
            errores['referencia_externa'] = 'Campo obligatorio.'
        elif len(referencia) > 26:
            errores['referencia_externa'] = 'Máximo 26 caracteres.'
        if not sucursal_codigo:
            errores['sucursal_codigo'] = 'Campo obligatorio.'
        elif len(sucursal_codigo) > 20:
            errores['sucursal_codigo'] = 'Máximo 20 caracteres.'
        if not isinstance(items, list) or len(items) == 0:
            errores['items'] = 'Debe enviar una lista con al menos un ítem.'
        if errores:
            return error(400, errores)

        # 2) Validar cada ítem: formato, cantidad, existencia del SKU y stock suficiente
        lineas = []  # pares (producto, cantidad) ya validados
        errores_items = []
        for posicion, item in enumerate(items, start=1):
            if not isinstance(item, dict):
                errores_items.append(f'Ítem {posicion}: formato inválido.')
                continue
            sku = str(item.get('sku', '')).strip()
            try:
                cantidad = int(item.get('cantidad'))
            except (TypeError, ValueError):
                cantidad = 0
            if not sku or cantidad <= 0:
                errores_items.append(f'Ítem {posicion}: requiere sku y cantidad entera mayor a 0.')
                continue

            producto = Producto.objects.filter(codigo=sku).first()
            if producto is None:
                errores_items.append(f'SKU {sku}: no existe.')
            elif producto.stock_actual < cantidad:
                errores_items.append(
                    f'SKU {sku}: stock insuficiente (solicitado {cantidad}, disponible {producto.stock_actual}).'
                )
            else:
                lineas.append((producto, cantidad))

        if errores_items:
            return error(400, {'items': errores_items})

        # 3) La referencia externa se guarda en el número de guía; si ya existe es un duplicado
        numero_guia = f'EXT-{referencia}'
        if OrdenDespacho.objects.filter(numero_guia=numero_guia).exists():
            return error(409, {'detail': f'La referencia {referencia} ya fue registrada.'})

        # 4) Crear la orden y sus detalles en una sola transacción (todo o nada)
        with transaction.atomic():
            # Si la sucursal de destino no existe se registra con los datos del sistema remoto
            sucursal, _ = SucursalDestino.objects.get_or_create(
                codigo_sucursal=sucursal_codigo,
                defaults={
                    'nombre': f'{sistema_origen} - {sucursal_codigo}'[:120],
                    'direccion': 'Registrada vía API /api/v1/',
                },
            )
            orden = OrdenDespacho.objects.create(numero_guia=numero_guia, sucursal_destino=sucursal)
            for producto, cantidad in lineas:
                DetalleDespacho.objects.create(orden=orden, producto=producto, cantidad_solicitada=cantidad)

        respuesta = {
            'id': orden.id,
            'estado': orden.estado,
            'referencia_externa': referencia,
            'numero_guia': orden.numero_guia,
            'items': [{'sku': p.codigo, 'cantidad': c} for p, c in lineas],
        }
        self.registrar(request, 201, json.dumps(respuesta, ensure_ascii=False),
                       payload=payload_texto, sistema=sistema_origen)
        return Response(respuesta, status=status.HTTP_201_CREATED)


class SolicitudDetalleView(VistaProveedorV1):
    """GET /api/v1/solicitudes-productos/<id>/: estado y detalle de la orden, o 404."""

    def get(self, request, pk):
        orden = (OrdenDespacho.objects
                 .select_related('sucursal_destino')
                 .prefetch_related('detalles__producto')
                 .filter(pk=pk).first())
        if orden is None:
            self.registrar(request, 404, f'Solicitud {pk} no existe')
            return Response({'detail': f'No existe la solicitud {pk}.'},
                            status=status.HTTP_404_NOT_FOUND)

        datos = orden_a_dict(orden)
        self.registrar(request, 200, f'Solicitud {pk}: {orden.estado}')
        return Response(datos, status=status.HTTP_200_OK)
