import { useEffect, useState } from 'react'
import Alerta from '../../components/Alerta.jsx'
import BuscarPorId from './BuscarPorId.jsx'
import FilaProducto from './FilaProducto.jsx'
import FormularioProducto from './FormularioProducto.jsx'
import { eliminarProducto, listarProductos } from '../../services/api.js'

const TAMANO_PAGINA = 25 // debe coincidir con PAGE_SIZE de settings.py

/**
 * Gestión CRUD de productos (/api/v0/products/):
 * listado paginado + buscador, consulta por ID, crear, editar (PUT),
 * stock rápido (PATCH) y eliminar (DELETE).
 */
export default function Productos({ usuario, parametros = {} }) {
  // El Dashboard puede abrir esta vista ya filtrada: #/productos?buscar=<SKU>
  const busquedaInicial = parametros.buscar || ''
  // El botón Eliminar se muestra a todos a propósito: el backend decide (403 si no es staff)
  const esStaff = usuario.is_staff
  const [datos, setDatos] = useState({ count: 0, next: null, previous: null, results: [] })
  const [pagina, setPagina] = useState(1)
  const [textoBusqueda, setTextoBusqueda] = useState(busquedaInicial)
  const [busquedaActiva, setBusquedaActiva] = useState(busquedaInicial)
  const [cargando, setCargando] = useState(false)
  const [mensaje, setMensaje] = useState({ tipo: '', texto: '' })

  // Formulario: null = oculto, {} = crear, {producto} = editar
  const [formulario, setFormulario] = useState(null)

  useEffect(() => {
    cargar({ busqueda: busquedaInicial }, 1)
  }, [])

  function mostrar(tipo, texto) {
    setMensaje({ tipo, texto })
  }

  /** Carga una página: con una URL next/previous de DRF o con la búsqueda indicada. */
  async function cargar(opciones, numeroPagina) {
    setCargando(true)
    try {
      setDatos(await listarProductos(opciones))
      setPagina(numeroPagina)
    } catch (error) {
      if (error.status !== 401) mostrar('error', error.message)
    } finally {
      setCargando(false)
    }
  }

  function recargarPaginaActual() {
    // Se vuelve a la primera página de la búsqueda activa (simple y siempre válido)
    cargar({ busqueda: busquedaActiva }, 1)
  }

  function buscar(evento) {
    evento.preventDefault()
    const texto = textoBusqueda.trim()
    setBusquedaActiva(texto)
    cargar({ busqueda: texto }, 1)
  }

  function limpiarBusqueda() {
    setTextoBusqueda('')
    setBusquedaActiva('')
    cargar({ busqueda: '' }, 1)
  }

  async function eliminar(producto) {
    if (!window.confirm(`¿Eliminar el producto ${producto.sku} - ${producto.nombre}?`)) return
    try {
      await eliminarProducto(producto.id)
      mostrar('exito', `Producto ${producto.sku} eliminado (HTTP 204).`)
      recargarPaginaActual()
    } catch (error) {
      if (error.status === 403) {
        mostrar('error', `⛔ ${error.message} (HTTP 403)`)
      } else if (error.status === 404) {
        mostrar('error', 'Producto inexistente: ya fue eliminado por otro usuario.')
      } else if (error.status !== 401) {
        mostrar('error', error.message)
      }
    }
  }

  function alGuardar(producto, esNuevo) {
    setFormulario(null)
    mostrar('exito', esNuevo
      ? `Producto ${producto.sku} creado con ID ${producto.id} (HTTP 201).`
      : `Producto ${producto.sku} actualizado (HTTP 200).`)
    recargarPaginaActual()
  }

  const totalPaginas = Math.max(1, Math.ceil(datos.count / TAMANO_PAGINA))

  return (
    <>
      <Alerta tipo={mensaje.tipo} mensaje={mensaje.texto} alCerrar={() => mostrar('', '')} />

      <BuscarPorId />

      {formulario && (
        <FormularioProducto
          producto={formulario.producto}
          alGuardar={alGuardar}
          alCancelar={() => setFormulario(null)}
        />
      )}

      <section className="tarjeta">
        <div className="encabezado-seccion">
          <h2>Inventario de productos</h2>
          <button type="button" className="boton boton-primario" onClick={() => setFormulario({})}>
            + Nuevo producto
          </button>
        </div>

        <form className="buscador" onSubmit={buscar}>
          <input
            placeholder="Buscar por SKU exacto o parte del nombre"
            value={textoBusqueda}
            onChange={(e) => setTextoBusqueda(e.target.value)}
          />
          <button type="submit" className="boton">Buscar</button>
          {busquedaActiva && (
            <button type="button" className="boton boton-claro" onClick={limpiarBusqueda}>
              Limpiar
            </button>
          )}
        </form>

        <p className="resumen">
          Total de registros: <strong>{datos.count.toLocaleString('es-CL')}</strong> · Página{' '}
          <strong>{pagina}</strong> de {totalPaginas.toLocaleString('es-CL')}
          {busquedaActiva && <> · Búsqueda: “{busquedaActiva}”</>}
          {cargando && <span className="cargando-mini"> · cargando…</span>}
          {!esStaff && <span className="nota"> · Tu rol no permite eliminar (el servidor responderá 403).</span>}
        </p>

        <div className="tabla-scroll">
          <table className="tabla-densa">
            <thead>
              <tr>
                <th>ID</th>
                <th>SKU</th>
                <th>Nombre</th>
                <th>Categoría</th>
                <th>Marca</th>
                <th className="numero">Precio</th>
                <th>Stock (PATCH)</th>
                <th>Acciones</th>
              </tr>
            </thead>
            <tbody>
              {datos.results.map((producto) => (
                <FilaProducto
                  key={producto.id}
                  producto={producto}
                  alEditar={() => setFormulario({ producto })}
                  alEliminar={() => eliminar(producto)}
                  alMensaje={mostrar}
                />
              ))}
              {!cargando && datos.results.length === 0 && (
                <tr>
                  <td colSpan="8" className="vacio">No hay productos para mostrar.</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>

        <div className="paginacion">
          <button
            type="button"
            className="boton"
            disabled={!datos.previous || cargando}
            onClick={() => cargar({ url: datos.previous }, pagina - 1)}
          >
            ← Anterior
          </button>
          <span>Página {pagina}</span>
          <button
            type="button"
            className="boton"
            disabled={!datos.next || cargando}
            onClick={() => cargar({ url: datos.next }, pagina + 1)}
          >
            Siguiente →
          </button>
        </div>
      </section>
    </>
  )
}
