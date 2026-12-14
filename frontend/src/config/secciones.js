/**
 * Mapa de secciones de la SPA y nivel jerárquico mínimo para verlas.
 *
 * El rol viene de GET /api/v0/auth/me/ (el backend lo deriva de is_staff / is_superuser).
 * Ocultar un enlace NO es seguridad: el backend vuelve a validar cada petición (403).
 * Este mapa solo decide qué mostrar en el Sidebar y cuándo mostrar "acceso insuficiente".
 */

export const NIVELES = {
  operador: 1,
  supervisor: 2,
  administrador: 3,
}

export const NOMBRES_ROL = {
  operador: 'Operador',
  supervisor: 'Supervisor',
  administrador: 'Administrador',
}

export const SECCIONES = [
  { id: 'dashboard', titulo: 'Dashboard', grupo: 'Operación', codigo: 'DSH', rolMinimo: 'operador' },
  { id: 'productos', titulo: 'Inventario', grupo: 'Operación', codigo: 'INV', rolMinimo: 'operador' },
  { id: 'despachos', titulo: 'Despachos', grupo: 'Operación', codigo: 'DSP', rolMinimo: 'operador' },
  { id: 'integracion', titulo: 'Integración B2B', grupo: 'Supervisión', codigo: 'B2B', rolMinimo: 'supervisor' },
  { id: 'usuarios', titulo: 'Usuarios', grupo: 'Administración', codigo: 'USR', rolMinimo: 'administrador' },
]

export const SECCION_INICIAL = 'dashboard'

export function buscarSeccion(id) {
  return SECCIONES.find((seccion) => seccion.id === id) || null
}

/** true si el rol del usuario alcanza el nivel mínimo de la sección. */
export function tieneAcceso(usuario, seccion) {
  return (NIVELES[usuario.rol] || 0) >= NIVELES[seccion.rolMinimo]
}
