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
