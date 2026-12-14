import { useEffect, useState } from 'react'
import Alerta from '../components/Alerta.jsx'
import Badge from '../components/Badge.jsx'
import { ejecutarIntegracion, obtenerBitacora } from '../services/api.js'

const SEGUNDOS_REFRESCO = 10
const formatoHora = new Intl.DateTimeFormat('es-CL', { dateStyle: 'short', timeStyle: 'medium' })
const formatoCLP = new Intl.NumberFormat('es-CL', { style: 'currency', currency: 'CLP', maximumFractionDigits: 0 })

/** Modalidades de pago: valor que espera el backend, texto del selector y endpoint de BeatPay. */
const MODALIDADES = {
  saliente: { texto: 'Transferencia desde cuenta propia', endpoint: 'POST /api/v1/transferencias/' },
  entrante: { texto: 'Transferencia entrante', endpoint: 'POST /api/v1/transferencias/entrantes/' },
}

/** Identificador externo sugerido (único por segundo): MP-AAAAMMDD-HHMMSS */
function nuevoIdentificador() {
  const ahora = new Date()
  const dos = (n) => String(n).padStart(2, '0')
  return `MP-${ahora.getFullYear()}${dos(ahora.getMonth() + 1)}${dos(ahora.getDate())}` +
    `-${dos(ahora.getHours())}${dos(ahora.getMinutes())}${dos(ahora.getSeconds())}`
}

const PAGO_INICIAL = { modo: 'saliente', cuenta_destino: '', monto: '', identificador_externo: '', descripcion: '' }

/**
 * Integración B2B con BeatPay Virtual (pagos y transferencias) - solo Supervisor/Administrador.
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
  const [cuentaId, setCuentaId] = useState('')
  const [pago, setPago] = useState({ ...PAGO_INICIAL, identificador_externo: nuevoIdentificador() })
  const [transferenciaId, setTransferenciaId] = useState('')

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

  async function ejecutar(evento, datos) {
    evento.preventDefault()
    setEjecutando(datos.accion)
    setErrores({})
    setMensaje({ tipo: '', texto: '' })
    try {
      const respuesta = await ejecutarIntegracion(datos)
      setResultado(respuesta)
      setMensaje({ tipo: 'exito', texto: `BeatPay Virtual respondió HTTP ${respuesta.status_remoto}.` })
      if (datos.accion === 'transferir') {
        // El ID del movimiento creado queda listo para consultar su estado
        if (respuesta.data?.id) setTransferenciaId(String(respuesta.data.id))
        setPago({ ...PAGO_INICIAL, modo: pago.modo, identificador_externo: nuevoIdentificador() })
      }
    } catch (error) {
      if (error.status === 502) {
        // Error controlado: BeatPay respondió con error o no respondió (status_remoto 0)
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

  const cambiarPago = (campo) => (e) => setPago({ ...pago, [campo]: e.target.value })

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
          BeatPay Virtual: <span className="mono">{bitacora.partner_api_url || '—'}</span> · autenticación JWT Bearer
        </span>
      </div>

      <Alerta tipo={mensaje.tipo} mensaje={mensaje.texto} alCerrar={() => setMensaje({ tipo: '', texto: '' })} />

      <section className="operaciones">
        <form className="tarjeta operacion" onSubmit={(e) => ejecutar(e, { accion: 'cuenta_propia' })}>
          <span className="operacion-metodo mono">GET /api/v1/cuentas/propia/ + /saldo/</span>
          <h2>Cuenta y Saldo Propio</h2>
          <p className="nota">Consulta la cuenta asignada a MusicPro en BeatPay y su saldo disponible en CLP.</p>
          {boton('cuenta_propia', 'Consultar cuenta y saldo')}
        </form>

        <form className="tarjeta operacion" onSubmit={(e) => ejecutar(e, { accion: 'validar_cuenta', cuenta_id: cuentaId })}>
          <span className="operacion-metodo mono">GET /api/v1/cuentas/validacion/?id=</span>
          <h2>Validar Cuenta Destino</h2>
          <label>
            ID de cuenta *
            <input className={`mono ${errores.cuenta_id ? 'invalido' : ''}`} value={cuentaId} maxLength={64}
                   onChange={(e) => setCuentaId(e.target.value)} placeholder="Ej: CTA-0002" />
            {errorDe('cuenta_id')}
          </label>
          {boton('validar_cuenta', 'Validar')}
        </form>

        <form className="tarjeta operacion" onSubmit={(e) => ejecutar(e, { accion: 'transferir', ...pago })}>
          <span className="operacion-metodo mono">{MODALIDADES[pago.modo].endpoint}</span>
          <h2>Registrar Pago / Transferencia B2B</h2>
          <label>
            Modalidad *
            <select value={pago.modo} className={errores.modo ? 'invalido' : ''} onChange={cambiarPago('modo')}>
              {Object.entries(MODALIDADES).map(([valor, { texto }]) => (
                <option key={valor} value={valor}>{texto}</option>
              ))}
            </select>
            {errorDe('modo')}
          </label>
          <div className="grilla-2">
            <label>
              Cuenta destino *
              <input className={`mono ${errores.cuenta_destino ? 'invalido' : ''}`} value={pago.cuenta_destino}
                     maxLength={64} onChange={cambiarPago('cuenta_destino')} />
              {errorDe('cuenta_destino')}
            </label>
            <label>
              Monto CLP *
              <input type="number" min="1" step="1" className={`mono ${errores.monto ? 'invalido' : ''}`}
                     value={pago.monto} onChange={cambiarPago('monto')} />
              {errorDe('monto')}
            </label>
          </div>
          <label>
            Identificador externo *
            <input className={`mono ${errores.identificador_externo ? 'invalido' : ''}`} maxLength={64}
                   value={pago.identificador_externo} onChange={cambiarPago('identificador_externo')} />
            {errorDe('identificador_externo')}
          </label>
          <label>
            Descripción
            <input value={pago.descripcion} maxLength={200} onChange={cambiarPago('descripcion')}
                   placeholder="Ej: Pago orden de despacho G-15" />
          </label>
          {boton('transferir', 'Registrar transferencia')}
        </form>

        <form className="tarjeta operacion"
              onSubmit={(e) => ejecutar(e, { accion: 'estado_transferencia', transferencia_id: transferenciaId })}>
          <span className="operacion-metodo mono">GET /api/v1/transferencias/&lt;id&gt;/estado/</span>
          <h2>Consultar Estado de Transferencia</h2>
          <label>
            ID de movimiento *
            <input className={`mono ${errores.transferencia_id ? 'invalido' : ''}`} maxLength={64}
                   value={transferenciaId} onChange={(e) => setTransferenciaId(e.target.value)} />
            {errorDe('transferencia_id')}
          </label>
          {boton('estado_transferencia', 'Consultar')}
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

/** Muestra la respuesta de BeatPay: tabla densa para la cuenta propia, JSON para lo demás. */
function ResultadoRemoto({ resultado }) {
  const cuenta = resultado.accion === 'cuenta_propia' && resultado.ok ? resultado.data : null
  return (
    <section className="tarjeta">
      <div className="encabezado-seccion">
        <h2>Respuesta de BeatPay Virtual</h2>
        <Badge tipo={resultado.ok ? 'ok' : 'critico'}>
          {resultado.ok ? 'OK' : 'ERROR'} · HTTP {resultado.status_remoto || 'sin respuesta'}
        </Badge>
      </div>
      {resultado.error && <p className="texto-critico">{resultado.error}</p>}
      {cuenta ? (
        <div className="tabla-scroll">
          <table className="tabla-densa">
            <thead>
              <tr><th>Cuenta</th><th>Titular</th><th>Estado</th><th className="numero">Saldo disponible</th><th>Moneda</th></tr>
            </thead>
            <tbody>
              <tr>
                <td className="mono">{cuenta.id ?? '—'}</td>
                <td>{cuenta.titular ?? '—'}</td>
                <td>{cuenta.estado ?? '—'}</td>
                <td className="numero mono">
                  {cuenta.saldo_disponible == null ? '—' : formatoCLP.format(Number(cuenta.saldo_disponible))}
                </td>
                <td className="mono">{cuenta.moneda}</td>
              </tr>
            </tbody>
          </table>
        </div>
      ) : (
        resultado.data && <pre className="json">{JSON.stringify(resultado.data, null, 2)}</pre>
      )}
    </section>
  )
}
