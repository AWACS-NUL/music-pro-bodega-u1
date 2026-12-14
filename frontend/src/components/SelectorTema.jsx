/**
 * Selector de tema OLED / Claro (dos botones segmentados).
 * Se usa en la barra superior y en la pantalla de Login; el estado vive en App.jsx.
 */
const OPCIONES = [
  { valor: 'oled-dark', texto: 'OLED' },
  { valor: 'light', texto: 'Claro' },
]

export default function SelectorTema({ tema, alCambiarTema, className = '' }) {
  return (
    <div className={`selector-tema ${className}`} role="group" aria-label="Tema de color">
      {OPCIONES.map((opcion) => (
        <button
          key={opcion.valor}
          type="button"
          className={tema === opcion.valor ? 'activo' : ''}
          aria-pressed={tema === opcion.valor}
          onClick={() => alCambiarTema(opcion.valor)}
        >
          {opcion.texto}
        </button>
      ))}
    </div>
  )
}
