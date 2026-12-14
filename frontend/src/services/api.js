/**
 * Cliente HTTP centralizado para la API interna /api/v0/ de Django.
 *
 * Responsabilidades:
 *  1. Guardar los tokens JWT (access y refresh) en localStorage.
 *  2. Adjuntar "Authorization: Bearer <access>" en cada petición protegida.
 *  3. Si el backend responde 401, renovar el access UNA sola vez con /auth/refresh/.
 *     Si la renovación falla, limpiar la sesión y avisar a la App para volver al Login.
 *  4. Traducir errores de red y HTTP a mensajes amigables (sin trazas técnicas).
 */

// La URL base se configura en frontend/.env (VITE_API_URL)
export const API_URL = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000/api/v0'

export const MENSAJE_SESION_EXPIRADA = 'Sesión expirada, vuelve a iniciar sesión'

// Nombre del evento que escucha App.jsx para volver a la pantalla de Login
export const EVENTO_SESION_EXPIRADA = 'sesion-expirada'

const CLAVE_ACCESS = 'access'
const CLAVE_REFRESH = 'refresh'

/** Error con el código HTTP y el cuerpo JSON de la respuesta (status 0 = sin conexión). */
export class ApiError extends Error {
  constructor(status, data, mensaje) {
    super(mensaje)
    this.status = status
    this.data = data
  }
}

// ==================== MANEJO DE TOKENS ====================

export function guardarTokens(access, refresh) {
  localStorage.setItem(CLAVE_ACCESS, access)
  if (refresh) localStorage.setItem(CLAVE_REFRESH, refresh)
}

export function haySesion() {
  return Boolean(localStorage.getItem(CLAVE_ACCESS))
}

export function cerrarSesion() {
  localStorage.removeItem(CLAVE_ACCESS)
  localStorage.removeItem(CLAVE_REFRESH)
}

/** Pide un nuevo access token usando el refresh. Devuelve true si lo consiguió. */
async function renovarToken() {
  const refresh = localStorage.getItem(CLAVE_REFRESH)
  if (!refresh) return false
  try {
    const respuesta = await fetch(`${API_URL}/auth/refresh/`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh }),
    })
    if (!respuesta.ok) return false
    const datos = await respuesta.json()
    guardarTokens(datos.access, datos.refresh) // refresh solo viene si el backend lo rota
    return true
  } catch {
    return false
  }
}

// ==================== MENSAJES DE ERROR ====================

function mensajeSegunCodigo(status, data) {
  const detalle = data && typeof data.detail === 'string' ? data.detail : null
  switch (status) {
    case 400:
      return 'Revisa los datos ingresados: hay campos con errores.'
    case 401:
      return detalle || 'No autorizado.'
    case 403:
      return `Acceso denegado: ${detalle || 'no tienes permisos para esta acción.'}`
    case 404:
      return 'Recurso inexistente.'
    case 409:
      return `Conflicto: ${detalle || 'la operación no se puede realizar.'}`
    case 502:
      // El backend respondió, pero la bodega aliada falló o está caída (error controlado)
      return (data && data.error) || 'La bodega aliada no respondió correctamente.'
    default:
      // 500 u otros: nunca se muestra el cuerpo (podría traer trazas de Django)
      return 'Ocurrió un error en el servidor. Intenta nuevamente en unos minutos.'
  }
}

// ==================== PETICIÓN GENÉRICA ====================

/**
 * @param {string} ruta  Ruta relativa ("/products/") o URL completa (los "next"/"previous" de DRF).
 * @param {object} opciones  { metodo, cuerpo, autenticada, reintentar }
 */
export async function peticion(ruta, { metodo = 'GET', cuerpo, autenticada = true, reintentar = true } = {}) {
  const url = ruta.startsWith('http') ? ruta : `${API_URL}${ruta}`
  const headers = { Accept: 'application/json' }
  if (cuerpo !== undefined) headers['Content-Type'] = 'application/json'
  if (autenticada) {
    const access = localStorage.getItem(CLAVE_ACCESS)
    if (access) headers.Authorization = `Bearer ${access}`
  }

  let respuesta
  try {
    respuesta = await fetch(url, {
      method: metodo,
      headers,
      body: cuerpo !== undefined ? JSON.stringify(cuerpo) : undefined,
    })
  } catch {
    // fetch solo lanza excepción cuando no hay respuesta (servidor apagado, sin red, CORS)
    throw new ApiError(0, null, 'No se pudo conectar con el servidor. Verifica que la API esté en ejecución.')
  }

  // Token vencido o inválido: se intenta renovar una vez y se repite la petición
  if (respuesta.status === 401 && autenticada) {
    if (reintentar && (await renovarToken())) {
      return peticion(ruta, { metodo, cuerpo, autenticada, reintentar: false })
    }
    cerrarSesion()
    window.dispatchEvent(new Event(EVENTO_SESION_EXPIRADA))
    throw new ApiError(401, null, MENSAJE_SESION_EXPIRADA)
  }

  // 204 No Content no trae cuerpo; un 500 de Django puede traer HTML en vez de JSON
  let data = null
  if (respuesta.status !== 204) {
    try {
      data = await respuesta.json()
    } catch {
      data = null
    }
  }

  if (!respuesta.ok) {
    throw new ApiError(respuesta.status, data, mensajeSegunCodigo(respuesta.status, data))
  }
  return data
}

// ==================== ENDPOINTS DE LA API v0 ====================

/** POST /auth/login/ -> guarda access y refresh. 401 = credenciales inválidas. */
export async function login(username, password) {
  const datos = await peticion('/auth/login/', {
    metodo: 'POST',
    cuerpo: { username, password },
    autenticada: false,
  })
  guardarTokens(datos.access, datos.refresh)
  return datos
}

/** GET /auth/me/ -> { id, username, email, first_name, last_name, rol, is_staff, is_superuser } */
export function obtenerUsuario() {
  return peticion('/auth/me/')
}

/** GET /catalogos/ -> { categorias, marcas, proveedores, ubicaciones, sucursales } */
export function obtenerCatalogos() {
  return peticion('/catalogos/')
}

/**
 * GET /products/ paginado. Si se entrega una URL "next"/"previous" de DRF se usa tal cual
 * (ya incluye ?page= y ?search=); si no, se arma la primera página con el texto buscado.
 */
export function listarProductos({ url = null, busqueda = '' } = {}) {
  if (url) return peticion(url)
  const parametros = busqueda ? `?search=${encodeURIComponent(busqueda)}` : ''
  return peticion(`/products/${parametros}`)
}

export function obtenerProducto(id) {
  return peticion(`/products/${id}/`)
}

export function crearProducto(datos) {
  return peticion('/products/', { metodo: 'POST', cuerpo: datos })
}

/** PUT: reemplazo completo (se envían todos los campos). */
export function actualizarProducto(id, datos) {
  return peticion(`/products/${id}/`, { metodo: 'PUT', cuerpo: datos })
}

/** PATCH: solo cambia el stock. */
export function actualizarStock(id, stockActual) {
  return peticion(`/products/${id}/`, { metodo: 'PATCH', cuerpo: { stock_actual: stockActual } })
}

export function eliminarProducto(id) {
  return peticion(`/products/${id}/`, { metodo: 'DELETE' })
}

// ==================== OPERACIÓN DE LA SPA UNIFICADA ====================

/** Arma "?clave=valor&..." omitiendo los valores vacíos. */
function consulta(parametros) {
  const texto = new URLSearchParams(
    Object.entries(parametros).filter(([, valor]) => valor !== '' && valor !== null && valor !== undefined),
  ).toString()
  return texto ? `?${texto}` : ''
}

/** GET /dashboard/ -> KPIs y los 8 productos más críticos. */
export function obtenerDashboard() {
  return peticion('/dashboard/')
}

/** GET /despachos/ paginado (25). Acepta URL next/previous de DRF o filtro de estado. */
export function listarDespachos({ url = null, estado = '' } = {}) {
  if (url) return peticion(url)
  return peticion(`/despachos/${consulta({ estado })}`)
}

export function obtenerDespacho(id) {
  return peticion(`/despachos/${id}/`)
}

/** POST /despachos/ con { numero_guia?, sucursal_destino, items: [{ sku, cantidad }] } */
export function crearDespacho(datos) {
  return peticion('/despachos/', { metodo: 'POST', cuerpo: datos })
}

/** POST /despachos/<id>/despachar/ (solo Supervisor/Administrador): descuenta el stock. */
export function procesarDespacho(id) {
  return peticion(`/despachos/${id}/despachar/`, { metodo: 'POST' })
}

/** GET /integracion/bitacora/ -> { partner_api_url, registros: [...] } */
export function obtenerBitacora(direccion = '') {
  return peticion(`/integracion/bitacora/${consulta({ direccion })}`)
}

/** POST /integracion/ejecutar/ con { accion: 'cuenta_propia' | 'validar_cuenta' | 'transferir' | 'estado_transferencia', ... } (BeatPay Virtual) */
export function ejecutarIntegracion(datos) {
  return peticion('/integracion/ejecutar/', { metodo: 'POST', cuerpo: datos })
}

/** GET /usuarios/ paginado (solo Administrador). */
export function listarUsuarios({ url = null, busqueda = '' } = {}) {
  if (url) return peticion(url)
  return peticion(`/usuarios/${consulta({ search: busqueda })}`)
}

/** POST /usuarios/ con { username, password, email, first_name, last_name, rol } */
export function crearUsuario(datos) {
  return peticion('/usuarios/', { metodo: 'POST', cuerpo: datos })
}

/** PATCH /usuarios/<id>/ con { rol } y/o { is_active } */
export function actualizarUsuario(id, cambios) {
  return peticion(`/usuarios/${id}/`, { metodo: 'PATCH', cuerpo: cambios })
}

/**
 * Lee la fecha de expiración (exp) del access token guardado.
 * El payload de un JWT es JSON en base64url: no se valida aquí, solo se muestra en la telemetría.
 */
export function expiracionToken() {
  const access = localStorage.getItem(CLAVE_ACCESS)
  if (!access) return null
  try {
    const base64 = access.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')
    const payload = JSON.parse(atob(base64))
    return payload.exp ? new Date(payload.exp * 1000) : null
  } catch {
    return null
  }
}
