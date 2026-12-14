import { useState } from 'react'
import { actualizarStock } from '../../services/api.js'

const formatoCLP = new Intl.NumberFormat('es-CL', { style: 'currency', currency: 'CLP' })

/** Una fila de la tabla, con edición rápida de stock mediante PATCH. */
export default function FilaProducto({ producto, alEditar, alEliminar, alMensaje }) {
  const [stockConfirmado, setStockConfirmado] = useState(producto.stock) // último valor del servidor
  const [stock, setStock] = useState(String(producto.stock)) // valor que se está escribiendo
  const [guardando, setGuardando] = useState(false)

  const cambio = stock !== String(stockConfirmado)

  async function guardarStock() {
    setGuardando(true)
    try {
      const actualizado = await actualizarStock(producto.id, Number(stock))
      setStockConfirmado(actualizado.stock)
      setStock(String(actualizado.stock))
      alMensaje('exito', `Stock de ${producto.sku} actualizado a ${actualizado.stock} (PATCH, HTTP 200).`)
    } catch (error) {
      if (error.status === 400 && error.data?.stock_actual) {
        alMensaje('error', `Stock inválido: ${error.data.stock_actual.join(' ')}`)
      } else if (error.status !== 401) {
        alMensaje('error', error.message)
      }
    } finally {
      setGuardando(false)
    }
  }

  return (
    <tr>
      <td>{producto.id}</td>
      <td className="mono">{producto.sku}</td>
      <td>{producto.nombre}</td>
      <td>{producto.categoria_nombre}</td>
      <td>{producto.marca_nombre}</td>
      <td className="numero">{formatoCLP.format(producto.precio)}</td>
      <td>
        <div className="stock-rapido">
          <input
            type="number"
            min="0"
            value={stock}
            onChange={(e) => setStock(e.target.value)}
            className={stockConfirmado <= producto.stock_minimo ? 'stock-bajo' : ''}
          />
          <button
            type="button"
            className="boton boton-mini"
            disabled={!cambio || stock === '' || guardando}
            onClick={guardarStock}
            title="Guardar stock (PATCH)"
          >
            {guardando ? '…' : '✓'}
          </button>
        </div>
      </td>
      <td className="acciones">
        <button type="button" className="boton boton-mini" onClick={alEditar}>Editar</button>
        <button type="button" className="boton boton-mini boton-peligro" onClick={alEliminar}>Eliminar</button>
      </td>
    </tr>
  )
}
