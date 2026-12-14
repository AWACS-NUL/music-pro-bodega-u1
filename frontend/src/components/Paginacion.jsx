const TAMANO_PAGINA = 25 // debe coincidir con PAGE_SIZE de settings.py

/**
 * Controles de paginación para respuestas de DRF { count, next, previous }.
 * alCambiar(url, numeroPagina) recibe la URL next/previous tal como la entrega el backend.
 */
export default function Paginacion({ datos, pagina, cargando, alCambiar }) {
  const totalPaginas = Math.max(1, Math.ceil(datos.count / TAMANO_PAGINA))
  return (
    <div className="paginacion">
      <span className="nota">
        {datos.count.toLocaleString('es-CL')} registros · página {pagina.toLocaleString('es-CL')} de{' '}
        {totalPaginas.toLocaleString('es-CL')}
      </span>
      <div className="paginacion-botones">
        <button
          type="button"
          className="boton boton-mini"
          disabled={!datos.previous || cargando}
          onClick={() => alCambiar(datos.previous, pagina - 1)}
        >
          ← Anterior
        </button>
        <button
          type="button"
          className="boton boton-mini"
          disabled={!datos.next || cargando}
          onClick={() => alCambiar(datos.next, pagina + 1)}
        >
          Siguiente →
        </button>
      </div>
    </div>
  )
}
