import { useEffect, useState } from 'react'
import Login from './components/Login.jsx'
import Navbar from './components/Navbar.jsx'
import Productos from './components/Productos.jsx'
import Alerta from './components/Alerta.jsx'
import {
  cerrarSesion,
  EVENTO_SESION_EXPIRADA,
  haySesion,
  MENSAJE_SESION_EXPIRADA,
  obtenerUsuario,
} from './services/api.js'

/**
 * Componente raíz. Decide qué pantalla mostrar:
 *  - Sin sesión: Login.
 *  - Con sesión: Navbar (datos de /auth/me/) + gestión de productos.
 * No se usa un router: basta con el estado "usuario" para cambiar de pantalla.
 */
export default function App() {
  const [usuario, setUsuario] = useState(null)
  const [cargando, setCargando] = useState(haySesion())
  const [avisoLogin, setAvisoLogin] = useState('')
  const [errorGeneral, setErrorGeneral] = useState('')

  // Si ya había un token guardado, se recuperan los datos del usuario al abrir la página
  useEffect(() => {
    if (haySesion()) cargarUsuario()
  }, [])

  // El cliente HTTP dispara este evento cuando no pudo renovar el token
  useEffect(() => {
    function alExpirar() {
      setUsuario(null)
      setAvisoLogin(MENSAJE_SESION_EXPIRADA)
    }
    window.addEventListener(EVENTO_SESION_EXPIRADA, alExpirar)
    return () => window.removeEventListener(EVENTO_SESION_EXPIRADA, alExpirar)
  }, [])

  async function cargarUsuario() {
    setCargando(true)
    setErrorGeneral('')
    try {
      setUsuario(await obtenerUsuario())
    } catch (error) {
      if (error.status !== 401) setErrorGeneral(error.message) // el 401 ya lo maneja el evento
    } finally {
      setCargando(false)
    }
  }

  function alIniciarSesion() {
    setAvisoLogin('')
    cargarUsuario()
  }

  function alCerrarSesion() {
    cerrarSesion()
    setUsuario(null)
    setAvisoLogin('Sesión cerrada correctamente.')
  }

  if (cargando) {
    return <p className="cargando">Cargando…</p>
  }

  if (!usuario) {
    return (
      <>
        {errorGeneral && (
          <div className="contenedor">
            <Alerta tipo="error" mensaje={errorGeneral} />
          </div>
        )}
        <Login aviso={avisoLogin} alIniciarSesion={alIniciarSesion} />
      </>
    )
  }

  return (
    <>
      <Navbar usuario={usuario} alCerrarSesion={alCerrarSesion} />
      <main className="contenedor">
        <Productos usuario={usuario} />
      </main>
    </>
  )
}
