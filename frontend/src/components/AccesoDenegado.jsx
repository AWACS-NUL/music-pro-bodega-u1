import { NOMBRES_ROL } from '../config/secciones.js'

/**
 * Se muestra cuando el usuario escribe a mano (#/usuarios, #/integracion...)
 * una sección de mayor jerarquía que su rol.
 */
export default function AccesoDenegado({ usuario, seccion }) {
  return (
    <section className="tarjeta acceso-denegado" role="alert">
      <span className="acceso-codigo mono">HTTP 403 · ACCESO RESTRINGIDO</span>
      <h2>Nivel de acceso insuficiente</h2>
      <p>
        La sección <strong>{seccion.titulo}</strong> requiere el rol{' '}
        <strong>{NOMBRES_ROL[seccion.rolMinimo]}</strong> o superior. Tu cuenta{' '}
        <span className="mono">{usuario.username}</span> tiene el rol{' '}
        <strong>{NOMBRES_ROL[usuario.rol]}</strong>.
      </p>
      <p className="nota">Si necesitas este acceso, solicítalo a un Administrador del sistema.</p>
      <a href="#/dashboard" className="boton boton-primario">Volver al Dashboard</a>
    </section>
  )
}
