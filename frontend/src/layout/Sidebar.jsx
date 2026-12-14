import OndaSonora from '../components/OndaSonora.jsx'
import { NOMBRES_ROL, SECCIONES, tieneAcceso } from '../config/secciones.js'

/** Estados del sidebar, en el orden en que se recorren con el botón o con Ctrl + B. */
export const ESTADOS_SIDEBAR = ['expandido', 'compacto', 'oculto']

export function siguienteEstadoSidebar(estado) {
  const indice = ESTADOS_SIDEBAR.indexOf(estado)
  return ESTADOS_SIDEBAR[(indice + 1) % ESTADOS_SIDEBAR.length]
}

const TEXTO_BOTON = {
  expandido: 'Compactar menú (Ctrl + B)',
  compacto: 'Ocultar menú (Ctrl + B)',
}

/**
 * Menú lateral fijo. Solo lista las secciones permitidas para el rol del usuario,
 * agrupadas por nivel (Operación / Supervisión / Administración).
 *
 * estado:
 *  - "expandido" (240px): logo, onda de fondo, sigla + nombre de cada sección y nivel de acceso.
 *  - "compacto"  (56px):  solo las siglas; el nombre aparece como tooltip al pasar el cursor.
 *  - "oculto"    (0px):   no se ve; queda un botón flotante para restaurarlo.
 */
export default function Sidebar({ usuario, seccionActual, estado, alCambiarEstado }) {
  const visibles = SECCIONES.filter((seccion) => tieneAcceso(usuario, seccion))
  const grupos = [...new Set(visibles.map((seccion) => seccion.grupo))]
  const oculto = estado === 'oculto'

  return (
    <>
      <aside className={`sidebar sidebar-${estado}`} aria-hidden={oculto}>
        {/* Tejido de ondas verticales que cubre todo el sidebar, de arriba abajo */}
        <OndaSonora modo="tejido" orientacion="vertical" className="onda-fondo onda-sidebar" />

        <div className="sidebar-marca">
          <span className="sidebar-logo">MP</span>
          <div className="sidebar-marca-texto">
            <strong>MusicPro</strong>
            <small>Bodega Central · WMS</small>
          </div>
          <button
            type="button"
            className="boton-icono sidebar-colapsar"
            onClick={() => alCambiarEstado(siguienteEstadoSidebar(estado))}
            title={TEXTO_BOTON[estado]}
            aria-label={TEXTO_BOTON[estado]}
            tabIndex={oculto ? -1 : 0}
          >
            ‹
          </button>
        </div>

        <nav>
          {grupos.map((grupo) => (
            <div key={grupo} className="sidebar-grupo">
              <span className="sidebar-titulo-grupo">{grupo}</span>
              {visibles
                .filter((seccion) => seccion.grupo === grupo)
                .map((seccion) => (
                  <a
                    key={seccion.id}
                    href={`#/${seccion.id}`}
                    className={`sidebar-enlace ${seccionActual === seccion.id ? 'activo' : ''}`}
                    data-tooltip={seccion.titulo}
                    aria-label={seccion.titulo}
                    tabIndex={oculto ? -1 : 0}
                  >
                    <span className="sidebar-codigo">{seccion.codigo}</span>
                    <span className="sidebar-nombre">{seccion.titulo}</span>
                  </a>
                ))}
            </div>
          ))}
        </nav>

        <div className="sidebar-pie">
          Nivel de acceso: <strong>{NOMBRES_ROL[usuario.rol]}</strong>
        </div>
      </aside>

      {oculto && (
        <button
          type="button"
          className="sidebar-restaurar"
          onClick={() => alCambiarEstado('expandido')}
          title="Mostrar menú (Ctrl + B)"
          aria-label="Mostrar menú (Ctrl + B)"
        >
          ☰
        </button>
      )}
    </>
  )
}
