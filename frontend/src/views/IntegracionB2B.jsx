import { useEffect, useState } from 'react'
import Alerta from '../components/Alerta.jsx'
import Badge from '../components/Badge.jsx'
import { ejecutarIntegracion, obtenerBitacora } from '../services/api.js'

const SEGUNDOS_REFRESCO = 10
const formatoHora = new Intl.DateTimeFormat('es-CL', { dateStyle: 'short', timeStyle: 'medium' })

/**
 * Integración bilateral con la bodega aliada (solo Supervisor/Administrador).
 * Las 4 operaciones pasan por POST /api/v0/integracion/ejecutar/, que delega en
 * ClienteBodegaAliada (requests + JWT Bearer). La bitácora se refresca cada 10 s.
 */
export default function IntegracionB2B() {
  const [bitacora, setBitacora] = useState({ partner_api_url: '', registros: [] })
  const [direccion, setDireccion] = useState('')
  const [resultado, setResultado] = useState(null) // { accion, ok, status_remoto, data, error }
  const [errores, setErrores] = useState({})
  const [ejecutando, setEjecutando] = useState('')
  const [mensaje, setMensaje] = useState({ tipo: '', texto: '' })

  // Campos de los 4 formularios
  const [nombre, setNombre] = useState('')
  const [sku, setSku] = useState('')
  const [solicitud, setSolicitud] = useState({ referencia_externa: '', sucursal_codigo: '', observaciones: '', items: 'GT-001,1' })
  const [solicitudId, setSolicitudId] = useState('')

  useEffect(() => {
    cargarBitacora()
    const intervalo = setInterval(cargarBitacora, SEGUNDOS_REFRESCO * 1000)
    return () => clearInterval(intervalo)
  }, [direccion])

  async function cargarBitacora() {
    try {
      setBitacora(await obtenerBitacora(direccion))
    } catch (error) {
      if (error.status !== 401) setMensaje({ tipo: 'error', texto: error.message })
    }
  }

  /** Convierte el texto "SKU,cantidad" (una línea por ítem) en la lista del contrato v1. */
  function leerItems(texto) {
    return texto
      .split('\n')
      .map((linea) => linea.trim())
      .filter(Boolean)
      .map((linea) => {
        const [skuItem = '', cantidad = ''] = linea.split(',').map((parte) => parte.trim())
        return { sku: skuItem, cantidad: Number(cantidad) || 0 }
      })
  }

  async function ejecutar(evento, datos) {
    evento.preventDefault()
    setEjecutando(datos.accion)
    setErrores({})
    setMensaje({ tipo: '', texto: '' })
    try {
      const respuesta = await ejecutarIntegracion(datos)
      setResultado(respuesta)
      setMensaje({ tipo: 'exito', texto: `Bodega aliada respondió HTTP ${respuesta.status_remoto}.` })
    } catch (error) {
      if (error.status === 502) {
        // Error controlado: la aliada respondió con error o no respondió (status_remoto 0)
        setResultado(error.data)
        setMensaje({ tipo: 'error', texto: `${error.message} (HTTP 502)` })
      } else if (error.status === 400 && error.data) {
        setErrores(error.data)
        setMensaje({ tipo: 'error', texto: 'Revisa los datos de la operación (HTTP 400).' })
      } else if (error.status !== 401) {
        setMensaje({ tipo: 'error', texto: error.message })
      }
    } finally {
      setEjecutando('')
      cargarBitacora() // cada llamada queda registrada como 'saliente'
    }
  }

  const errorDe = (campo) =>
    errores[campo] ? <small className="error-campo">{[].concat(errores[campo]).join(' ')}</small> : null

  function boton(accion, texto) {
    return (
      <button type="submit" className="boton boton-primario" disabled={Boolean(ejecutando)}>
        {ejecutando === accion ? 'Consultando…' : texto}
      </button>
    )
  }

  return (
    <>
      <div className="barra-estado">
        <span>
          Bodega aliada: <span className="mono">{bitacora.partner_api_url || '—'}</span> · autenticación JWT Bearer
        </span>
      </div>

      <Alerta tipo={mensaje.tipo} mensaje={mensaje.texto} alCerrar={() => setMensaje({ tipo: '', texto: '' })} />

      <section className="operaciones">
        <form className="tarjeta operacion" onSubmit={(e) => ejecutar(e, { accion: 'catalogo', nombre })}>
          <span className="operacion-metodo mono">GET /api/v1/productos/</span>
          <h2>Catálogo externo</h2>
          <label>
            Filtrar por nombre (opcional)
            <input value={nombre} onChange={(e) => setNombre(e.target.value)} placeholder="Ej: guitarra" />
          </label>
          {boton('catalogo', 'Consultar catálogo')}
        </form>

        <form className="tarjeta operacion" onSubmit={(e) => ejecutar(e, { accion: 'stock', sku })}>
          <span className="operacion-metodo mono">GET /api/v1/productos/stock/?sku=</span>
          <h2>Stock por SKU</h2>
          <label>
            SKU remoto *
            <input className={`mono ${errores.sku ? 'invalido' : ''}`} value={sku} onChange={(e) => setSku(e.target.value)} />
            {errorDe('sku')}
          </label>
          {boton('stock', 'Consultar stock')}
        </form>

        <form
          className="tarjeta operacion"
          onSubmit={(e) => ejecutar(e, { accion: 'solicitar', ...solicitud, items: leerItems(solicitud.items) })}
        >
          <span className="operacion-metodo mono">POST /api/v1/solicitudes-productos/</span>
          <h2>Enviar solicitud</h2>
          <div className="grilla-2">
            <label>
              Referencia externa *
              <input value={solicitud.referencia_externa} maxLength={26}
                     className={errores.referencia_externa ? 'invalido' : ''}
                     onChange={(e) => setSolicitud({ ...solicitud, referencia_externa: e.target.value })} />
              {errorDe('referencia_externa')}
            </label>
            <label>
              Código sucursal *
              <input value={solicitud.sucursal_codigo} maxLength={20}
                     className={errores.sucursal_codigo ? 'invalido' : ''}
                     onChange={(e) => setSolicitud({ ...solicitud, sucursal_codigo: e.target.value })} />
              {errorDe('sucursal_codigo')}
            </label>
          </div>
          <label>
            Ítems (una línea por ítem: SKU,cantidad) *
            <textarea rows="3" className={`mono ${errores.items ? 'invalido' : ''}`} value={solicitud.items}
                      onChange={(e) => setSolicitud({ ...solicitud, items: e.target.value })} />
            {errorDe('items')}
          </label>
          <label>
            Observaciones
            <input value={solicitud.observaciones}
                   onChange={(e) => setSolicitud({ ...solicitud, observaciones: e.target.value })} />
          </label>
          {boton('solicitar', 'Enviar solicitud')}
        </form>

        <form className="tarjeta operacion" onSubmit={(e) => ejecutar(e, { accion: 'estado', solicitud_id: solicitudId })}>
          <span className="operacion-metodo mono">GET /api/v1/solicitudes-productos/&lt;id&gt;/</span>
          <h2>Estado de solicitud</h2>
          <label>
            ID de la solicitud *
            <input type="number" min="1" className={errores.solicitud_id ? 'invalido' : ''}
                   value={solicitudId} onChange={(e) => setSolicitudId(e.target.value)} />
            {errorDe('solicitud_id')}
          </label>
          {boton('estado', 'Consultar estado')}
        </form>
      </section>

      {resultado && <ResultadoRemoto resultado={resultado} />}

      <section className="tarjeta">
        <div className="encabezado-seccion">
          <h2>Bitácora de integración</h2>
          <div className="filtros">
            {[['', 'Todas'], ['entrante', 'Entrantes'], ['saliente', 'Salientes']].map(([valor, texto]) => (
              <button key={valor} type="button" className={`filtro ${direccion === valor ? 'activo' : ''}`}
                      onClick={() => setDireccion(valor)}>
                {texto}
              </button>
            ))}
            <span className="nota">en vivo · cada {SEGUNDOS_REFRESCO} s · últimos 25</span>
          </div>
        </div>
        <div className="tabla-scroll">
          <table className="tabla-densa">
            <thead>
              <tr>
                <th>Fecha</th>
                <th>Dirección</th>
                <th>Servicio</th>
                <th>Sistema remoto</th>
                <th className="numero">HTTP</th>
                <th>Resultado</th>
                <th>Resumen</th>
              </tr>
            </thead>
            <tbody>
              {bitacora.registros.map((r) => (
                <tr key={r.id}>
                  <td className="mono">{formatoHora.format(new Date(r.fecha))}</td>
                  <td>
                    <Badge tipo={r.direccion === 'entrante' ? 'info' : 'neutro'}>
                      {r.direccion === 'entrante' ? '↓ Entrante' : '↑ Saliente'}
                    </Badge>
                  </td>
                  <td className="mono">{r.servicio}</td>
                  <td>{r.sistema_remoto}</td>
                  <td className="numero mono">{r.codigo_http || '—'}</td>
                  <td><Badge tipo={r.exitoso ? 'ok' : 'critico'}>{r.exitoso ? 'Éxito' : 'Fallo'}</Badge></td>
                  <td className="celda-recortada" title={r.respuesta_resumen}>{r.respuesta_resumen}</td>
                </tr>
              ))}
              {bitacora.registros.length === 0 && (
                <tr><td colSpan="7" className="vacio">Aún no hay intercambios registrados.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </section>
    </>
  )
}

/** Muestra la respuesta de la bodega aliada: tabla para el catálogo, JSON para lo demás. */
function ResultadoRemoto({ resultado }) {
  const esCatalogo = resultado.accion === 'catalogo' && Array.isArray(resultado.data)
  return (
    <section className="tarjeta">
      <div className="encabezado-seccion">
        <h2>Respuesta de la bodega aliada</h2>
        <Badge tipo={resultado.ok ? 'ok' : 'critico'}>
          {resultado.ok ? 'OK' : 'ERROR'} · HTTP {resultado.status_remoto || 'sin respuesta'}
        </Badge>
      </div>
      {resultado.error && <p className="texto-critico">{resultado.error}</p>}
      {esCatalogo ? (
        <div className="tabla-scroll">
          <table className="tabla-densa">
            <thead>
              <tr><th>SKU</th><th>Nombre</th><th>Categoría</th><th className="numero">Precio</th><th className="numero">Stock</th></tr>
            </thead>
            <tbody>
              {resultado.data.map((p, i) => (
                <tr key={p.id ?? i}>
                  <td className="mono">{p.sku ?? p.codigo}</td>
                  <td>{p.nombre}</td>
                  <td>{typeof p.categoria === 'object' ? p.categoria?.nombre : p.categoria}</td>
                  <td className="numero mono">{p.precio ?? p.precio_unitario}</td>
                  <td className="numero mono">{p.stock_actual ?? p.stock}</td>
                </tr>
              ))}
              {resultado.data.length === 0 && <tr><td colSpan="5" className="vacio">Catálogo vacío.</td></tr>}
            </tbody>
          </table>
        </div>
      ) : (
        resultado.data && <pre className="json">{JSON.stringify(resultado.data, null, 2)}</pre>
      )}
    </section>
  )
}
