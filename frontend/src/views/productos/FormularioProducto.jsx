import { useEffect, useState } from 'react'
import Alerta from '../../components/Alerta.jsx'
import { actualizarProducto, crearProducto, obtenerCatalogos } from '../../services/api.js'

const VACIO = {
  codigo: '',
  nombre: '',
  categoria: '',
  marca: '',
  proveedor_principal: '',
  ubicacion: '',
  precio_unitario: '',
  stock_actual: '0',
  stock_minimo: '3',
}

/** Convierte un producto de la API en los valores (texto) del formulario. */
function aFormulario(producto) {
  if (!producto) return VACIO
  return {
    codigo: producto.codigo,
    nombre: producto.nombre,
    categoria: String(producto.categoria),
    marca: String(producto.marca),
    proveedor_principal: producto.proveedor_principal ? String(producto.proveedor_principal) : '',
    ubicacion: producto.ubicacion ? String(producto.ubicacion) : '',
    precio_unitario: String(producto.precio_unitario),
    stock_actual: String(producto.stock_actual),
    stock_minimo: String(producto.stock_minimo),
  }
}

/** Convierte los valores del formulario en el JSON que espera ProductoAPISerializer. */
function aJson(valores) {
  const numeroONulo = (texto) => (texto === '' ? null : Number(texto))
  return {
    codigo: valores.codigo.trim(),
    nombre: valores.nombre.trim(),
    categoria: numeroONulo(valores.categoria),
    marca: numeroONulo(valores.marca),
    proveedor_principal: numeroONulo(valores.proveedor_principal), // opcional
    ubicacion: numeroONulo(valores.ubicacion), // opcional
    precio_unitario: numeroONulo(valores.precio_unitario),
    stock_actual: numeroONulo(valores.stock_actual),
    stock_minimo: numeroONulo(valores.stock_minimo),
  }
}

/** Formulario de creación (POST) y edición completa (PUT) de un producto. */
export default function FormularioProducto({ producto, alGuardar, alCancelar }) {
  const esNuevo = !producto
  const [valores, setValores] = useState(aFormulario(producto))
  const [catalogos, setCatalogos] = useState({ categorias: [], marcas: [], proveedores: [], ubicaciones: [] })
  const [erroresCampo, setErroresCampo] = useState({})
  const [errorGeneral, setErrorGeneral] = useState('')
  const [guardando, setGuardando] = useState(false)

  // Al cambiar de producto (otro "Editar") se reinicia el formulario
  useEffect(() => {
    setValores(aFormulario(producto))
    setErroresCampo({})
    setErrorGeneral('')
  }, [producto])

  // Los <select> se llenan con GET /api/v0/catalogos/
  useEffect(() => {
    obtenerCatalogos()
      .then(setCatalogos)
      .catch((error) => {
        if (error.status !== 401) setErrorGeneral(`No se pudieron cargar los catálogos. ${error.message}`)
      })
  }, [])

  function cambiar(evento) {
    setValores({ ...valores, [evento.target.name]: evento.target.value })
  }

  async function enviar(evento) {
    evento.preventDefault()
    setGuardando(true)
    setErroresCampo({})
    setErrorGeneral('')
    try {
      const datos = aJson(valores)
      const guardado = esNuevo ? await crearProducto(datos) : await actualizarProducto(producto.id, datos)
      alGuardar(guardado, esNuevo)
    } catch (error) {
      if (error.status === 400 && error.data) {
        // DRF responde { campo: ["mensaje", ...] } -> se muestra bajo cada campo
        setErroresCampo(error.data)
        setErrorGeneral('El servidor rechazó los datos (HTTP 400). Revisa los campos marcados.')
      } else if (error.status === 404) {
        setErrorGeneral('Producto inexistente: fue eliminado mientras lo editabas (HTTP 404).')
      } else if (error.status !== 401) {
        setErrorGeneral(error.message)
      }
    } finally {
      setGuardando(false)
    }
  }

  /** Mensajes de error de un campo (DRF entrega una lista de textos). */
  function errorDe(campo) {
    const mensajes = erroresCampo[campo]
    if (!mensajes) return null
    return <small className="error-campo">{[].concat(mensajes).join(' ')}</small>
  }

  function selector(campo, etiqueta, opciones, obligatorio) {
    return (
      <label>
        {etiqueta}{obligatorio && ' *'}
        <select name={campo} value={valores[campo]} onChange={cambiar} className={erroresCampo[campo] ? 'invalido' : ''}>
          <option value="">{obligatorio ? '— Seleccione —' : '— Sin asignar —'}</option>
          {opciones.map((opcion) => (
            <option key={opcion.id} value={opcion.id}>{opcion.nombre}</option>
          ))}
        </select>
        {errorDe(campo)}
      </label>
    )
  }

  function campoTexto(campo, etiqueta, tipo = 'text') {
    return (
      <label>
        {etiqueta} *
        <input
          name={campo}
          type={tipo}
          value={valores[campo]}
          onChange={cambiar}
          className={erroresCampo[campo] ? 'invalido' : ''}
        />
        {errorDe(campo)}
      </label>
    )
  }

  return (
    <section className="tarjeta formulario">
      <h2>{esNuevo ? 'Nuevo producto (POST)' : `Editar producto #${producto.id} (PUT)`}</h2>
      <Alerta tipo="error" mensaje={errorGeneral} />
      {erroresCampo.non_field_errors && <Alerta tipo="error" mensaje={erroresCampo.non_field_errors.join(' ')} />}

      {/* noValidate: se deja que el backend valide para demostrar los errores 400 */}
      <form onSubmit={enviar} noValidate>
        <div className="grilla">
          {campoTexto('codigo', 'SKU (código)')}
          {campoTexto('nombre', 'Nombre')}
          {selector('categoria', 'Categoría', catalogos.categorias, true)}
          {selector('marca', 'Marca', catalogos.marcas, true)}
          {selector('proveedor_principal', 'Proveedor principal', catalogos.proveedores, false)}
          {selector('ubicacion', 'Ubicación', catalogos.ubicaciones, false)}
          {campoTexto('precio_unitario', 'Precio unitario (CLP)', 'number')}
          {campoTexto('stock_actual', 'Stock actual', 'number')}
          {campoTexto('stock_minimo', 'Stock mínimo', 'number')}
        </div>
        <div className="botones">
          <button type="submit" className="boton boton-primario" disabled={guardando}>
            {guardando ? 'Guardando…' : esNuevo ? 'Crear producto' : 'Guardar cambios'}
          </button>
          <button type="button" className="boton boton-claro" onClick={alCancelar}>Cancelar</button>
        </div>
      </form>
    </section>
  )
}
