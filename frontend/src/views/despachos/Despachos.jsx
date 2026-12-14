import { Fragment, useEffect, useState } from 'react'
import Alerta from '../../components/Alerta.jsx'
import { BadgeEstado } from '../../components/Badge.jsx'
import Paginacion from '../../components/Paginacion.jsx'
import { listarDespachos, obtenerDespacho, procesarDespacho } from '../../services/api.js'
import FormularioDespacho from './FormularioDespacho.jsx'

const ESTADOS = [
  { valor: '', nombre: 'Todos' },
  { valor: 'PENDIENTE', nombre: 'En preparación' },
  { valor: 'DESPACHADO', nombre: 'En tránsito' },
  { valor: 'ENTREGADO', nombre: 'Recibido' },
  { valor: 'CANCELADO', nombre: 'Anulado' },
]

const formatoFecha = new Intl.DateTimeFormat('es-CL', { dateStyle: 'short', timeStyle: 'short' })

/**
 * Órdenes de despacho (/api/v0/despachos/):
 * listado paginado con filtro por estado, detalle desplegable, creación con varios ítems
 * y botón "Procesar despacho" (solo Supervisor/Administrador) que descuenta el stock.
 */
export default function Despachos({ usuario, parametros = {} }) {
  const puedeDespachar = usuario.is_staff || usuario.is_superuser
  const [estado, setEstado] = useState(parametros.estado || '')
  const [datos, setDatos] = useState({ count: 0, next: null, previous: null, results: [] })
  const [pagina, setPagina] = useState(1)
  const [cargando, setCargando] = useState(false)
  const [mensaje, setMensaje] = useState({ tipo: '', texto: '' })
  const [mostrarFormulario, setMostrarFormulario] = useState(false)
  const [detalle, setDetalle] = useState(null) // orden desplegada con sus ítems
  const [procesando, setProcesando] = useState(null) // id de la orden que se está despachando

  useEffect(() => {
    cargar({ estado }, 1)
  }, [estado])

  function mostrar(tipo, texto) {
    setMensaje({ tipo, texto })
  }

  async function cargar(opciones, numeroPagina) {
    setCargando(true)
    try {
      setDatos(await listarDespachos(opciones))
      setPagina(numeroPagina)
    } catch (error) {
      if (error.status !== 401) mostrar('error', error.message)
    } finally {
      setCargando(false)
    }
  }

  async function alternarDetalle(orden) {
    if (detalle?.id === orden.id) {
      setDetalle(null)
      return
    }
    try {
      setDetalle(await obtenerDespacho(orden.id))
    } catch (error) {
      if (error.status !== 401) mostrar('error', error.message)
    }
  }

  async function despachar(orden) {
    if (!window.confirm(`¿Procesar el despacho de la guía ${orden.numero_guia}? Se descontará el stock.`)) return
    setProcesando(orden.id)
    try {
      const actualizada = await procesarDespacho(orden.id)
      mostrar('exito', `Guía ${actualizada.numero_guia} despachada: stock descontado (HTTP 200).`)
      setDetalle(actualizada)
      cargar({ estado }, 1)
    } catch (error) {
      if (error.status === 400 && error.data?.items) {
        mostrar('error', `Stock insuficiente (HTTP 400): ${error.data.items.join(' ')}`)
      } else if (error.status === 409) {
        mostrar('advertencia', `${error.message} (HTTP 409)`)
      } else if (error.status !== 401) {
        mostrar('error', error.message)
      }
    } finally {
      setProcesando(null)
    }
  }

  function alCrear(orden) {
    setMostrarFormulario(false)
    mostrar('exito', `Orden ${orden.numero_guia} creada con ${orden.items.length} ítem(s) en estado PENDIENTE (HTTP 201).`)
    setDetalle(orden)
    if (estado === '' || estado === 'PENDIENTE') cargar({ estado }, 1)
    else setEstado('PENDIENTE')
  }

  return (
    <>
      <Alerta tipo={mensaje.tipo} mensaje={mensaje.texto} alCerrar={() => mostrar('', '')} />

      {mostrarFormulario && (
        <FormularioDespacho alCrear={alCrear} alCancelar={() => setMostrarFormulario(false)} />
      )}

      <section className="tarjeta">
        <div className="encabezado-seccion">
          <h2>Órdenes de despacho</h2>
          <button type="button" className="boton boton-primario" onClick={() => setMostrarFormulario(true)}>
            + Nueva orden
          </button>
        </div>

        <div className="filtros">
          {ESTADOS.map((opcion) => (
            <button
              key={opcion.valor}
              type="button"
              className={`filtro ${estado === opcion.valor ? 'activo' : ''}`}
              onClick={() => setEstado(opcion.valor)}
            >
              {opcion.nombre}
            </button>
          ))}
          {cargando && <span className="nota">cargando…</span>}
        </div>

        {!puedeDespachar && (
          <p className="nota">
            Tu rol (Operador) puede crear órdenes; procesar el despacho requiere Supervisor o Administrador.
          </p>
        )}

        <div className="tabla-scroll">
          <table className="tabla-densa">
            <thead>
              <tr>
                <th>ID</th>
                <th>N° guía</th>
                <th>Sucursal destino</th>
                <th>Creación</th>
                <th className="numero">Ítems</th>
                <th className="numero">Unidades</th>
                <th>Estado</th>
                <th>Acciones</th>
              </tr>
            </thead>
            <tbody>
              {datos.results.map((orden) => (
                <Fragment key={orden.id}>
                  <tr className={detalle?.id === orden.id ? 'fila-activa' : ''}>
                    <td className="mono">{orden.id}</td>
                    <td className="mono">{orden.numero_guia}</td>
                    <td>{orden.sucursal}</td>
                    <td className="mono">{formatoFecha.format(new Date(orden.fecha_creacion))}</td>
                    <td className="numero mono">{orden.total_items}</td>
                    <td className="numero mono">{orden.total_unidades}</td>
                    <td><BadgeEstado estado={orden.estado} nombre={orden.estado_nombre} /></td>
                    <td className="acciones">
                      <button type="button" className="boton boton-mini" onClick={() => alternarDetalle(orden)}>
                        {detalle?.id === orden.id ? 'Ocultar' : 'Detalle'}
                      </button>
                      {puedeDespachar && orden.estado === 'PENDIENTE' && (
                        <button
                          type="button"
                          className="boton boton-mini boton-primario"
                          disabled={procesando === orden.id}
                          onClick={() => despachar(orden)}
                        >
                          {procesando === orden.id ? 'Procesando…' : 'Procesar despacho'}
                        </button>
                      )}
                    </td>
                  </tr>
                  {detalle?.id === orden.id && (
                    <tr className="fila-detalle">
                      <td colSpan="8">
                        <table className="tabla-anidada">
                          <thead>
                            <tr>
                              <th>SKU</th>
                              <th>Producto</th>
                              <th className="numero">Cantidad</th>
                              <th className="numero">Stock actual</th>
                            </tr>
                          </thead>
                          <tbody>
                            {detalle.items.map((item, indice) => (
                              <tr key={indice}>
                                <td className="mono">{item.sku}</td>
                                <td>{item.nombre}</td>
                                <td className="numero mono">{item.cantidad}</td>
                                <td className={`numero mono ${item.stock_actual < item.cantidad && detalle.estado === 'PENDIENTE' ? 'texto-critico' : ''}`}>
                                  {item.stock_actual}
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </td>
                    </tr>
                  )}
                </Fragment>
              ))}
              {!cargando && datos.results.length === 0 && (
                <tr><td colSpan="8" className="vacio">No hay órdenes para este filtro.</td></tr>
              )}
            </tbody>
          </table>
        </div>

        <Paginacion datos={datos} pagina={pagina} cargando={cargando} alCambiar={(url, n) => cargar({ url }, n)} />
      </section>
    </>
  )
}
