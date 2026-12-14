import OndaSonora from './OndaSonora.jsx'

/** Qué onda acompaña a cada tipo de alerta (el color lo pone index.css). */
const MODO_ONDA = {
  error: 'critico',
  advertencia: 'advertencia',
  exito: 'exito',
  info: 'reposo',
}

/**
 * Mensaje visible para el usuario.
 * tipo: "exito" | "error" | "advertencia" | "info"
 * De fondo se dibuja una onda sonora que se perturba según la gravedad del mensaje.
 */
export default function Alerta({ tipo = 'info', mensaje, alCerrar }) {
  if (!mensaje) return null
  return (
    <div className={`alerta alerta-${tipo}`} role="alert">
      <OndaSonora modo={MODO_ONDA[tipo] || 'reposo'} className="onda-fondo" />
      <span>{mensaje}</span>
      {alCerrar && (
        <button type="button" className="alerta-cerrar" onClick={alCerrar} aria-label="Cerrar">
          ×
        </button>
      )}
    </div>
  )
}
