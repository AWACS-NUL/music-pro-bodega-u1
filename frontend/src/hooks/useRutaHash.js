import { useEffect, useState } from 'react'
import { SECCION_INICIAL } from '../config/secciones.js'

/**
 * Navegación mínima basada en el "hash" de la URL, sin instalar un router:
 *
 *   #/productos?buscar=GT-001   ->  { seccion: 'productos', parametros: { buscar: 'GT-001' } }
 *
 * Como la sección está en la URL, el usuario puede escribirla a mano o recargar la página;
 * por eso App.jsx valida el nivel de acceso antes de mostrar cada vista.
 */
function leerHash() {
  const texto = window.location.hash.replace(/^#\/?/, '')
  const [ruta, query = ''] = texto.split('?')
  return {
    seccion: ruta || SECCION_INICIAL,
    parametros: Object.fromEntries(new URLSearchParams(query)),
  }
}

export function navegar(seccion, parametros = {}) {
  const query = new URLSearchParams(parametros).toString()
  window.location.hash = `/${seccion}${query ? `?${query}` : ''}`
}

export default function useRutaHash() {
  const [ruta, setRuta] = useState(leerHash)

  useEffect(() => {
    const alCambiar = () => setRuta(leerHash())
    window.addEventListener('hashchange', alCambiar)
    return () => window.removeEventListener('hashchange', alCambiar)
  }, [])

  return ruta
}
