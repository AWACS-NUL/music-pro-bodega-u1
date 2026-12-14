import { useEffect, useState } from 'react'
import Alerta from '../components/Alerta.jsx'
import Badge from '../components/Badge.jsx'
import OndaSonora from '../components/OndaSonora.jsx'
import { tieneAcceso, buscarSeccion } from '../config/secciones.js'
import { navegar } from '../hooks/useRutaHash.js'
import { obtenerDashboard } from '../services/api.js'

const SEGUNDOS_REFRESCO = 30

const numero = (valor) => Number(valor || 0).toLocaleString('es-CL')

/**
 * Tarjeta de un indicador: valor grande + etiqueta + nota opcional.
 * onda: modo de OndaSonora de fondo (solo para indicadores en estado de alerta).
 */
function Kpi({ etiqueta, valor, nota, estado = 'neutro', onda = null, alHacerClic }) {
  return (
    <button type="button" className={`kpi kpi-${estado}`} onClick={alHacerClic} disabled={!alHacerClic}>
      {onda && <OndaSonora modo={onda} className="onda-fondo" />}
      <span className="kpi-etiqueta">{etiqueta}</span>
      <span className="kpi-valor mono">{valor}</span>
      {nota && <span className="kpi-nota">{nota}</span>}
    </button>
  )
}

/** Dashboard ejecutivo: GET /api/v0/dashboard/ (se refresca cada 30 segundos). */
export default function Dashboard({ usuario }) {
  const [datos, setDatos] = useState(null)
  const [error, setError] = useState('')
  const [actualizado, setActualizado] = useState(null)

  useEffect(() => {
    cargar()
    const intervalo = setInterval(cargar, SEGUNDOS_REFRESCO * 1000)
    return () => clearInterval(intervalo)
  }, [])

  async function cargar() {
    try {
      setDatos(await obtenerDashboard())
      setActualizado(new Date())
      setError('')
    } catch (err) {
      if (err.status !== 401) setError(err.message)
    }
  }

  if (!datos) {
    return error ? <Alerta tipo="error" mensaje={error} /> : <p className="nota">Cargando indicadores…</p>
  }

  const porcentajeCritico = datos.total_productos
    ? ((datos.productos_stock_critico / datos.total_productos) * 100).toFixed(1)
    : '0.0'
  const veIntegracion = tieneAcceso(usuario, buscarSeccion('integracion'))
  const veUsuarios = tieneAcceso(usuario, buscarSeccion('usuarios'))
  // Onda del encabezado de alertas: roja si algún producto está sin stock, ámbar si solo hay stock bajo
  const hayQuiebre = datos.productos_criticos.some((p) => p.stock_actual === 0)
  const ondaAlertas = hayQuiebre ? 'critico' : datos.productos_criticos.length > 0 ? 'advertencia' : null

  return (
    <>
      <Alerta tipo="error" mensaje={error} />

      <div className="barra-estado">
        <span>
          Indicadores en vivo · actualización automática cada {SEGUNDOS_REFRESCO} s · último corte{' '}
          <span className="mono">{actualizado?.toLocaleTimeString('es-CL')}</span>
        </span>
        <button type="button" className="boton boton-mini" onClick={cargar}>Actualizar</button>
      </div>

      <section className="kpis">
        <Kpi etiqueta="Productos en catálogo" valor={numero(datos.total_productos)} nota="SKU registrados"
             alHacerClic={() => navegar('productos')} />
        <Kpi etiqueta="Stock crítico" valor={numero(datos.productos_stock_critico)}
             nota={`${porcentajeCritico}% del catálogo · stock ≤ mínimo`}
             estado={datos.productos_stock_critico > 0 ? 'critico' : 'ok'}
             onda={datos.productos_stock_critico > 0 ? 'critico' : null} />
        <Kpi etiqueta="Órdenes pendientes" valor={numero(datos.ordenes_pendientes)} nota="En preparación"
             estado={datos.ordenes_pendientes > 0 ? 'alerta' : 'ok'}
             alHacerClic={() => navegar('despachos', { estado: 'PENDIENTE' })} />
        <Kpi etiqueta="Usuarios del sistema" valor={numero(datos.total_usuarios)} nota="Cuentas registradas"
             alHacerClic={veUsuarios ? () => navegar('usuarios') : null} />
        <Kpi etiqueta="Intercambios B2B" valor={numero(datos.total_integraciones)} nota="Registros en bitácora"
             alHacerClic={veIntegracion ? () => navegar('integracion') : null} />
      </section>

      <section className="tarjeta">
        <div className={`encabezado-seccion encabezado-onda ${ondaAlertas ? `encabezado-${ondaAlertas}` : ''}`}>
          {ondaAlertas && <OndaSonora modo={ondaAlertas} className="onda-fondo" />}
          <h2>Alertas de stock crítico</h2>
          <span className="nota">Los {datos.productos_criticos.length} productos con menor stock disponible</span>
        </div>
        <div className="tabla-scroll">
          <table className="tabla-densa">
            <thead>
              <tr>
                <th>ID</th>
                <th>SKU</th>
                <th>Producto</th>
                <th>Categoría</th>
                <th>Marca</th>
                <th className="numero">Stock</th>
                <th className="numero">Mínimo</th>
                <th>Estado</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {datos.productos_criticos.map((p) => (
                <tr key={p.id}>
                  <td className="mono">{p.id}</td>
                  <td className="mono">{p.sku}</td>
                  <td>{p.nombre}</td>
                  <td>{p.categoria}</td>
                  <td>{p.marca}</td>
                  <td className="numero mono">{p.stock_actual}</td>
                  <td className="numero mono">{p.stock_minimo}</td>
                  <td>
                    {p.stock_actual === 0
                      ? <Badge tipo="critico">Sin stock</Badge>
                      : <Badge tipo="alerta">Bajo mínimo</Badge>}
                  </td>
                  <td>
                    <button type="button" className="boton boton-mini"
                            onClick={() => navegar('productos', { buscar: p.sku })}>
                      Reponer →
                    </button>
                  </td>
                </tr>
              ))}
              {datos.productos_criticos.length === 0 && (
                <tr><td colSpan="9" className="vacio">No hay productos bajo el stock mínimo.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </section>
    </>
  )
}
