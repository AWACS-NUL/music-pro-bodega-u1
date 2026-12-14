import { useEffect, useState } from 'react'
import AccesoDenegado from './components/AccesoDenegado.jsx'
import Alerta from './components/Alerta.jsx'
import Login from './components/Login.jsx'
import { buscarSeccion, tieneAcceso } from './config/secciones.js'
import usePreferencia from './hooks/usePreferencia.js'
import useRutaHash from './hooks/useRutaHash.js'
import Header from './layout/Header.jsx'
import Sidebar, { ESTADOS_SIDEBAR, siguienteEstadoSidebar } from './layout/Sidebar.jsx'
import {
  cerrarSesion,
  EVENTO_SESION_EXPIRADA,
  haySesion,
  MENSAJE_SESION_EXPIRADA,
  obtenerUsuario,
} from './services/api.js'
import Dashboard from './views/Dashboard.jsx'
import Despachos from './views/despachos/Despachos.jsx'
import IntegracionB2B from './views/IntegracionB2B.jsx'
import Productos from './views/productos/Productos.jsx'
import Usuarios from './views/Usuarios.jsx'

/** Componente de cada sección (la clave coincide con el id de config/secciones.js). */
const VISTAS = {
  dashboard: Dashboard,
  productos: Productos,
  despachos: Despachos,
  integracion: IntegracionB2B,
  usuarios: Usuarios,
}

/**
 * Componente raíz de la SPA unificada.
 *  - Sin sesión: Login.
 *  - Con sesión: Sidebar (según rol) + Header de telemetría + la vista indicada en el hash de la URL.
 *  - Si la sección exige un rol mayor al del usuario se muestra "nivel de acceso insuficiente".
 *
 * Preferencias visuales (guardadas en localStorage, no afectan la lógica de negocio):
 *  - tema: "oled-dark" (por defecto) o "light"; se aplica como atributo data-tema en <html>.
 *  - estado del sidebar: expandido / compacto / oculto (botón o atajo Ctrl + B).
 *  - barra superior compacta: oculta la fila de telemetría.
 */
export default function App() {
  const [usuario, setUsuario] = useState(null)
  const [inicioSesion, setInicioSesion] = useState(new Date())
  const [cargando, setCargando] = useState(haySesion())
  // Aviso que se muestra en el Login: tipo "advertencia" (sesión expirada) o "exito" (cierre de sesión)
  const [avisoLogin, setAvisoLogin] = useState({ tipo: '', texto: '' })
  const [errorGeneral, setErrorGeneral] = useState('')
  const ruta = useRutaHash()

  const [tema, setTema] = usePreferencia('mp-tema', 'oled-dark', ['oled-dark', 'light'])
  const [estadoSidebar, setEstadoSidebar] = usePreferencia('mp-sidebar', 'expandido', ESTADOS_SIDEBAR)
  const [headerCompacto, setHeaderCompacto] = usePreferencia('mp-header', 'completo', ['completo', 'compacto'])

  // index.css define los colores de cada tema bajo [data-tema="..."]
  useEffect(() => {
    document.documentElement.dataset.tema = tema
  }, [tema])

  // Atajo de teclado Ctrl + B (Cmd + B en Mac): recorre expandido -> compacto -> oculto
  useEffect(() => {
    function alPresionarTecla(evento) {
      if ((evento.ctrlKey || evento.metaKey) && evento.key.toLowerCase() === 'b') {
        evento.preventDefault()
        setEstadoSidebar((actual) => siguienteEstadoSidebar(actual))
      }
    }
    window.addEventListener('keydown', alPresionarTecla)
    return () => window.removeEventListener('keydown', alPresionarTecla)
  }, [])

  // Si ya había un token guardado, se recuperan los datos del usuario al abrir la página
  useEffect(() => {
    if (haySesion()) cargarUsuario()
  }, [])

  // El cliente HTTP dispara este evento cuando no pudo renovar el token
  useEffect(() => {
    function alExpirar() {
      setUsuario(null)
      setAvisoLogin({ tipo: 'advertencia', texto: MENSAJE_SESION_EXPIRADA })
    }
    window.addEventListener(EVENTO_SESION_EXPIRADA, alExpirar)
    return () => window.removeEventListener(EVENTO_SESION_EXPIRADA, alExpirar)
  }, [])

  async function cargarUsuario() {
    setCargando(true)
    setErrorGeneral('')
    try {
      setUsuario(await obtenerUsuario())
      setInicioSesion(new Date())
    } catch (error) {
      if (error.status !== 401) setErrorGeneral(error.message) // el 401 ya lo maneja el evento
    } finally {
      setCargando(false)
    }
  }

  function alIniciarSesion() {
    setAvisoLogin({ tipo: '', texto: '' })
    cargarUsuario()
  }

  function alCerrarSesion() {
    cerrarSesion()
    setUsuario(null)
    setAvisoLogin({ tipo: 'exito', texto: 'Sesión cerrada correctamente.' })
    window.location.hash = ''
  }

  if (cargando) {
    return <p className="cargando">Cargando sesión…</p>
  }

  if (!usuario) {
    return (
      <>
        {errorGeneral && (
          <div className="contenedor-error">
            <Alerta tipo="error" mensaje={errorGeneral} />
          </div>
        )}
        <Login aviso={avisoLogin} alIniciarSesion={alIniciarSesion} tema={tema} alCambiarTema={setTema} />
      </>
    )
  }

  const seccion = buscarSeccion(ruta.seccion) || buscarSeccion('dashboard')
  const Vista = VISTAS[seccion.id]

  return (
    <div className={`layout layout-sidebar-${estadoSidebar}`}>
      <Sidebar
        usuario={usuario}
        seccionActual={seccion.id}
        estado={estadoSidebar}
        alCambiarEstado={setEstadoSidebar}
      />
      <div className="layout-principal">
        <Header
          usuario={usuario}
          tituloSeccion={seccion.titulo}
          inicioSesion={inicioSesion}
          alCerrarSesion={alCerrarSesion}
          tema={tema}
          alCambiarTema={setTema}
          compacto={headerCompacto === 'compacto'}
          alCambiarCompacto={(compacto) => setHeaderCompacto(compacto ? 'compacto' : 'completo')}
        />
        <main className="contenido">
          {tieneAcceso(usuario, seccion) ? (
            // key: al cambiar de sección o de parámetros la vista se monta desde cero
            <Vista key={`${seccion.id}-${JSON.stringify(ruta.parametros)}`} usuario={usuario} parametros={ruta.parametros} />
          ) : (
            <AccesoDenegado usuario={usuario} seccion={seccion} />
          )}
        </main>
      </div>
    </div>
  )
}
