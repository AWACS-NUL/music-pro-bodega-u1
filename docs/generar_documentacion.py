"""
Genera los Excel de documentación de la Evaluación 4 con respuestas REALES del proyecto.

Cómo funciona:
  1. Arranca Django y ejecuta cada endpoint con el cliente de pruebas de DRF (APIClient)
     sobre la base de datos real (db.sqlite3), usando los usuarios de crear_usuarios_demo.
  2. Todo se ejecuta dentro de una transacción que al final se revierte (rollback):
     los POST/PUT/PATCH/DELETE y los registros de bitácora NO quedan guardados.
  3. Para el rol Cliente se documentan los servicios consumidos de BeatPay Virtual ejecutando
     el código real de api/cliente_v1.py (ClienteBodegaAliada):
       - Sin argumentos: las respuestas HTTP de BeatPay se SIMULAN con unittest.mock (ejemplos
         con la forma del contrato), porque el servidor aliado puede no estar en línea.
       - Con --en-vivo: se llama de verdad a PARTNER_API_URL y se guardan las respuestas REALES
         (solo consultas: cuenta propia, saldo y validación).
       - Con --en-vivo --transferir CUENTA MONTO: además registra una transferencia real desde
         nuestra cuenta propia y consulta su estado (úselo solo en la prueba bilateral).

Uso (desde C:\\Proyectos-Backend con el venv activo):
    python docs/generar_documentacion.py
    python docs/generar_documentacion.py --en-vivo
    python docs/generar_documentacion.py --en-vivo --transferir CTA-0002 1000
"""
import argparse
import json
import os
import sys
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'musicpro_core.settings')

import django  # noqa: E402

django.setup()

from django.conf import settings  # noqa: E402
from django.db import transaction  # noqa: E402
from django.test.utils import setup_test_environment  # noqa: E402
from openpyxl import Workbook  # noqa: E402
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side  # noqa: E402
from openpyxl.utils import get_column_letter  # noqa: E402
from rest_framework.test import APIClient  # noqa: E402

from bodega.models import DetalleDespacho, Producto  # noqa: E402

setup_test_environment()  # permite el host "testserver" del cliente de pruebas

CLAVE_DEMO = 'MusicPro2026!'
CARPETA_DOCS = RAIZ / 'docs'
BASE = 'http://127.0.0.1:8000'


# ==================== UTILIDADES ====================

def a_texto(datos, max_items=2):
    """JSON legible; las listas largas se recortan para que la celda sea manejable."""
    if datos is None or datos == '':
        return '(sin cuerpo)'

    def recortar(valor):
        if isinstance(valor, list) and len(valor) > max_items:
            return [recortar(v) for v in valor[:max_items]] + [f'... ({len(valor)} elementos en total)']
        if isinstance(valor, dict):
            return {k: recortar(v) for k, v in valor.items()}
        return valor

    texto = json.dumps(recortar(datos), ensure_ascii=False, indent=2)
    return texto.replace('http://testserver', BASE)  # host real del runserver


def tokens_cortos(datos):
    """Los JWT reales son muy largos: se muestran sus primeros caracteres."""
    copia = dict(datos)
    for clave in ('access', 'refresh'):
        if clave in copia:
            copia[clave] = copia[clave][:30] + '...'
    return copia


def cliente_autenticado(username):
    cliente = APIClient()
    r = cliente.post('/api/v0/auth/login/', {'username': username, 'password': CLAVE_DEMO}, format='json')
    if r.status_code != 200:
        raise SystemExit(f'No se pudo iniciar sesión con {username}. Ejecute: python manage.py crear_usuarios_demo')
    cliente.credentials(HTTP_AUTHORIZATION='Bearer ' + r.data['access'])
    return cliente, r.data


def datos_de(respuesta):
    return respuesta.data if hasattr(respuesta, 'data') else None


# ==================== API v0 ====================

def capturar_v0():
    """Ejecuta los endpoints /api/v0/ y devuelve (filas_endpoints, filas_pruebas)."""
    anonimo = APIClient()
    admin, tokens_admin = cliente_autenticado('demo_admin')
    operador, _ = cliente_autenticado('demo_operador')

    ejemplo = Producto.objects.select_related('categoria', 'marca').order_by('id').first()
    con_despacho = DetalleDespacho.objects.select_related('producto').order_by('id').first().producto

    # --- Autenticación ---
    login_ok = anonimo.post('/api/v0/auth/login/', {'username': 'demo_admin', 'password': CLAVE_DEMO}, format='json')
    login_mal = anonimo.post('/api/v0/auth/login/', {'username': 'demo_admin', 'password': 'incorrecta'}, format='json')
    refresh = anonimo.post('/api/v0/auth/refresh/', {'refresh': tokens_admin['refresh']}, format='json')
    me = admin.get('/api/v0/auth/me/')
    me_operador = operador.get('/api/v0/auth/me/')
    sin_token = anonimo.get('/api/v0/products/')

    # --- Catálogos y lectura ---
    catalogos = admin.get('/api/v0/catalogos/')
    listado = admin.get('/api/v0/products/')
    busqueda = admin.get('/api/v0/products/', {'search': ejemplo.codigo})
    detalle = admin.get(f'/api/v0/products/{ejemplo.id}/')
    inexistente = admin.get('/api/v0/products/999999999/')

    # --- Escritura ---
    nuevo = {
        'codigo': 'DOC-EV4-001', 'nombre': 'Guitarra de documentación EV4',
        'categoria': ejemplo.categoria_id, 'marca': ejemplo.marca_id,
        'proveedor_principal': None, 'ubicacion': None,
        'precio_unitario': 350000, 'stock_actual': 5, 'stock_minimo': 2,
    }
    creado = admin.post('/api/v0/products/', nuevo, format='json')
    invalido = dict(nuevo, codigo='DOC-EV4-002', precio_unitario=0, stock_actual=-1, categoria=999999)
    post_400 = admin.post('/api/v0/products/', invalido, format='json')
    pk = creado.data['id']
    put_datos = dict(nuevo, nombre='Guitarra EV4 (editada con PUT)', precio_unitario=360000)
    put = admin.put(f'/api/v0/products/{pk}/', put_datos, format='json')
    patch = operador.patch(f'/api/v0/products/{pk}/', {'stock_actual': 12}, format='json')
    delete_403 = operador.delete(f'/api/v0/products/{pk}/')
    delete_409 = admin.delete(f'/api/v0/products/{con_despacho.id}/')
    delete_204 = admin.delete(f'/api/v0/products/{pk}/')

    listado_resumen = dict(listado.data)
    listado_resumen['results'] = listado.data['results'][:1] + [f'... ({len(listado.data["results"])} productos por página)']

    endpoints = [
        ['POST', '/api/v0/auth/login/', 'No (AllowAny)', a_texto({'username': 'demo_admin', 'password': '********'}),
         a_texto(tokens_cortos(login_ok.data)) + '\n\nCredenciales inválidas:\n' + a_texto(datos_de(login_mal)),
         f'{login_ok.status_code} / {login_mal.status_code}', 'Obtener par de tokens JWT (access 60 min, refresh 1 día).'],
        ['POST', '/api/v0/auth/refresh/', 'No (AllowAny)', a_texto({'refresh': '<refresh_token>'}),
         a_texto(tokens_cortos(refresh.data)), f'{refresh.status_code} / 401',
         'Renovar el access token cuando expira (el frontend lo hace automáticamente ante un 401).'],
        ['GET', '/api/v0/auth/me/', 'JWT Bearer', '(sin cuerpo)',
         a_texto(me.data) + '\n\nCon demo_operador:\n' + a_texto(me_operador.data),
         f'{me.status_code} / 401', 'Datos y rol del usuario autenticado (barra superior del frontend).'],
        ['GET', '/api/v0/catalogos/', 'JWT Bearer', '(sin cuerpo)', a_texto(catalogos.data),
         f'{catalogos.status_code} / 401', 'IDs y nombres para los <select> del formulario React (máx. 100 por catálogo).'],
        ['GET', '/api/v0/products/?page=N&search=texto', 'JWT Bearer', '(sin cuerpo)',
         a_texto(listado_resumen, max_items=5) + f'\n\nCon ?search={ejemplo.codigo}: count = {busqueda.data["count"]}'
         + '\n\nSin token:\n' + a_texto(datos_de(sin_token)),
         f'{listado.status_code} / {sin_token.status_code}', 'Listado paginado (25 por página) con buscador por SKU exacto o nombre.'],
        ['POST', '/api/v0/products/', 'JWT Bearer', a_texto(nuevo),
         a_texto(creado.data) + '\n\nDatos inválidos:\n' + a_texto(post_400.data),
         f'{creado.status_code} / {post_400.status_code}', 'Crear un producto.'],
        ['GET', '/api/v0/products/<id>/', 'JWT Bearer', '(sin cuerpo)',
         a_texto(detalle.data) + '\n\nID inexistente:\n' + a_texto(inexistente.data),
         f'{detalle.status_code} / {inexistente.status_code}', 'Consultar un producto por ID.'],
        ['PUT', '/api/v0/products/<id>/', 'JWT Bearer', a_texto(put_datos), a_texto(put.data),
         f'{put.status_code} / 400 / 404', 'Reemplazo completo de un producto (todos los campos).'],
        ['PATCH', '/api/v0/products/<id>/', 'JWT Bearer', a_texto({'stock_actual': 12}), a_texto(patch.data),
         f'{patch.status_code} / 400 / 404', 'Actualización parcial (edición rápida de stock desde la tabla).'],
        ['DELETE', '/api/v0/products/<id>/', 'JWT Bearer (solo staff)', '(sin cuerpo)',
         f'204: (sin cuerpo)\n\n403 (demo_operador):\n{a_texto(delete_403.data)}\n\n409 (producto con despachos):\n{a_texto(delete_409.data)}',
         f'{delete_204.status_code} / {delete_403.status_code} / {delete_409.status_code}', 'Eliminar un producto.'],
    ]
    endpoints = [fila + ['Funcional'] for fila in endpoints]

    def prueba(codigo, caso, solicitud, esperado, respuesta, obtenido):
        estado = 'Aprobado' if obtenido == esperado else 'Rechazado'
        return [codigo, caso, solicitud, esperado, obtenido, respuesta, estado]

    pruebas = [
        prueba('P01', 'Login con credenciales válidas (demo_admin)', 'POST /api/v0/auth/login/', 200,
               'Entrega access y refresh: ' + ', '.join(login_ok.data.keys()), login_ok.status_code),
        prueba('P02', 'Login con contraseña incorrecta', 'POST /api/v0/auth/login/', 401,
               a_texto(datos_de(login_mal)), login_mal.status_code),
        prueba('P03', 'Listar productos sin token', 'GET /api/v0/products/', 401,
               a_texto(datos_de(sin_token)), sin_token.status_code),
        prueba('P04', 'Datos del usuario autenticado', 'GET /api/v0/auth/me/', 200,
               f'username={me.data["username"]}, rol={me.data["rol"]}', me.status_code),
        prueba('P05', 'Listado paginado de productos', 'GET /api/v0/products/', 200,
               f'count={listado.data["count"]}, resultados en la página={len(listado.data["results"])}, '
               f'next={listado.data["next"].replace("http://testserver", BASE)}', listado.status_code),
        prueba('P06', 'Consultar producto existente', f'GET /api/v0/products/{ejemplo.id}/', 200,
               f'sku={detalle.data["sku"]}, nombre={detalle.data["nombre"]}', detalle.status_code),
        prueba('P07', 'Consultar producto inexistente', 'GET /api/v0/products/999999999/', 404,
               a_texto(inexistente.data), inexistente.status_code),
        prueba('P08', 'Crear producto válido', 'POST /api/v0/products/', 201,
               f'id={creado.data["id"]}, sku={creado.data["sku"]}', creado.status_code),
        prueba('P09', 'Crear producto con precio 0, stock negativo y categoría inexistente',
               'POST /api/v0/products/', 400, a_texto(post_400.data), post_400.status_code),
        prueba('P10', 'Edición completa (PUT) del producto creado', f'PUT /api/v0/products/{pk}/', 200,
               f'nombre={put.data["nombre"]}, precio={put.data["precio"]}', put.status_code),
        prueba('P11', 'Eliminar producto con usuario sin staff (demo_operador)', f'DELETE /api/v0/products/{pk}/', 403,
               a_texto(delete_403.data), delete_403.status_code),
    ]
    extras = [
        ['Extra', 'Edición rápida de stock (PATCH) por demo_operador', f'PATCH /api/v0/products/{pk}/', 200,
         patch.status_code, f'stock={patch.data["stock"]}', 'Aprobado' if patch.status_code == 200 else 'Rechazado'],
        ['Extra', 'Eliminar producto con despachos asociados', f'DELETE /api/v0/products/{con_despacho.id}/', 409,
         delete_409.status_code, a_texto(delete_409.data), 'Aprobado' if delete_409.status_code == 409 else 'Rechazado'],
        ['Extra', 'Eliminar producto como staff (demo_admin)', f'DELETE /api/v0/products/{pk}/', 204,
         delete_204.status_code, '(sin cuerpo)', 'Aprobado' if delete_204.status_code == 204 else 'Rechazado'],
    ]
    return endpoints, pruebas + extras


# ==================== API v1 (Proveedor) ====================

def capturar_v1_proveedor():
    partner, tokens = cliente_autenticado('partner_bodega')
    anonimo = APIClient()

    login = anonimo.post('/api/v1/auth/login/', {'username': 'partner_bodega', 'password': CLAVE_DEMO}, format='json')
    refresh = anonimo.post('/api/v1/auth/refresh/', {'refresh': tokens['refresh']}, format='json')

    sku = Producto.objects.filter(stock_actual__gte=2).order_by('id').values_list('codigo', flat=True).first()
    productos = partner.get('/api/v1/productos/', {'limit': 2})
    stock = partner.get('/api/v1/productos/stock/', {'sku': sku})
    stock_400 = partner.get('/api/v1/productos/stock/')
    stock_404 = partner.get('/api/v1/productos/stock/', {'sku': 'NO-EXISTE'})
    inventario = partner.get('/api/v1/inventario/')
    sin_token = anonimo.get('/api/v1/inventario/')

    solicitud = {
        'sistema_origen': 'BodegaAliada', 'referencia_externa': 'DOC-EV4-REF-1',
        'sucursal_codigo': 'SUC-ALIADA-01', 'observaciones': 'Reposición semanal',
        'items': [{'sku': sku, 'cantidad': 1}],
    }
    creada = partner.post('/api/v1/solicitudes-productos/', solicitud, format='json')
    duplicada = partner.post('/api/v1/solicitudes-productos/', solicitud, format='json')
    invalida = partner.post('/api/v1/solicitudes-productos/',
                            dict(solicitud, referencia_externa='DOC-EV4-REF-2',
                                 items=[{'sku': sku, 'cantidad': 999999}]), format='json')
    lista = partner.get('/api/v1/solicitudes-productos/')
    detalle = partner.get(f'/api/v1/solicitudes-productos/{creada.data["id"]}/')
    detalle_404 = partner.get('/api/v1/solicitudes-productos/999999999/')

    filas = [
        ['POST', '/api/v1/auth/login/', 'No (AllowAny)', a_texto({'username': 'partner_bodega', 'password': '********'}),
         a_texto(tokens_cortos(login.data)), f'{login.status_code} / 401',
         'La bodega aliada obtiene su token JWT.'],
        ['POST', '/api/v1/auth/refresh/', 'No (AllowAny)', a_texto({'refresh': '<refresh_token>'}),
         a_texto(tokens_cortos(refresh.data)), f'{refresh.status_code} / 401', 'Renovar el access token.'],
        ['GET', '/api/v1/productos/?sku=&nombre=&categoria=&limit=', 'JWT Bearer', '(sin cuerpo)',
         a_texto(productos.data) + '\n\nSin token:\n' + a_texto(datos_de(sin_token)),
         f'{productos.status_code} / 401', 'Catálogo con filtros (máximo 100 productos por respuesta).'],
        ['GET', f'/api/v1/productos/stock/?sku={sku}', 'JWT Bearer', '(sin cuerpo)',
         a_texto(stock.data) + '\n\nSin ?sku=:\n' + a_texto(stock_400.data) + '\n\nSKU inexistente:\n' + a_texto(stock_404.data),
         f'{stock.status_code} / {stock_400.status_code} / {stock_404.status_code}', 'Stock disponible de un SKU.'],
        ['GET', '/api/v1/inventario/', 'JWT Bearer', '(sin cuerpo)', a_texto(inventario.data),
         f'{inventario.status_code} / 401', 'Primeros 100 productos con stock mayor a 0.'],
        ['GET', '/api/v1/solicitudes-productos/', 'JWT Bearer', '(sin cuerpo)', a_texto(lista.data),
         f'{lista.status_code} / 401', 'Últimas 50 solicitudes (órdenes de despacho).'],
        ['POST', '/api/v1/solicitudes-productos/', 'JWT Bearer', a_texto(solicitud),
         a_texto(creada.data) + '\n\nReferencia repetida:\n' + a_texto(duplicada.data)
         + '\n\nStock insuficiente:\n' + a_texto(invalida.data),
         f'{creada.status_code} / {invalida.status_code} / {duplicada.status_code}',
         'Crear una solicitud de transferencia (OrdenDespacho + DetalleDespacho). Valida stock, no lo descuenta.'],
        ['GET', '/api/v1/solicitudes-productos/<id>/', 'JWT Bearer', '(sin cuerpo)',
         a_texto(detalle.data) + '\n\nID inexistente:\n' + a_texto(detalle_404.data),
         f'{detalle.status_code} / {detalle_404.status_code}', 'Estado y detalle de una solicitud.'],
    ]
    return [fila + ['Funcional'] for fila in filas], sku


# ==================== API v1 (Cliente): BEATPAY VIRTUAL ====================

# Respuestas de ejemplo con la forma del contrato BeatPay (solo se usan si NO se pide --en-vivo)
CUENTA_SIMULADA = {'id': 'CTA-MUSICPRO', 'titular': 'MusicPro Bodega Central', 'estado': 'ACTIVA', 'moneda': 'CLP'}


def beatpay_simulado(metodo, url, params=None, json=None, headers=None, timeout=None):
    """Reemplaza requests.request: responde como lo haría BeatPay Virtual según la ruta."""
    ruta = url.replace(settings.PARTNER_API_URL, '')
    if ruta == settings.PARTNER_LOGIN_PATH:
        codigo, datos = 200, {'access': 'eyJhbGciOiJIUzI1NiJ9.simulado', 'refresh': 'eyJ.simulado'}
    elif ruta == '/api/v1/cuentas/propia/':
        codigo, datos = 200, CUENTA_SIMULADA
    elif ruta == '/api/v1/cuentas/propia/saldo/':
        codigo, datos = 200, {'cuenta_id': 'CTA-MUSICPRO', 'saldo_disponible': 2500000, 'moneda': 'CLP'}
    elif ruta == '/api/v1/cuentas/validacion/':
        cuenta = str((params or {}).get('id', ''))
        if cuenta.startswith('CTA-'):
            codigo, datos = 200, {'id': cuenta, 'valida': True, 'estado': 'ACTIVA'}
        else:
            codigo, datos = 404, {'detail': 'Cuenta no encontrada.'}
    elif ruta == '/api/v1/transferencias/':
        codigo, datos = 201, dict(json, id='MOV-000123', estado='PENDIENTE')
    elif ruta == '/api/v1/transferencias/entrantes/':
        codigo, datos = 201, dict(json, id='MOV-000124', estado='ACREDITADA')
    elif ruta.startswith('/api/v1/transferencias/') and ruta.endswith('/estado/'):
        codigo, datos = 200, {'id': ruta.split('/')[4], 'estado': 'COMPLETADA'}
    else:
        codigo, datos = 404, {'detail': 'Ruta no simulada.'}

    respuesta = mock.Mock()
    respuesta.status_code = codigo
    respuesta.json.return_value = datos
    respuesta.text = str(datos)
    return respuesta


def capturar_beatpay(en_vivo=False, transferir=None):
    """
    Ejecuta los 4 métodos BeatPay de ClienteBodegaAliada y devuelve (filas, origen_de_las_respuestas).
    en_vivo=False                -> requests.request se reemplaza por beatpay_simulado.
    transferir=(destino, monto)  -> en vivo, además crea una transferencia real y consulta su estado.
    """
    from api.cliente_v1 import ClienteBodegaAliada

    def ejecutar():
        cliente = ClienteBodegaAliada()
        r = {'login': cliente.autenticar()}
        r['cuenta'] = cliente.consultar_cuenta_propia()
        cuenta_id = (r['cuenta']['data'] or {}).get('id') or 'CTA-0001'
        r['validar'] = cliente.validar_cuenta(cuenta_id)
        r['validar_404'] = cliente.validar_cuenta('NO-EXISTE-999')
        if en_vivo and not transferir:
            return r, cuenta_id  # en vivo, sin --transferir, solo se hacen consultas

        destino, monto = transferir or ('CTA-PROVEEDOR', 15000)
        identificador = f'DOC-EV4-{os.getpid()}'
        r['payload_saliente'] = {'cuenta_origen': cuenta_id, 'cuenta_destino': destino, 'monto': monto,
                                 'descripcion': 'Pago documentación EV4', 'identificador_externo': identificador}
        r['saliente'] = cliente.crear_transferencia(destino, monto, 'Pago documentación EV4', identificador)
        movimiento = (r['saliente']['data'] or {}).get('id')
        r['estado'] = cliente.consultar_estado_transferencia(movimiento) if movimiento else None
        if not en_vivo:
            r['payload_entrante'] = {'cuenta_destino': cuenta_id, 'monto': 5000, 'descripcion': 'Abono de cliente',
                                     'identificador_externo': 'DOC-EV4-ENT-1'}
            r['entrante'] = cliente.crear_transferencia(cuenta_id, 5000, 'Abono de cliente', 'DOC-EV4-ENT-1',
                                                        modo='entrante')
        return r, cuenta_id

    if en_vivo:
        r, cuenta_id = ejecutar()
        origen = f'real desde {settings.PARTNER_API_URL}'
    else:
        with mock.patch('api.cliente_v1.requests.request', side_effect=beatpay_simulado):
            r, cuenta_id = ejecutar()
        origen = 'simulada con unittest.mock'

    def resultado(x):
        if x is None:
            return '(no ejecutado)'
        return a_texto(x['data']) if x['ok'] else f'error: {x["error"]}'

    def codigo(x):
        return str(x['status']) if x else '-'

    def estado(x):
        if x is None:
            return 'No ejecutado'
        if x['status'] == 0:
            return 'Sin conexión'
        return 'Funcional' if x['ok'] else 'Con error'

    login = r['login']
    login_data = tokens_cortos(login['data']) if login['ok'] else login['error']
    base = '{PARTNER_API_URL}'
    filas = [
        ['POST', base + settings.PARTNER_LOGIN_PATH, 'No (obtiene el token)', 'autenticar()',
         a_texto({'username': settings.PARTNER_API_USER, 'password': '********'}), a_texto(login_data),
         codigo(login), 'Obtener el token JWT "access" de BeatPay (se renueva una sola vez ante un 401).',
         estado(login)],
        ['GET', base + '/api/v1/cuentas/propia/ + /api/v1/cuentas/propia/saldo/', 'JWT Bearer',
         'consultar_cuenta_propia()', '(sin cuerpo)', resultado(r['cuenta']), codigo(r['cuenta']),
         'Cuenta asignada a MusicPro y saldo disponible (id, titular, estado, saldo_disponible, moneda).',
         estado(r['cuenta'])],
        ['GET', base + '/api/v1/cuentas/validacion/?id=', 'JWT Bearer', 'validar_cuenta(cuenta_id)',
         a_texto({'id': cuenta_id}),
         resultado(r['validar']) + '\n\nCuenta inexistente (NO-EXISTE-999):\n' + resultado(r['validar_404']),
         f'{codigo(r["validar"])} / {codigo(r["validar_404"])}', 'Validar la cuenta destino antes de transferir.',
         estado(r['validar'])],
        ['POST', base + '/api/v1/transferencias/', 'JWT Bearer', 'crear_transferencia(..., modo="saliente")',
         a_texto(r.get('payload_saliente')), resultado(r.get('saliente')), codigo(r.get('saliente')),
         'Pago desde nuestra cuenta propia (si falta cuenta_origen se obtiene de /cuentas/propia/).',
         estado(r.get('saliente'))],
        ['POST', base + '/api/v1/transferencias/entrantes/', 'JWT Bearer', 'crear_transferencia(..., modo="entrante")',
         a_texto(r.get('payload_entrante')), resultado(r.get('entrante')), codigo(r.get('entrante')),
         'Registrar un abono entrante en la cuenta destino.', estado(r.get('entrante'))],
        ['GET', base + '/api/v1/transferencias/<id>/estado/', 'JWT Bearer', 'consultar_estado_transferencia(id)',
         '(sin cuerpo)', resultado(r.get('estado')), codigo(r.get('estado')),
         'Seguir el estado del movimiento creado.', estado(r.get('estado'))],
    ]
    return filas, origen


# ==================== EXCEL ====================

AZUL = PatternFill('solid', fgColor='1E3A8A')
VERDE = PatternFill('solid', fgColor='DCFCE7')
ROJO = PatternFill('solid', fgColor='FEE2E2')
BORDE = Border(*(Side(style='thin', color='D1D5DB'),) * 4)


def hoja(libro, titulo, encabezados, filas, anchos, columna_estado):
    ws = libro.create_sheet(titulo)
    ws.append(encabezados)
    for fila in filas:
        ws.append(fila)

    for celda in ws[1]:
        celda.font = Font(bold=True, color='FFFFFF')
        celda.fill = AZUL
        celda.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
    for fila in ws.iter_rows(min_row=2):
        for celda in fila:
            celda.alignment = Alignment(vertical='top', wrap_text=True)
            celda.border = BORDE
        estado = fila[columna_estado]
        estado.font = Font(bold=True)
        estado.fill = VERDE if estado.value in ('Funcional', 'Aprobado') else ROJO
        estado.alignment = Alignment(horizontal='center', vertical='top')

    for i, ancho in enumerate(anchos, start=1):
        ws.column_dimensions[get_column_letter(i)].width = ancho
    ws.freeze_panes = 'A2'
    ws.auto_filter.ref = ws.dimensions
    return ws


def main():
    argumentos = argparse.ArgumentParser(description='Genera los Excel de documentación EV4.')
    argumentos.add_argument('--en-vivo', action='store_true',
                            help='Captura respuestas reales de BeatPay Virtual desde PARTNER_API_URL.')
    argumentos.add_argument('--transferir', nargs=2, metavar=('CUENTA_DESTINO', 'MONTO'),
                            help='Con --en-vivo: registra una transferencia real y consulta su estado.')
    opciones = argumentos.parse_args()
    transferir = (opciones.transferir[0], int(opciones.transferir[1])) if opciones.transferir else None

    CARPETA_DOCS.mkdir(exist_ok=True)

    with transaction.atomic():
        endpoints_v0, pruebas_v0 = capturar_v0()
        proveedor_v1, _sku = capturar_v1_proveedor()
        cliente_v1, origen = capturar_beatpay(en_vivo=opciones.en_vivo, transferir=transferir)
        transaction.set_rollback(True)  # nada de lo ejecutado queda en la base de datos

    libro = Workbook()
    libro.remove(libro.active)
    hoja(libro, 'API v0 - CRUD',
         ['Método', 'Endpoint', 'Autenticación', 'JSON enviado', 'JSON de respuesta (real)',
          'Códigos HTTP', 'Propósito', 'Estado'],
         endpoints_v0, [9, 32, 20, 45, 70, 16, 40, 12], 7)
    hoja(libro, 'Pruebas v0',
         ['ID', 'Caso de prueba', 'Solicitud', 'HTTP esperado', 'HTTP obtenido', 'Resultado obtenido (real)', 'Estado'],
         pruebas_v0, [7, 45, 36, 14, 14, 70, 12], 6)
    ruta_v0 = CARPETA_DOCS / 'E4_Documentacion_CRUD_Products_API_v0.xlsx'
    libro.save(ruta_v0)

    libro = Workbook()
    libro.remove(libro.active)
    # Excel limita los nombres de hoja a 31 caracteres
    hoja(libro, 'Serv. Proveedor (Publicados)',
         ['Método', 'Endpoint', 'Autenticación', 'JSON enviado', 'JSON de respuesta (real)',
          'Códigos HTTP', 'Propósito', 'Estado'],
         proveedor_v1, [9, 40, 18, 45, 70, 18, 45, 12], 7)
    hoja(libro, 'Servicios Cliente (Consumidos)',
         ['Método', 'Endpoint de BeatPay Virtual', 'Autenticación', 'Método en api/cliente_v1.py',
          'JSON enviado', f'JSON de respuesta ({origen})', 'Código HTTP', 'Propósito', 'Estado'],
         cliente_v1, [9, 45, 20, 26, 45, 70, 14, 40, 12], 8)
    nota = libro['Servicios Cliente (Consumidos)']
    nota.append([])
    nota.append(['Nota: sistema aliado BeatPay Virtual (pagos y transferencias). Respuestas obtenidas '
                 'ejecutando el código real de ClienteBodegaAliada; origen: ' + origen + '. Cada llamada se '
                 'registra en BitacoraIntegracion con dirección "saliente". Para capturar respuestas reales '
                 'configure PARTNER_API_URL, PARTNER_LOGIN_PATH, PARTNER_API_USER y PARTNER_API_PASSWORD y '
                 'ejecute: python docs/generar_documentacion.py --en-vivo'])
    ruta_v1 = CARPETA_DOCS / 'E4_Documentacion_Integracion_API_v1.xlsx'
    libro.save(ruta_v1)

    rechazadas = [p for p in pruebas_v0 if p[-1] != 'Aprobado']
    print(f'Generado: {ruta_v0}')
    print(f'Generado: {ruta_v1}  (servicios BeatPay: respuesta {origen})')
    print(f'Pruebas v0: {len(pruebas_v0) - len(rechazadas)} aprobadas, {len(rechazadas)} rechazadas')
    for p in rechazadas:
        print('  RECHAZADA:', p[:5])


if __name__ == '__main__':
    main()
