import { useState } from 'react'
import Alerta from './Alerta.jsx'
import { login } from '../services/api.js'

/** Pantalla de inicio de sesión: POST /api/v0/auth/login/ */
export default function Login({ aviso, alIniciarSesion }) {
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
      <form className="login-tarjeta" onSubmit={enviar}>
        <h1>MusicPro</h1>
        <p className="subtitulo">Bodega Central · Inicio de sesión</p>

        {/* El aviso de sesión expirada o cerrada solo se muestra si no hay un error nuevo */}
        {!error && <Alerta tipo="advertencia" mensaje={aviso} />}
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
