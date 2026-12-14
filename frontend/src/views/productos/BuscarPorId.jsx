import { useState } from 'react'
import Alerta from '../../components/Alerta.jsx'
import { obtenerProducto } from '../../services/api.js'

/** Consulta puntual GET /api/v0/products/<id>/ (demuestra el manejo del 404). */
export default function BuscarPorId() {
  const [id, setId] = useState('')
  const [producto, setProducto] = useState(null)
  const [error, setError] = useState('')

  async function consultar(evento) {
    evento.preventDefault()
    setProducto(null)
    setError('')
    try {
      setProducto(await obtenerProducto(id))
    } catch (err) {
      if (err.status === 404) setError(`Producto inexistente: no hay un producto con ID ${id} (HTTP 404).`)
      else if (err.status !== 401) setError(err.message)
    }
  }

  return (
    <section className="tarjeta">
      <h2>Consulta por ID</h2>
      <form className="buscador" onSubmit={consultar}>
        <input
          type="number"
          min="1"
          placeholder="ID del producto"
          value={id}
          onChange={(e) => setId(e.target.value)}
          required
        />
        <button type="submit" className="boton">Consultar</button>
      </form>

      <Alerta tipo="error" mensaje={error} />

      {producto && (
        <dl className="detalle">
          <dt>ID</dt><dd>{producto.id}</dd>
          <dt>SKU</dt><dd className="mono">{producto.sku}</dd>
          <dt>Nombre</dt><dd>{producto.nombre}</dd>
          <dt>Categoría</dt><dd>{producto.categoria_nombre}</dd>
          <dt>Marca</dt><dd>{producto.marca_nombre}</dd>
          <dt>Precio</dt><dd>${producto.precio.toLocaleString('es-CL')}</dd>
          <dt>Stock</dt><dd>{producto.stock} (mínimo {producto.stock_minimo})</dd>
        </dl>
      )}
    </section>
  )
}
