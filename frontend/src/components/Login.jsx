import { useState } from 'react'
import Alerta from './Alerta.jsx'
import OndaSonora from './OndaSonora.jsx'
import SelectorTema from './SelectorTema.jsx'
import { login } from '../services/api.js'

/** Bandas de ondas del fondo: superior, media e inferior (cada una con su propio desfase en index.css). */
const BANDAS_FONDO = [1, 2, 3]

/** Pantalla de inicio de sesión: POST /api/v0/auth/login/ */
export default function Login({ aviso, alIniciarSesion, tema, alCambiarTema }) {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [enviando, setEnviando] = useState(false)

  async function enviar(evento) {
    evento.preventDefault()
    setError('')
    setEnviando(true)
    try {
      await login(username, password)
      alIniciarSesion()
    } catch (err) {
      if (err.status === 401) {
        setError('Credenciales inválidas: el usuario o la contraseña son incorrectos.')
      } else if (err.status === 400) {
        setError('Debes ingresar usuario y contraseña.')
      } else {
        setError(err.message) // sin conexión o error 500
      }
    } finally {
      setEnviando(false)
    }
  }

  return (
    <div className="login-fondo">
      {/* Lienzo de ondas a pantalla completa; se atenúa en el centro, detrás de la tarjeta */}
      <div className="login-ondas" aria-hidden="true">
        {BANDAS_FONDO.map((numero) => (
          <OndaSonora key={numero} modo="tejido" className={`login-banda login-banda-${numero}`} />
        ))}
      </div>

      <SelectorTema tema={tema} alCambiarTema={alCambiarTema} className="login-selector-tema" />

      <form className="login-tarjeta" onSubmit={enviar}>
        <h1>MusicPro</h1>
        <p className="subtitulo">Bodega Central · Inicio de sesión</p>

        {/* El aviso de sesión expirada o cerrada solo se muestra si no hay un error nuevo */}
        {!error && <Alerta tipo={aviso.tipo} mensaje={aviso.texto} />}
        <Alerta tipo="error" mensaje={error} />

        <label>
          Usuario
          <input value={username} onChange={(e) => setUsername(e.target.value)} autoFocus required />
        </label>
        <label>
          Contraseña
          <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required />
        </label>
        <button type="submit" className="boton boton-primario" disabled={enviando}>
          {enviando ? 'Ingresando…' : 'Ingresar'}
        </button>
      </form>
    </div>
  )
}
