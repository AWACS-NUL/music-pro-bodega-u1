import { useEffect, useState } from 'react'
import Alerta from '../components/Alerta.jsx'
import Badge from '../components/Badge.jsx'
import Paginacion from '../components/Paginacion.jsx'
import { NOMBRES_ROL } from '../config/secciones.js'
import { actualizarUsuario, crearUsuario, listarUsuarios } from '../services/api.js'

const NUEVO = { username: '', password: '', confirmacion: '', email: '', first_name: '', last_name: '', rol: 'operador' }
const formatoFecha = new Intl.DateTimeFormat('es-CL', { dateStyle: 'short', timeStyle: 'short' })

/**
 * Gestión de usuarios (solo Administrador): /api/v0/usuarios/
 * Alta con contraseña segura (el backend aplica los validadores de Django y hashea con PBKDF2),
 * cambio de rol y activación/desactivación lógica (is_active), sin borrar cuentas.
 */
export default function Usuarios({ usuario: actual }) {
  const [datos, setDatos] = useState({ count: 0, next: null, previous: null, results: [] })
  const [pagina, setPagina] = useState(1)
  const [busqueda, setBusqueda] = useState('')
  const [cargando, setCargando] = useState(false)
  const [mensaje, setMensaje] = useState({ tipo: '', texto: '' })
  const [nuevo, setNuevo] = useState(NUEVO)
  const [errores, setErrores] = useState({})
  const [mostrarFormulario, setMostrarFormulario] = useState(false)

  useEffect(() => {
    cargar({ busqueda: '' }, 1)
  }, [])

  function mostrar(tipo, texto) {
    setMensaje({ tipo, texto })
  }

  async function cargar(opciones, numeroPagina) {
    setCargando(true)
    try {
      setDatos(await listarUsuarios(opciones))
      setPagina(numeroPagina)
    } catch (error) {
      if (error.status !== 401) mostrar('error', error.message)
    } finally {
      setCargando(false)
    }
  }

  /** Reemplaza una fila sin recargar la página (respuesta del PATCH). */
  function actualizarFila(modificado) {
    setDatos({ ...datos, results: datos.results.map((u) => (u.id === modificado.id ? modificado : u)) })
  }

  async function cambiar(usuario, cambios, descripcion) {
    try {
      const modificado = await actualizarUsuario(usuario.id, cambios)
      actualizarFila(modificado)
      mostrar('exito', `Usuario ${modificado.username}: ${descripcion} (PATCH, HTTP 200).`)
    } catch (error) {
      if (error.status === 400) mostrar('error', error.data?.detail || 'Cambio rechazado (HTTP 400).')
      else if (error.status !== 401) mostrar('error', error.message)
    }
  }

  async function crear(evento) {
    evento.preventDefault()
    // Verificación local de la confirmación; las reglas de seguridad las aplica el backend
    if (nuevo.password !== nuevo.confirmacion) {
      setErrores({ confirmacion: ['Las contraseñas no coinciden.'] })
      return
    }
    setErrores({})
    try {
      const { confirmacion, ...cuerpo } = nuevo
      const creado = await crearUsuario(cuerpo)
      mostrar('exito', `Usuario ${creado.username} creado como ${NOMBRES_ROL[creado.rol]} (HTTP 201).`)
      setNuevo(NUEVO)
      setMostrarFormulario(false)
      cargar({ busqueda }, 1)
    } catch (error) {
      if (error.status === 400 && error.data) {
        setErrores(error.data)
      } else if (error.status === 409) {
        setErrores({ username: [error.data?.detail] })
      } else if (error.status !== 401) {
        mostrar('error', error.message)
      }
    }
  }

  const errorDe = (campo) =>
    errores[campo] ? <small className="error-campo">{[].concat(errores[campo]).join(' ')}</small> : null

  function campo(nombre, etiqueta, tipo = 'text', obligatorio = false) {
    return (
      <label>
        {etiqueta}{obligatorio && ' *'}
        <input type={tipo} value={nuevo[nombre]} className={errores[nombre] ? 'invalido' : ''}
               autoComplete={tipo === 'password' ? 'new-password' : 'off'}
               onChange={(e) => setNuevo({ ...nuevo, [nombre]: e.target.value })} />
        {errorDe(nombre)}
      </label>
    )
  }

  return (
    <>
      <Alerta tipo={mensaje.tipo} mensaje={mensaje.texto} alCerrar={() => mostrar('', '')} />

      {mostrarFormulario && (
        <section className="tarjeta formulario">
          <h2>Alta de usuario</h2>
          <form onSubmit={crear} noValidate>
            <div className="grilla">
              {campo('username', 'Usuario', 'text', true)}
              {campo('email', 'Correo electrónico', 'email')}
              {campo('first_name', 'Nombre')}
              {campo('last_name', 'Apellido')}
              {campo('password', 'Contraseña', 'password', true)}
              {campo('confirmacion', 'Confirmar contraseña', 'password', true)}
              <label>
                Rol *
                <select value={nuevo.rol} onChange={(e) => setNuevo({ ...nuevo, rol: e.target.value })}>
                  {Object.entries(NOMBRES_ROL).map(([valor, texto]) => (
                    <option key={valor} value={valor}>{texto}</option>
                  ))}
                </select>
                {errorDe('rol')}
              </label>
            </div>
            <p className="nota">
              Contraseña segura: mínimo 8 caracteres, no solo números, no común y distinta al usuario.
              Se almacena con hash PBKDF2.
            </p>
            <div className="botones">
              <button type="submit" className="boton boton-primario">Crear usuario</button>
              <button type="button" className="boton boton-claro" onClick={() => setMostrarFormulario(false)}>
                Cancelar
              </button>
            </div>
          </form>
        </section>
      )}

      <section className="tarjeta">
        <div className="encabezado-seccion">
          <h2>Cuentas del sistema</h2>
          <button type="button" className="boton boton-primario" onClick={() => setMostrarFormulario(true)}>
            + Nuevo usuario
          </button>
        </div>

        <form className="buscador" onSubmit={(e) => { e.preventDefault(); cargar({ busqueda }, 1) }}>
          <input placeholder="Buscar por usuario, nombre o correo" value={busqueda}
                 onChange={(e) => setBusqueda(e.target.value)} />
          <button type="submit" className="boton">Buscar</button>
        </form>

        <div className="tabla-scroll">
          <table className="tabla-densa">
            <thead>
              <tr>
                <th>ID</th>
                <th>Usuario</th>
                <th>Nombre</th>
                <th>Correo</th>
                <th>Rol</th>
                <th>Estado</th>
                <th>Último acceso</th>
                <th>Acciones</th>
              </tr>
            </thead>
            <tbody>
              {datos.results.map((u) => {
                const esActual = u.id === actual.id
                return (
                  <tr key={u.id} className={u.is_active ? '' : 'fila-inactiva'}>
                    <td className="mono">{u.id}</td>
                    <td className="mono">{u.username}{esActual && <span className="nota"> (tú)</span>}</td>
                    <td>{[u.first_name, u.last_name].filter(Boolean).join(' ') || '—'}</td>
                    <td>{u.email || '—'}</td>
                    <td>
                      <select value={u.rol} disabled={esActual} className="select-mini"
                              onChange={(e) => cambiar(u, { rol: e.target.value }, `rol cambiado a ${NOMBRES_ROL[e.target.value]}`)}>
                        {Object.entries(NOMBRES_ROL).map(([valor, texto]) => (
                          <option key={valor} value={valor}>{texto}</option>
                        ))}
                      </select>
                    </td>
                    <td><Badge tipo={u.is_active ? 'ok' : 'neutro'}>{u.is_active ? 'Activo' : 'Inactivo'}</Badge></td>
                    <td className="mono">{u.last_login ? formatoFecha.format(new Date(u.last_login)) : 'nunca'}</td>
                    <td>
                      <button
                        type="button"
                        className={`boton boton-mini ${u.is_active ? 'boton-peligro' : ''}`}
                        disabled={esActual}
                        title={esActual ? 'No puedes desactivar tu propia cuenta' : ''}
                        onClick={() => cambiar(u, { is_active: !u.is_active }, u.is_active ? 'desactivado' : 'activado')}
                      >
                        {u.is_active ? 'Desactivar' : 'Activar'}
                      </button>
                    </td>
                  </tr>
                )
              })}
              {!cargando && datos.results.length === 0 && (
                <tr><td colSpan="8" className="vacio">No hay usuarios para mostrar.</td></tr>
              )}
            </tbody>
          </table>
        </div>

        <Paginacion datos={datos} pagina={pagina} cargando={cargando} alCambiar={(url, n) => cargar({ url }, n)} />
      </section>
    </>
  )
}
