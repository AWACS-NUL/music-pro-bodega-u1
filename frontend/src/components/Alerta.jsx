/**
 * Mensaje visible para el usuario.
 * tipo: "exito" | "error" | "advertencia" | "info"
 */
export default function Alerta({ tipo = 'info', mensaje, alCerrar }) {
  if (!mensaje) return null
  return (
    <div className={`alerta alerta-${tipo}`} role="alert">
      <span>{mensaje}</span>
      {alCerrar && (
        <button type="button" className="alerta-cerrar" onClick={alCerrar} aria-label="Cerrar">
          ×
        </button>
      )}
    </div>
  )
}
