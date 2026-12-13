"""
Cliente HTTP de la API Externa Bilateral v1 (Evaluación 4) - Rol CLIENTE.

Consume los endpoints /api/v1/ de la bodega aliada usando 'requests' y un token JWT Bearer.
Cada llamada (incluido el login) queda registrada en BitacoraIntegracion con dirección 'saliente'.

Nunca lanza excepciones hacia la vista: todos los métodos devuelven un diccionario
    {'ok': bool, 'status': int, 'data': <json o None>, 'error': <texto o None>}
donde status = 0 significa que no hubo respuesta (servidor caído o timeout).
"""
import json

import requests
from django.conf import settings

from .models import BitacoraIntegracion

TIMEOUT_SEGUNDOS = 10


class ClienteBodegaAliada:

    def __init__(self, base_url=None, usuario=None, clave=None):
        # Por defecto se usan las variables de entorno leídas en settings.py
        self.base_url = (base_url or settings.PARTNER_API_URL).rstrip('/')
        self.usuario = usuario or settings.PARTNER_API_USER
        self.clave = clave or settings.PARTNER_API_PASSWORD
        self.token = None

    # ---------- Núcleo: una sola función hace todas las llamadas HTTP ----------

    def _llamar(self, metodo, ruta, params=None, payload=None, con_token=True):
        url = f'{self.base_url}{ruta}'
        servicio = f'{metodo} {ruta}'
        headers = {'Accept': 'application/json'}
        if con_token and self.token:
            headers['Authorization'] = f'Bearer {self.token}'

        # En la bitácora no se guarda la contraseña
        if ruta.endswith('/auth/login/'):
            payload_log = json.dumps({'username': self.usuario, 'password': '********'})
        elif payload is not None:
            payload_log = json.dumps(payload, ensure_ascii=False)
        else:
            payload_log = json.dumps(params or {}, ensure_ascii=False)

        try:
            respuesta = requests.request(metodo, url, params=params, json=payload,
                                         headers=headers, timeout=TIMEOUT_SEGUNDOS)
        except requests.exceptions.Timeout:
            return self._registrar_fallo(servicio, payload_log, 'Tiempo de espera agotado (timeout).')
        except requests.exceptions.ConnectionError:
            return self._registrar_fallo(servicio, payload_log, 'No se pudo conectar con la bodega aliada.')
        except requests.exceptions.RequestException as exc:
            return self._registrar_fallo(servicio, payload_log, f'Error de red: {exc}')

        # La respuesta puede no ser JSON (por ejemplo una página de error HTML)
        try:
            data = respuesta.json()
        except ValueError:
            data = None

        ok = 200 <= respuesta.status_code < 300
        error = None if ok else self._mensaje_error(respuesta.status_code, data)
        resumen = respuesta.text if ok else error

        BitacoraIntegracion.registrar(
            direccion='saliente',
            servicio=servicio,
            sistema_remoto=self.base_url,
            codigo_http=respuesta.status_code,
            payload=payload_log,
            respuesta=resumen,
            exitoso=ok,
        )
        return {'ok': ok, 'status': respuesta.status_code, 'data': data, 'error': error}

    def _registrar_fallo(self, servicio, payload_log, mensaje):
        BitacoraIntegracion.registrar(
            direccion='saliente', servicio=servicio, sistema_remoto=self.base_url,
            codigo_http=0, payload=payload_log, respuesta=mensaje, exitoso=False,
        )
        return {'ok': False, 'status': 0, 'data': None, 'error': mensaje}

    @staticmethod
    def _mensaje_error(codigo, data):
        mensajes = {
            400: 'Solicitud inválida (400).',
            401: 'No autorizado: credenciales o token inválidos (401).',
            403: 'Acceso prohibido (403).',
            404: 'Recurso no encontrado (404).',
            409: 'Conflicto: el recurso ya existe (409).',
        }
        texto = mensajes.get(codigo, f'Error HTTP {codigo}.')
        if data:
            texto += f' Detalle: {json.dumps(data, ensure_ascii=False)}'
        return texto

    # ---------- Autenticación ----------

    def autenticar(self):
        """POST {PARTNER_API_URL}/api/v1/auth/login/ -> guarda el access token."""
        resultado = self._llamar('POST', '/api/v1/auth/login/',
                                 payload={'username': self.usuario, 'password': self.clave},
                                 con_token=False)
        if resultado['ok']:
            self.token = (resultado['data'] or {}).get('access')
            if not self.token:
                resultado = {'ok': False, 'status': resultado['status'], 'data': None,
                             'error': 'El login no devolvió un token "access".'}
        return resultado

    def _llamar_autenticado(self, metodo, ruta, params=None, payload=None):
        """Obtiene el token si falta y, si el token venció (401), reintenta una sola vez."""
        if not self.token:
            login = self.autenticar()
            if not login['ok']:
                return login

        resultado = self._llamar(metodo, ruta, params=params, payload=payload)
        if resultado['status'] == 401:
            self.token = None
            login = self.autenticar()
            if not login['ok']:
                return login
            resultado = self._llamar(metodo, ruta, params=params, payload=payload)
        return resultado

    # ---------- Métodos públicos del contrato ----------

    def listar_productos(self, **filtros):
        """GET /api/v1/productos/ (filtros opcionales: sku, nombre, categoria)."""
        params = {k: v for k, v in filtros.items() if v}
        return self._llamar_autenticado('GET', '/api/v1/productos/', params=params)

    def consultar_stock(self, sku):
        """GET /api/v1/productos/stock/?sku=<sku>"""
        return self._llamar_autenticado('GET', '/api/v1/productos/stock/', params={'sku': sku})

    def crear_solicitud(self, payload):
        """POST /api/v1/solicitudes-productos/ con sistema_origen, referencia_externa, items, etc."""
        return self._llamar_autenticado('POST', '/api/v1/solicitudes-productos/', payload=payload)

    def consultar_solicitud(self, solicitud_id):
        """GET /api/v1/solicitudes-productos/<id>/"""
        return self._llamar_autenticado('GET', f'/api/v1/solicitudes-productos/{solicitud_id}/')
