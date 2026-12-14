import { useEffect, useState } from 'react'
import Alerta from '../../components/Alerta.jsx'
import { crearDespacho, obtenerCatalogos } from '../../services/api.js'

const ITEM_VACIO = { sku: '', cantidad: '1' }

/**
 * Modal de creación de una orden: POST /api/v0/despachos/
 * con { numero_guia?, sucursal_destino, items: [{ sku, cantidad }, ...] }.
 * El backend valida los SKU y responde 400 con el error de cada línea.
 */
export default function FormularioDespacho({ alCrear, alCancelar }) {
  const [sucursales, setSucursales] = useState([])
  const [numeroGuia, setNumeroGuia] = useState('')
  const [sucursal, setSucursal] = useState('')
  const [items, setItems] = useState([{ ...ITEM_VACIO }])
  const [errores, setErrores] = useState({})
  const [errorGeneral, setErrorGeneral] = useState('')
  const [guardando, setGuardando] = useState(false)

  // Las sucursales vienen de GET /api/v0/catalogos/
  useEffect(() => {
    obtenerCatalogos()
      .then((catalogos) => setSucursales(catalogos.sucursales || []))
      .catch((error) => {
        if (error.status !== 401) setErrorGeneral(`No se pudieron cargar las sucursales. ${error.message}`)
      })
  }, [])

  function cambiarItem(indice, campo, valor) {
    setItems(items.map((item, i) => (i === indice ? { ...item, [campo]: valor } : item)))
  }

  function quitarItem(indice) {
    setItems(items.filter((_, i) => i !== indice))
  }

  async function enviar(evento) {
    evento.preventDefault()
    setGuardando(true)
    setErrores({})
    setErrorGeneral('')
    try {
      const orden = await crearDespacho({
        numero_guia: numeroGuia.trim(),
        sucursal_destino: sucursal === '' ? null : Number(sucursal),
        items: items.map((item) => ({ sku: item.sku.trim(), cantidad: Number(item.cantidad) })),
      })
      alCrear(orden)
    } catch (error) {
      if (error.status === 400 && error.data) {
        setErrores(error.data)
        setErrorGeneral('El servidor rechazó la orden (HTTP 400). Revisa los campos marcados.')
      } else if (error.status === 409) {
        setErrores({ numero_guia: [error.data?.detail] })
        setErrorGeneral(`${error.message} (HTTP 409)`)
      } else if (error.status !== 401) {
        setErrorGeneral(error.message)
      }
    } finally {
      setGuardando(false)
    }
  }

  const errorDe = (campo) =>
    errores[campo] ? <small className="error-campo">{[].concat(errores[campo]).join(' ')}</small> : null

  return (
    <div className="modal-fondo" role="dialog" aria-modal="true">
      <form className="modal" onSubmit={enviar} noValidate>
        <div className="encabezado-seccion">
          <h2>Nueva orden de despacho</h2>
          <button type="button" className="alerta-cerrar" onClick={alCancelar} aria-label="Cerrar">×</button>
        </div>

        <Alerta tipo="error" mensaje={errorGeneral} />

        <div className="grilla">
          <label>
            N° de guía (opcional)
            <input value={numeroGuia} onChange={(e) => setNumeroGuia(e.target.value)}
                   placeholder="Se genera automáticamente" maxLength={30}
                   className={errores.numero_guia ? 'invalido' : ''} />
            {errorDe('numero_guia')}
          </label>
          <label>
            Sucursal de destino *
            <select value={sucursal} onChange={(e) => setSucursal(e.target.value)}
                    className={errores.sucursal_destino ? 'invalido' : ''}>
              <option value="">— Seleccione —</option>
              {sucursales.map((s) => <option key={s.id} value={s.id}>{s.nombre}</option>)}
            </select>
            {errorDe('sucursal_destino')}
          </label>
        </div>

        <h3 className="subtitulo-seccion">Ítems de la orden</h3>
        <table className="tabla-densa">
          <thead>
            <tr>
              <th>#</th>
              <th>SKU del producto</th>
              <th className="numero">Cantidad</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {items.map((item, indice) => (
              <tr key={indice}>
                <td className="mono">{indice + 1}</td>
                <td>
                  <input className="mono ancho-completo" value={item.sku} placeholder="Ej: GT-001"
                         onChange={(e) => cambiarItem(indice, 'sku', e.target.value)} />
                </td>
                <td className="numero">
                  <input type="number" min="1" className="input-cantidad" value={item.cantidad}
                         onChange={(e) => cambiarItem(indice, 'cantidad', e.target.value)} />
                </td>
                <td>
                  <button type="button" className="boton boton-mini boton-peligro"
                          disabled={items.length === 1} onClick={() => quitarItem(indice)}>
                    Quitar
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {errorDe('items')}

        <div className="botones">
          <button type="button" className="boton" onClick={() => setItems([...items, { ...ITEM_VACIO }])}>
            + Agregar ítem
          </button>
          <span className="espaciador" />
          <button type="button" className="boton boton-claro" onClick={alCancelar}>Cancelar</button>
          <button type="submit" className="boton boton-primario" disabled={guardando}>
            {guardando ? 'Creando…' : 'Crear orden'}
          </button>
        </div>
        <p className="nota">La orden queda PENDIENTE; el stock se descuenta al procesar el despacho.</p>
      </form>
    </div>
  )
}
