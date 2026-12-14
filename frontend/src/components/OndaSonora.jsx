/**
 * Onda sonora vectorial (SVG) que se usa como textura de fondo y como indicador de estado.
 *
 * modo:
 *  - "reposo":      armónicos suaves y espaciados (sidebar y barra superior).
 *  - "exito":       onda estable y limpia (confirmaciones).
 *  - "advertencia": más frecuencia, amplitud modulada y algunos picos irregulares.
 *  - "critico":     interferencia entre dos frecuencias altas y picos bruscos.
 *  - "tejido":      varias ondas paralelas que cubren todo el contenedor (sidebar).
 *
 * Cómo funciona:
 *  1. Cada modo es una lista de "capas" (ondas). Cada capa se calcula UNA sola vez al cargar
 *     el módulo y se convierte en el atributo "d" de un <path> SVG.
 *  2. Todas las ondas completan un número ENTERO de ciclos en ANCHO, así la forma se repite
 *     exactamente cada ANCHO unidades.
 *  3. El SVG mide el doble (2 × ANCHO) y el CSS lo desplaza -50% en bucle: como la segunda
 *     mitad es idéntica a la primera, el movimiento de fase no tiene saltos.
 *  4. El color sale de "currentColor" (lo define index.css según tema y modo) y la animación
 *     se desactiva con prefers-reduced-motion.
 */

const ANCHO = 400 // ancho de un periodo completo (unidades del viewBox)
const ALTO = 100
const CENTRO = ALTO / 2
const PASO = 2 // distancia entre puntos del trazo

const DOS_PI = Math.PI * 2

/** Picos irregulares: posición (0..1 dentro del periodo), altura y ancho del pico. */
const PICOS_ADVERTENCIA = [
  { pos: 0.18, alto: 14, ancho: 0.025 },
  { pos: 0.61, alto: -11, ancho: 0.02 },
  { pos: 0.83, alto: 9, ancho: 0.03 },
]
const PICOS_CRITICO = [
  { pos: 0.07, alto: 22, ancho: 0.012 },
  { pos: 0.29, alto: -26, ancho: 0.01 },
  { pos: 0.47, alto: 18, ancho: 0.015 },
  { pos: 0.72, alto: -20, ancho: 0.01 },
  { pos: 0.9, alto: 24, ancho: 0.012 },
]

/** Suma de picos "dentados" (campana × seno rápido). La distancia es periódica para no romper el bucle. */
function picos(t, lista) {
  return lista.reduce((suma, pico) => {
    let distancia = Math.abs(t - pico.pos)
    distancia = Math.min(distancia, 1 - distancia)
    const campana = Math.exp(-((distancia / pico.ancho) ** 2))
    return suma + pico.alto * campana * Math.sin(DOS_PI * 40 * t)
  }, 0)
}

/**
 * Funciones de cada modo. Reciben t (posición normalizada; 1 = un periodo) y devuelven
 * el desplazamiento vertical respecto del centro. Los "ciclos" siempre son enteros.
 */
const CAPAS = {
  reposo: [
    { opacidad: 0.9, f: (t) => 16 * Math.sin(DOS_PI * 2 * t) },
    { opacidad: 0.55, f: (t) => 10 * Math.sin(DOS_PI * 3 * t + 1.2) },
    { opacidad: 0.35, f: (t) => 6 * Math.sin(DOS_PI * 5 * t + 2.4) },
  ],
  exito: [
    { opacidad: 1, f: (t) => 14 * Math.sin(DOS_PI * 2 * t) },
    { opacidad: 0.45, f: (t) => 7 * Math.sin(DOS_PI * 4 * t + 0.8) },
  ],
  advertencia: [
    {
      opacidad: 1,
      // seno de 7 ciclos con amplitud modulada por otro de 1 ciclo + picos irregulares
      f: (t) => 15 * Math.sin(DOS_PI * 7 * t) * (0.55 + 0.45 * Math.sin(DOS_PI * t)) + picos(t, PICOS_ADVERTENCIA),
    },
    { opacidad: 0.45, f: (t) => 8 * Math.sin(DOS_PI * 11 * t + 0.6) },
  ],
  critico: [
    {
      opacidad: 1,
      // interferencia: dos frecuencias cercanas (13 y 17 ciclos) producen batidos + picos bruscos
      f: (t) => 12 * (Math.sin(DOS_PI * 13 * t) + 0.7 * Math.sin(DOS_PI * 17 * t + 0.9)) + picos(t, PICOS_CRITICO),
    },
    { opacidad: 0.4, f: (t) => 10 * Math.sin(DOS_PI * 23 * t + 2.1) * Math.sin(DOS_PI * 3 * t) },
  ],
  // "tejido": 7 ondas paralelas repartidas en todo el ancho (centro de cada una entre 8 y 92).
  // Como tienen 2 o 3 ciclos y fases distintas, se cruzan entre sí formando diagonales.
  tejido: [8, 22, 36, 50, 64, 78, 92].map((centro, i) => ({
    centro,
    opacidad: i % 2 === 0 ? 0.9 : 0.5,
    f: (t) => 9 * Math.sin(DOS_PI * (2 + (i % 2)) * t + i * 0.9),
  })),
}

/**
 * Convierte una función en el atributo "d" de un path, dibujando dos periodos seguidos.
 * vertical = true intercambia los ejes: la onda recorre el alto en vez del ancho.
 */
function trazar(f, centro, vertical) {
  const puntos = []
  for (let x = 0; x <= ANCHO * 2; x += PASO) {
    const y = Math.min(ALTO - 1, Math.max(1, centro - f(x / ANCHO))).toFixed(2)
    puntos.push(vertical ? `${y},${x}` : `${x},${y}`)
  }
  return `M${puntos.join(' L')}`
}

/** Calcula los trazos de todos los modos en una orientación. */
function calcularTrazos(vertical) {
  return Object.fromEntries(
    Object.entries(CAPAS).map(([modo, capas]) => [
      modo,
      capas.map((capa) => ({ opacidad: capa.opacidad, d: trazar(capa.f, capa.centro ?? CENTRO, vertical) })),
    ]),
  )
}

// Los trazos se calculan una sola vez (no en cada render)
const TRAZOS = {
  horizontal: calcularTrazos(false),
  vertical: calcularTrazos(true),
}

/**
 * orientacion: "horizontal" (por defecto) o "vertical" (el sidebar usa el tejido vertical,
 * que se desplaza hacia arriba en vez de hacia la izquierda).
 */
export default function OndaSonora({ modo = 'reposo', orientacion = 'horizontal', className = '' }) {
  const vertical = orientacion === 'vertical'
  const trazos = TRAZOS[vertical ? 'vertical' : 'horizontal'][modo] || TRAZOS.horizontal.reposo
  const viewBox = vertical ? `0 0 ${ALTO} ${ANCHO * 2}` : `0 0 ${ANCHO * 2} ${ALTO}`
  return (
    <div className={`onda onda-${modo} ${vertical ? 'onda-vertical' : ''} ${className}`} aria-hidden="true">
      <svg className="onda-svg" viewBox={viewBox} preserveAspectRatio="none">
        {trazos.map((trazo, i) => (
          <path
            key={i}
            d={trazo.d}
            fill="none"
            stroke="currentColor"
            strokeWidth="1.25"
            strokeOpacity={trazo.opacidad}
            vectorEffect="non-scaling-stroke"
            strokeLinejoin="round"
          />
        ))}
      </svg>
    </div>
  )
}
