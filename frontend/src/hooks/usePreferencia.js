import { useEffect, useState } from 'react'

/**
 * Igual que useState, pero el valor se guarda en localStorage para que
 * sobreviva a recargas de la página (tema, estado del sidebar, header compacto).
 *
 *   const [tema, setTema] = usePreferencia('mp-tema', 'oled-dark', ['oled-dark', 'light'])
 *
 * permitidos: lista opcional de valores válidos; si lo guardado no está en ella
 * (por ejemplo, alguien lo editó a mano) se usa el valor inicial.
 */
export default function usePreferencia(clave, valorInicial, permitidos = null) {
  const [valor, setValor] = useState(() => {
    const guardado = localStorage.getItem(clave)
    if (guardado === null) return valorInicial
    if (permitidos && !permitidos.includes(guardado)) return valorInicial
    return guardado
  })

  useEffect(() => {
    localStorage.setItem(clave, valor)
  }, [clave, valor])

  return [valor, setValor]
}
