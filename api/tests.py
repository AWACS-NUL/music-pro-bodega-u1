from django.contrib.auth.models import User
from rest_framework.test import APITestCase

from bodega.models import (
    Categoria, Marca, Producto, SucursalDestino, OrdenDespacho, DetalleDespacho,
)


class ApiV0Tests(APITestCase):
    """Pruebas de la API interna /api/v0/ (se ejecutan sobre una BD de pruebas vacía)."""

    def setUp(self):
        self.admin = User.objects.create_user('admin_test', password='Clave123!', is_staff=True)
        self.operador = User.objects.create_user('operador_test', password='Clave123!')
        self.categoria = Categoria.objects.create(nombre='Guitarras')
        self.marca = Marca.objects.create(nombre='Fender')
        self.producto = Producto.objects.create(
            codigo='GT-001', nombre='Stratocaster', categoria=self.categoria,
            marca=self.marca, precio_unitario=500000, stock_actual=4,
        )

    def autenticar(self, username):
        r = self.client.post('/api/v0/auth/login/',
                             {'username': username, 'password': 'Clave123!'}, format='json')
        self.assertEqual(r.status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION='Bearer ' + r.data['access'])
        return r.data

    def datos_producto(self, **cambios):
        datos = {
            'codigo': 'GT-002', 'nombre': 'Telecaster', 'categoria': self.categoria.id,
            'marca': self.marca.id, 'precio_unitario': 450000, 'stock_actual': 2, 'stock_minimo': 1,
        }
        datos.update(cambios)
        return datos

    def test_raiz_redirige_a_login(self):
        r = self.client.get('/')
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r['Location'], '/bodega/login/')

    def test_vistas_heredadas_exigen_login(self):
        self.assertEqual(self.client.get('/bodega/').status_code, 302)
        self.assertEqual(self.client.get('/bodega/movimiento/').status_code, 302)

    def test_login_refresh_y_me(self):
        self.assertEqual(self.client.get('/api/v0/auth/me/').status_code, 401)
        tokens = self.autenticar('admin_test')
        r = self.client.post('/api/v0/auth/refresh/', {'refresh': tokens['refresh']}, format='json')
        self.assertEqual(r.status_code, 200)
        r = self.client.get('/api/v0/auth/me/')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data['username'], 'admin_test')
        self.assertEqual(r.data['rol'], 'supervisor')
        self.assertTrue(r.data['is_staff'])

    def test_login_invalido_401(self):
        r = self.client.post('/api/v0/auth/login/',
                             {'username': 'admin_test', 'password': 'mala'}, format='json')
        self.assertEqual(r.status_code, 401)

    def test_listado_sin_token_401(self):
        self.assertEqual(self.client.get('/api/v0/products/').status_code, 401)

    def test_listado_paginado_con_alias(self):
        self.autenticar('operador_test')
        r = self.client.get('/api/v0/products/')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data['count'], 1)
        item = r.data['results'][0]
        self.assertEqual(item['sku'], 'GT-001')
        self.assertEqual(item['precio'], 500000)
        self.assertEqual(item['stock'], 4)
        self.assertEqual(item['categoria_nombre'], 'Guitarras')
        self.assertEqual(item['marca_nombre'], 'Fender')

    def test_catalogos(self):
        self.assertEqual(self.client.get('/api/v0/catalogos/').status_code, 401)
        self.autenticar('operador_test')
        r = self.client.get('/api/v0/catalogos/')
        self.assertEqual(r.status_code, 200)
        for clave in ['categorias', 'marcas', 'proveedores', 'ubicaciones']:
            self.assertIn(clave, r.data)
        self.assertEqual(r.data['categorias'], [{'id': self.categoria.id, 'nombre': 'Guitarras'}])
        self.assertEqual(r.data['marcas'][0]['nombre'], 'Fender')

    def test_buscador_por_sku_o_nombre(self):
        self.autenticar('operador_test')
        self.assertEqual(self.client.get('/api/v0/products/?search=gt-001').data['count'], 1)
        self.assertEqual(self.client.get('/api/v0/products/?search=strato').data['count'], 1)
        self.assertEqual(self.client.get('/api/v0/products/?search=piano').data['count'], 0)

    def test_crud_completo(self):
        self.autenticar('admin_test')
        r = self.client.post('/api/v0/products/', self.datos_producto(), format='json')
        self.assertEqual(r.status_code, 201)
        pk = r.data['id']

        self.assertEqual(self.client.get(f'/api/v0/products/{pk}/').status_code, 200)
        r = self.client.put(f'/api/v0/products/{pk}/', self.datos_producto(nombre='Tele 2'), format='json')
        self.assertEqual(r.status_code, 200)
        r = self.client.patch(f'/api/v0/products/{pk}/', {'stock_actual': 9}, format='json')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data['stock'], 9)
        self.assertEqual(self.client.delete(f'/api/v0/products/{pk}/').status_code, 204)
        self.assertEqual(self.client.get(f'/api/v0/products/{pk}/').status_code, 404)

    def test_validaciones_400(self):
        self.autenticar('admin_test')
        r = self.client.post('/api/v0/products/', self.datos_producto(precio_unitario=0), format='json')
        self.assertEqual(r.status_code, 400)
        self.assertIn('precio_unitario', r.data)
        r = self.client.post('/api/v0/products/', self.datos_producto(stock_actual=-1), format='json')
        self.assertEqual(r.status_code, 400)
        r = self.client.patch(f'/api/v0/products/{self.producto.id}/', {'precio_unitario': -5}, format='json')
        self.assertEqual(r.status_code, 400)

    def test_delete_sin_staff_403(self):
        self.autenticar('operador_test')
        r = self.client.delete(f'/api/v0/products/{self.producto.id}/')
        self.assertEqual(r.status_code, 403)

    def test_delete_protegido_409(self):
        sucursal = SucursalDestino.objects.create(codigo_sucursal='S1', nombre='Centro', direccion='X')
        orden = OrdenDespacho.objects.create(numero_guia='G-1', sucursal_destino=sucursal)
        DetalleDespacho.objects.create(orden=orden, producto=self.producto, cantidad_solicitada=1)
        self.autenticar('admin_test')
        r = self.client.delete(f'/api/v0/products/{self.producto.id}/')
        self.assertEqual(r.status_code, 409)


# ==================== API EXTERNA BILATERAL /api/v1/ ====================

from unittest import mock

import requests
from django.test import TestCase, override_settings

from .cliente_v1 import ClienteBodegaAliada
from .models import BitacoraIntegracion


class ApiV1ProveedorTests(APITestCase):
    """Endpoints que publicamos para la bodega aliada (rol Proveedor)."""

    def setUp(self):
        self.usuario = User.objects.create_user('partner_test', password='Clave123!')
        categoria = Categoria.objects.create(nombre='Guitarras')
        marca = Marca.objects.create(nombre='Fender')
        self.guitarra = Producto.objects.create(
            codigo='GT-001', nombre='Stratocaster', categoria=categoria,
            marca=marca, precio_unitario=500000, stock_actual=4, stock_minimo=2,
        )
        self.agotado = Producto.objects.create(
            codigo='GT-002', nombre='Telecaster', categoria=categoria,
            marca=marca, precio_unitario=450000, stock_actual=0,
        )

    def autenticar(self):
        r = self.client.post('/api/v1/auth/login/',
                             {'username': 'partner_test', 'password': 'Clave123!'}, format='json')
        self.assertEqual(r.status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION='Bearer ' + r.data['access'])

    def solicitud(self, **cambios):
        datos = {
            'sistema_origen': 'BodegaAliada', 'referencia_externa': 'REF-1',
            'sucursal_codigo': 'SUC-01', 'observaciones': 'Prueba',
            'items': [{'sku': 'GT-001', 'cantidad': 2}],
        }
        datos.update(cambios)
        return datos

    def test_sin_token_401(self):
        for ruta in ['/api/v1/productos/', '/api/v1/inventario/',
                     '/api/v1/productos/stock/?sku=GT-001', '/api/v1/solicitudes-productos/']:
            self.assertEqual(self.client.get(ruta).status_code, 401, ruta)

    def test_productos_formato_filtros_y_bitacora(self):
        self.autenticar()
        r = self.client.get('/api/v1/productos/')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.data), 2)
        p = r.data[0]
        for campo in ['id', 'sku', 'codigo', 'nombre', 'categoria', 'precio', 'precio_unitario',
                      'stock_actual', 'stock_minimo', 'disponible', 'activo']:
            self.assertIn(campo, p)
        self.assertEqual(p['sku'], 'GT-001')
        self.assertEqual(p['categoria'], 'Guitarras')
        self.assertEqual(p['precio'], '500000')
        self.assertTrue(p['disponible'])

        self.assertEqual(len(self.client.get('/api/v1/productos/?sku=GT-002').data), 1)
        self.assertEqual(len(self.client.get('/api/v1/productos/?nombre=tele').data), 1)
        self.assertEqual(len(self.client.get('/api/v1/productos/?categoria=bajos').data), 0)
        self.assertEqual(len(self.client.get('/api/v1/productos/?limit=1').data), 1)
        self.assertTrue(BitacoraIntegracion.objects.filter(
            direccion='entrante', servicio='GET /api/v1/productos/').exists())

    def test_inventario_solo_con_stock(self):
        self.autenticar()
        r = self.client.get('/api/v1/inventario/')
        self.assertEqual(r.status_code, 200)
        self.assertEqual([p['sku'] for p in r.data], ['GT-001'])

    def test_stock_400_404_200(self):
        self.autenticar()
        self.assertEqual(self.client.get('/api/v1/productos/stock/').status_code, 400)
        self.assertEqual(self.client.get('/api/v1/productos/stock/?sku=NO-EXISTE').status_code, 404)
        r = self.client.get('/api/v1/productos/stock/?sku=GT-001')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data['sku'], 'GT-001')
        self.assertEqual(r.data['stock_actual'], 4)

    def test_crear_y_consultar_solicitud(self):
        self.autenticar()
        r = self.client.post('/api/v1/solicitudes-productos/', self.solicitud(), format='json')
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.data['estado'], 'PENDIENTE')
        self.assertEqual(r.data['referencia_externa'], 'REF-1')
        self.assertEqual(r.data['items'], [{'sku': 'GT-001', 'cantidad': 2}])

        orden = OrdenDespacho.objects.get(pk=r.data['id'])
        self.assertEqual(orden.detalles.count(), 1)
        self.assertEqual(orden.sucursal_destino.codigo_sucursal, 'SUC-01')
        self.assertTrue(BitacoraIntegracion.objects.filter(
            direccion='entrante', codigo_http=201, sistema_remoto='BodegaAliada').exists())

        r = self.client.get(f'/api/v1/solicitudes-productos/{orden.id}/')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data['estado'], 'PENDIENTE')
        self.assertEqual(r.data['items'][0]['cantidad'], 2)

        r = self.client.get('/api/v1/solicitudes-productos/')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.data), 1)

        self.assertEqual(self.client.get('/api/v1/solicitudes-productos/9999/').status_code, 404)

        # La misma referencia externa no puede registrarse dos veces
        r = self.client.post('/api/v1/solicitudes-productos/', self.solicitud(), format='json')
        self.assertEqual(r.status_code, 409)

    def test_solicitud_invalida_400_sin_crear_orden(self):
        self.autenticar()
        casos = [
            self.solicitud(items=[{'sku': 'GT-001', 'cantidad': 99}]),   # stock insuficiente
            self.solicitud(items=[{'sku': 'NO-EXISTE', 'cantidad': 1}]),  # SKU inexistente
            self.solicitud(items=[{'sku': 'GT-001', 'cantidad': 0}]),     # cantidad inválida
            self.solicitud(items=[]),                                     # sin ítems
            self.solicitud(referencia_externa=''),                        # sin referencia
        ]
        for datos in casos:
            r = self.client.post('/api/v1/solicitudes-productos/', datos, format='json')
            self.assertEqual(r.status_code, 400, datos)
        self.assertEqual(OrdenDespacho.objects.count(), 0)
        self.assertEqual(BitacoraIntegracion.objects.filter(exitoso=False).count(), len(casos))


def respuesta_falsa(status_code, data):
    """Simula un objeto Response de requests."""
    falsa = mock.Mock()
    falsa.status_code = status_code
    falsa.json.return_value = data
    falsa.text = str(data)
    return falsa


@override_settings(PARTNER_API_URL='http://aliada.test', PARTNER_API_USER='u', PARTNER_API_PASSWORD='p')
class ClienteBodegaAliadaTests(TestCase):
    """Cliente HTTP (rol Cliente): se simula la bodega aliada con unittest.mock."""

    LOGIN_OK = {'access': 'token-falso', 'refresh': 'r'}

    @mock.patch('api.cliente_v1.requests.request')
    def test_consultar_stock_ok_con_bearer(self, mock_request):
        mock_request.side_effect = [
            respuesta_falsa(200, self.LOGIN_OK),
            respuesta_falsa(200, {'sku': 'X-1', 'stock_actual': 7}),
        ]
        resultado = ClienteBodegaAliada().consultar_stock('X-1')

        self.assertTrue(resultado['ok'])
        self.assertEqual(resultado['data']['stock_actual'], 7)
        # 1ª llamada: login; 2ª llamada: stock con el token Bearer y timeout=10
        metodo, url = mock_request.call_args_list[0].args
        self.assertEqual((metodo, url), ('POST', 'http://aliada.test/api/v1/auth/login/'))
        llamada = mock_request.call_args_list[1]
        self.assertEqual(llamada.args[1], 'http://aliada.test/api/v1/productos/stock/')
        self.assertEqual(llamada.kwargs['params'], {'sku': 'X-1'})
        self.assertEqual(llamada.kwargs['headers']['Authorization'], 'Bearer token-falso')
        self.assertEqual(llamada.kwargs['timeout'], 10)
        self.assertEqual(BitacoraIntegracion.objects.filter(direccion='saliente', exitoso=True).count(), 2)
        # La contraseña nunca queda en la bitácora
        self.assertNotIn('"p"', BitacoraIntegracion.objects.get(servicio__contains='login').payload_enviado)

    @mock.patch('api.cliente_v1.requests.request')
    def test_crear_y_consultar_solicitud(self, mock_request):
        mock_request.side_effect = [
            respuesta_falsa(200, self.LOGIN_OK),
            respuesta_falsa(201, {'id': 5, 'estado': 'PENDIENTE', 'items': []}),
            respuesta_falsa(200, {'id': 5, 'estado': 'DESPACHADO', 'items': []}),
        ]
        cliente = ClienteBodegaAliada()
        creada = cliente.crear_solicitud({'referencia_externa': 'R1', 'items': [{'sku': 'A', 'cantidad': 1}]})
        self.assertTrue(creada['ok'])
        self.assertEqual(creada['status'], 201)
        consulta = cliente.consultar_solicitud(5)
        self.assertEqual(consulta['data']['estado'], 'DESPACHADO')
        self.assertEqual(mock_request.call_count, 3)  # el token se reutiliza: un solo login

    @mock.patch('api.cliente_v1.requests.request')
    def test_error_de_conexion_no_lanza_excepcion(self, mock_request):
        mock_request.side_effect = requests.exceptions.ConnectionError()
        resultado = ClienteBodegaAliada().listar_productos()
        self.assertFalse(resultado['ok'])
        self.assertEqual(resultado['status'], 0)
        registro = BitacoraIntegracion.objects.get()
        self.assertFalse(registro.exitoso)
        self.assertEqual(registro.codigo_http, 0)

    @mock.patch('api.cliente_v1.requests.request')
    def test_timeout_y_errores_http(self, mock_request):
        mock_request.side_effect = requests.exceptions.Timeout()
        self.assertIn('timeout', ClienteBodegaAliada().listar_productos()['error'])

        mock_request.side_effect = [respuesta_falsa(401, {'detail': 'credenciales'})]
        resultado = ClienteBodegaAliada().listar_productos()
        self.assertEqual(resultado['status'], 401)
        self.assertFalse(resultado['ok'])

        mock_request.side_effect = [respuesta_falsa(200, self.LOGIN_OK),
                                    respuesta_falsa(404, {'detail': 'no existe'})]
        resultado = ClienteBodegaAliada().consultar_stock('NADA')
        self.assertEqual(resultado['status'], 404)
        self.assertIn('404', resultado['error'])


class PanelIntegracionTests(TestCase):
    """Vista web /bodega/integracion/."""

    def setUp(self):
        User.objects.create_user('web_test', password='Clave123!')

    def test_exige_login(self):
        r = self.client.get('/bodega/integracion/')
        self.assertEqual(r.status_code, 302)
        self.assertIn('/bodega/login/', r['Location'])

    @mock.patch('api.cliente_v1.requests.request')
    def test_consulta_stock_desde_el_panel(self, mock_request):
        mock_request.side_effect = [
            respuesta_falsa(200, {'access': 't'}),
            respuesta_falsa(200, {'sku': 'X-1', 'nombre': 'Bajo', 'stock_actual': 3}),
        ]
        self.client.login(username='web_test', password='Clave123!')
        self.assertEqual(self.client.get('/bodega/integracion/').status_code, 200)
        r = self.client.post('/bodega/integracion/', {'accion': 'stock', 'sku': 'X-1'})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Bajo')
        self.assertContains(r, 'GET /api/v1/productos/stock/')  # aparece en la bitácora

    @mock.patch('api.cliente_v1.requests.request', side_effect=requests.exceptions.ConnectionError())
    def test_aliada_caida_no_da_500(self, mock_request):
        self.client.login(username='web_test', password='Clave123!')
        r = self.client.post('/bodega/integracion/', {'accion': 'catalogo'})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'No se pudo conectar')


# ==================== API v0: OPERACIÓN DE LA SPA UNIFICADA ====================

class ApiV0OperacionTests(APITestCase):
    """Dashboard, despachos, integración y usuarios con los 3 niveles jerárquicos."""

    def setUp(self):
        self.administrador = User.objects.create_user('jefe_test', password='Clave123!',
                                                      is_staff=True, is_superuser=True)
        self.supervisor = User.objects.create_user('super_test', password='Clave123!', is_staff=True)
        self.operador = User.objects.create_user('opera_test', password='Clave123!')
        categoria = Categoria.objects.create(nombre='Guitarras')
        marca = Marca.objects.create(nombre='Fender')
        self.guitarra = Producto.objects.create(
            codigo='GT-001', nombre='Stratocaster', categoria=categoria, marca=marca,
            precio_unitario=500000, stock_actual=5, stock_minimo=2,
        )
        self.critico = Producto.objects.create(
            codigo='GT-002', nombre='Telecaster', categoria=categoria, marca=marca,
            precio_unitario=450000, stock_actual=1, stock_minimo=3,
        )
        self.sucursal = SucursalDestino.objects.create(codigo_sucursal='S1', nombre='Centro', direccion='X')

    def autenticar(self, username):
        r = self.client.post('/api/v0/auth/login/',
                             {'username': username, 'password': 'Clave123!'}, format='json')
        self.assertEqual(r.status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION='Bearer ' + r.data['access'])

    def crear_orden(self, cantidad):
        return self.client.post('/api/v0/despachos/', {
            'sucursal_destino': self.sucursal.id,
            'items': [{'sku': 'GT-001', 'cantidad': cantidad}],
        }, format='json')

    # ---------- auth/me y catálogos ----------

    def test_me_devuelve_rol_y_flags(self):
        self.autenticar('jefe_test')
        r = self.client.get('/api/v0/auth/me/')
        for clave in ['id', 'username', 'email', 'first_name', 'last_name', 'rol', 'is_staff', 'is_superuser']:
            self.assertIn(clave, r.data)
        self.assertEqual(r.data['rol'], 'administrador')
        self.autenticar('opera_test')
        self.assertEqual(self.client.get('/api/v0/auth/me/').data['rol'], 'operador')

    def test_catalogos_incluye_sucursales(self):
        self.autenticar('opera_test')
        r = self.client.get('/api/v0/catalogos/')
        self.assertEqual(r.data['sucursales'][0]['id'], self.sucursal.id)
        self.assertEqual(r.data['sucursales'][0]['codigo'], 'S1')

    # ---------- dashboard ----------

    def test_dashboard_kpis(self):
        self.assertEqual(self.client.get('/api/v0/dashboard/').status_code, 401)
        self.autenticar('opera_test')
        r = self.client.get('/api/v0/dashboard/')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data['total_productos'], 2)
        self.assertEqual(r.data['productos_stock_critico'], 1)
        self.assertEqual(r.data['ordenes_pendientes'], 0)
        self.assertEqual(r.data['total_usuarios'], 3)
        self.assertEqual(r.data['productos_criticos'][0]['sku'], 'GT-002')

    # ---------- despachos ----------

    def test_crear_listar_y_detalle_de_orden(self):
        self.autenticar('opera_test')
        r = self.crear_orden(2)
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.data['estado'], 'PENDIENTE')
        self.guitarra.refresh_from_db()
        self.assertEqual(self.guitarra.stock_actual, 5)  # crear NO descuenta stock

        r = self.client.get('/api/v0/despachos/?estado=pendiente')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data['count'], 1)
        self.assertEqual(r.data['results'][0]['total_unidades'], 2)
        orden_id = r.data['results'][0]['id']
        self.assertEqual(self.client.get(f'/api/v0/despachos/{orden_id}/').data['items'][0]['sku'], 'GT-001')
        self.assertEqual(self.client.get('/api/v0/despachos/999/').status_code, 404)

    def test_crear_orden_invalida_400_y_guia_duplicada_409(self):
        self.autenticar('opera_test')
        r = self.client.post('/api/v0/despachos/', {'sucursal_destino': 999, 'items': [
            {'sku': 'NO-EXISTE', 'cantidad': 1}, {'sku': 'GT-001', 'cantidad': 0}]}, format='json')
        self.assertEqual(r.status_code, 400)
        self.assertIn('sucursal_destino', r.data)
        self.assertEqual(len(r.data['items']), 2)
        datos = {'numero_guia': 'G-9', 'sucursal_destino': self.sucursal.id,
                 'items': [{'sku': 'GT-001', 'cantidad': 1}]}
        self.assertEqual(self.client.post('/api/v0/despachos/', datos, format='json').status_code, 201)
        self.assertEqual(self.client.post('/api/v0/despachos/', datos, format='json').status_code, 409)

    def test_despachar_descuenta_stock_y_solo_staff(self):
        self.autenticar('opera_test')
        orden_id = self.crear_orden(3).data['id']
        self.assertEqual(self.client.post(f'/api/v0/despachos/{orden_id}/despachar/').status_code, 403)

        self.autenticar('super_test')
        r = self.client.post(f'/api/v0/despachos/{orden_id}/despachar/')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data['estado'], 'DESPACHADO')
        self.guitarra.refresh_from_db()
        self.assertEqual(self.guitarra.stock_actual, 2)
        # Despachar dos veces la misma orden es un conflicto
        self.assertEqual(self.client.post(f'/api/v0/despachos/{orden_id}/despachar/').status_code, 409)

    def test_despachar_sin_stock_400_sin_cambios(self):
        self.autenticar('super_test')
        orden_id = self.crear_orden(50).data['id']
        r = self.client.post(f'/api/v0/despachos/{orden_id}/despachar/')
        self.assertEqual(r.status_code, 400)
        self.assertIn('GT-001', r.data['items'][0])
        self.guitarra.refresh_from_db()
        self.assertEqual(self.guitarra.stock_actual, 5)
        self.assertEqual(OrdenDespacho.objects.get(pk=orden_id).estado, 'PENDIENTE')

    # ---------- integración ----------

    def test_integracion_solo_supervisor_o_admin(self):
        self.autenticar('opera_test')
        self.assertEqual(self.client.get('/api/v0/integracion/bitacora/').status_code, 403)
        self.assertEqual(self.client.post('/api/v0/integracion/ejecutar/',
                                          {'accion': 'catalogo'}, format='json').status_code, 403)
        BitacoraIntegracion.registrar('entrante', 'GET /api/v1/productos/', 'aliada', 200)
        self.autenticar('super_test')
        r = self.client.get('/api/v0/integracion/bitacora/')
        self.assertEqual(r.status_code, 200)
        self.assertIn('partner_api_url', r.data)
        self.assertEqual(len(r.data['registros']), 1)

    @override_settings(PARTNER_API_URL='http://aliada.test', PARTNER_API_USER='u', PARTNER_API_PASSWORD='p')
    @mock.patch('api.cliente_v1.requests.request')
    def test_ejecutar_stock_delegando_en_el_cliente(self, mock_request):
        mock_request.side_effect = [
            respuesta_falsa(200, {'access': 't'}),
            respuesta_falsa(200, {'sku': 'X-1', 'stock_actual': 7}),
        ]
        self.autenticar('super_test')
        r = self.client.post('/api/v0/integracion/ejecutar/', {'accion': 'stock', 'sku': 'X-1'}, format='json')
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.data['ok'])
        self.assertEqual(r.data['data']['stock_actual'], 7)
        self.assertEqual(BitacoraIntegracion.objects.filter(direccion='saliente').count(), 2)

    @mock.patch('api.cliente_v1.requests.request', side_effect=requests.exceptions.ConnectionError())
    def test_ejecutar_aliada_caida_502_y_validaciones_400(self, mock_request):
        self.autenticar('jefe_test')
        r = self.client.post('/api/v0/integracion/ejecutar/', {'accion': 'catalogo'}, format='json')
        self.assertEqual(r.status_code, 502)
        self.assertFalse(r.data['ok'])
        self.assertIn('No se pudo conectar', r.data['error'])
        for cuerpo in [{'accion': 'otra'}, {'accion': 'stock'}, {'accion': 'estado', 'solicitud_id': 'x'},
                       {'accion': 'solicitar', 'items': []}]:
            self.assertEqual(self.client.post('/api/v0/integracion/ejecutar/', cuerpo,
                                              format='json').status_code, 400, cuerpo)

    # ---------- usuarios ----------

    def test_usuarios_solo_administrador(self):
        for username in ['opera_test', 'super_test']:
            self.autenticar(username)
            self.assertEqual(self.client.get('/api/v0/usuarios/').status_code, 403)
            self.assertEqual(self.client.patch(f'/api/v0/usuarios/{self.operador.id}/',
                                               {'is_active': False}, format='json').status_code, 403)
        self.autenticar('jefe_test')
        r = self.client.get('/api/v0/usuarios/')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data['count'], 3)

    def test_crear_usuario_con_hash_y_validaciones(self):
        self.autenticar('jefe_test')
        r = self.client.post('/api/v0/usuarios/', {'username': 'nuevo', 'password': '123'}, format='json')
        self.assertEqual(r.status_code, 400)
        self.assertIn('password', r.data)
        r = self.client.post('/api/v0/usuarios/', {'username': 'nuevo', 'password': 'Bodega#2026x',
                                                   'rol': 'supervisor'}, format='json')
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.data['rol'], 'supervisor')
        usuario = User.objects.get(username='nuevo')
        self.assertTrue(usuario.password.startswith('pbkdf2_sha256$'))
        self.assertTrue(usuario.check_password('Bodega#2026x'))
        r = self.client.post('/api/v0/usuarios/', {'username': 'NUEVO', 'password': 'Bodega#2026x'}, format='json')
        self.assertEqual(r.status_code, 409)

    def test_patch_rol_activo_y_proteccion_propia(self):
        self.autenticar('jefe_test')
        url = f'/api/v0/usuarios/{self.operador.id}/'
        r = self.client.patch(url, {'rol': 'supervisor', 'is_active': False}, format='json')
        self.assertEqual(r.status_code, 200)
        self.operador.refresh_from_db()
        self.assertTrue(self.operador.is_staff)
        self.assertFalse(self.operador.is_active)
        self.assertEqual(self.client.patch(url, {'rol': 'jefe'}, format='json').status_code, 400)

        propio = f'/api/v0/usuarios/{self.administrador.id}/'
        self.assertEqual(self.client.patch(propio, {'is_active': False}, format='json').status_code, 400)
        self.assertEqual(self.client.patch(propio, {'rol': 'operador'}, format='json').status_code, 400)
        self.administrador.refresh_from_db()
        self.assertTrue(self.administrador.is_active and self.administrador.is_superuser)
        self.assertEqual(self.client.patch('/api/v0/usuarios/999/', {}, format='json').status_code, 404)
