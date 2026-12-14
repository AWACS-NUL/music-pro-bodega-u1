/**
 * Etiqueta compacta de estado o rol. El texto siempre acompaña al color
 * (nunca se comunica un estado solo con color).
 * tipo: "ok" | "alerta" | "critico" | "neutro" | "info" | "rol-operador" | ...
 */
export default function Badge({ tipo = 'neutro', children }) {
  return <span className={`badge badge-${tipo}`}>{children}</span>
}

/** Badge de una orden de despacho según su estado del modelo OrdenDespacho. */
const TIPO_ESTADO = {
  PENDIENTE: 'alerta',
  DESPACHADO: 'info',
  ENTREGADO: 'ok',
  CANCELADO: 'neutro',
}

export function BadgeEstado({ estado, nombre }) {
  return <Badge tipo={TIPO_ESTADO[estado] || 'neutro'}>{nombre || estado}</Badge>
}
