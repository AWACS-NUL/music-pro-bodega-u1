import { useEffect, useState } from 'react'
import Badge from '../components/Badge.jsx'
import OndaSonora from '../components/OndaSonora.jsx'
import SelectorTema from '../components/SelectorTema.jsx'
import { NOMBRES_ROL } from '../config/secciones.js'
import { API_URL, expiracionToken } from '../services/api.js'

const formatoHora = new Intl.DateTimeFormat('es-CL', { hour: '2-digit', minute: '2-digit', second: '2-digit' })

const MINUTOS_AVISO_TOKEN = 10 // bajo este umbral el indicador del token pasa a ámbar

/** Minutos restantes del access token (o null si no se pudo leer). */
function minutosRestantes() {
  const expira = expiracionToken()
  if (!expira) return null
  return Math.max(0, Math.round((expira.getTime() - Date.now()) / 60000))
}

/**
 * Barra superior de la consola.
 *  - Fila principal (siempre visible): título de la vista, alertas activas (vigencia del token JWT),
 *    selector de tema OLED / Claro, botón para plegar la telemetría, usuario y "Cerrar sesión".
 *  - Fila de telemetría (plegable): API conectada, hora de inicio de sesión y reloj.
 */
export default function Header({
  usuario,
  tituloSeccion,
  inicioSesion,
  alCerrarSesion,
  tema,
  alCambiarTema,
  compacto,
  alCambiarCompacto,
}) {
  const [ahora, setAhora] = useState(new Date())

  // El reloj y el contador del token se refrescan cada segundo
  useEffect(() => {
    const intervalo = setInterval(() => setAhora(new Date()), 1000)
    return () => clearInterval(intervalo)
  }, [])

  const restante = minutosRestantes()
  const tokenPorVencer = restante !== null && restante < MINUTOS_AVISO_TOKEN
  const nombre = [usuario.first_name, usuario.last_name].filter(Boolean).join(' ')

  return (
    <header className={`header ${compacto ? 'header-compacto' : ''}`}>
      <OndaSonora modo="reposo" className="onda-fondo onda-header" />

      <div className="header-fila">
        <div className="header-titulo">
          <span className="header-ruta">bodega / {tituloSeccion.toLowerCase()}</span>
          <h1>{tituloSeccion}</h1>
        </div>

        {/* Alertas activas: el color solo aparece cuando el token está por vencer */}
        <div className="header-alertas">
          <span className={`indicador ${tokenPorVencer ? 'indicador-alerta' : ''}`} title="Vigencia del access token">
            <span className="indicador-punto" />
            Token JWT · <span className="mono">{restante === null ? '—' : `${restante} min`}</span>
          </span>
        </div>

        <div className="header-controles">
          <SelectorTema tema={tema} alCambiarTema={alCambiarTema} />
          <button
            type="button"
            className="boton-icono"
            onClick={() => alCambiarCompacto(!compacto)}
            title={compacto ? 'Mostrar telemetría' : 'Ocultar telemetría (modo compacto)'}
            aria-label={compacto ? 'Mostrar telemetría' : 'Ocultar telemetría (modo compacto)'}
            aria-expanded={!compacto}
          >
            {compacto ? '▾' : '▴'}
          </button>
        </div>

        <div className="header-usuario">
          <div className="header-identidad">
            <strong>{usuario.username}</strong>
            <small>{nombre || usuario.email || 'sin nombre registrado'}</small>
          </div>
          <Badge tipo={`rol-${usuario.rol}`}>{NOMBRES_ROL[usuario.rol]}</Badge>
          <button type="button" className="boton boton-claro" onClick={alCerrarSesion}>
            Cerrar sesión
          </button>
        </div>
      </div>

      {!compacto && (
        <dl className="telemetria">
          <div>
            <dt>API</dt>
            <dd className="mono">{API_URL.replace(/^https?:\/\//, '')}</dd>
          </div>
          <div>
            <dt>Sesión desde</dt>
            <dd className="mono">{formatoHora.format(inicioSesion)}</dd>
          </div>
          <div>
            <dt>Hora</dt>
            <dd className="mono">{formatoHora.format(ahora)}</dd>
          </div>
        </dl>
      )}
    </header>
  )
}
