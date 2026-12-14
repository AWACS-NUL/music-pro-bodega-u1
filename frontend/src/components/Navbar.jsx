/** Barra superior con los datos de GET /api/v0/auth/me/ y el botón de cerrar sesión. */
export default function Navbar({ usuario, alCerrarSesion }) {
  return (
    <header className="navbar">
      <strong className="marca">MusicPro · Bodega Central</strong>
      <div className="navbar-usuario">
        <span>
          {usuario.username} <span className={`rol rol-${usuario.rol}`}>{usuario.rol}</span>
        </span>
        <button type="button" className="boton boton-claro" onClick={alCerrarSesion}>
          Cerrar sesión
        </button>
      </div>
    </header>
  )
}
