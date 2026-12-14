# Bitácora de uso de IA · Evaluación 4

**Asignatura:** Programación Back End (INACAP)
**Proyecto:** MusicPro, Bodega Central (Django + DRF + React)
**Alcance:** API interna `/api/v0/`, API externa bilateral `/api/v1/`, frontend React y documentación.

## 1. Herramientas utilizadas

| Herramienta | Uso |
|-------------|-----|
| Claude (Anthropic), mediante Claude Code en el equipo local | Lectura del código existente, propuesta e implementación de vistas, serializadores, pruebas, frontend React y scripts de documentación |
| Django test runner (`python manage.py test api`) | Validar cada cambio generado: 25 pruebas automatizadas |
| Vite (`npm run build`) | Verificar que el frontend compile sin errores |
| `openpyxl` | Generar los Excel a partir de respuestas reales de la API |
| Consultas `sqlite3` desde Python | Revisar volúmenes reales (1.000.021 productos, 100.010 órdenes) |

La IA se usó como asistente de programación. Todo el código fue leído, probado y ajustado antes
de incorporarlo, y cada decisión se puede explicar sin la herramienta.

## 2. Prompts arquitectónicos aplicados

Resumen de las instrucciones principales entregadas a la IA, en orden.

1. **API interna v0.** "Implementa `/api/v0/` con JWT (login, refresh, me) y CRUD de productos con
   códigos HTTP estrictos (200, 201, 204, 400, 401, 403, 404, 409). La base tiene más de un millón
   de productos: todo listado debe paginar de 25 en 25 y usar `select_related()`."
2. **API externa bilateral v1.** "Publica `/api/v1/` como Proveedor (productos, stock por SKU,
   inventario, solicitudes de productos) protegido con JWT Bearer, y crea un cliente con `requests`
   que consuma la misma API de la bodega aliada. Cada intercambio debe quedar en una bitácora
   persistente."
3. **Frontend React.** "Crea una app React con Vite en `frontend/` con un cliente HTTP centralizado
   que guarde los tokens, agregue el Bearer, renueve una vez ante un 401 y, si falla, vuelva al
   Login con el mensaje 'Sesión expirada'. Implementa Login, barra de usuario y CRUD completo de
   productos con manejo visible de 400, 403, 404 y errores de red o 500."
4. **Catálogos.** "Revisa qué FK exige `ProductoAPISerializer` y agrega `GET /api/v0/catalogos/`
   (máximo 100 por entidad) para llenar los `<select>` del formulario sin errores 400."
5. **Documentación.** "Genera los Excel con `openpyxl` usando respuestas reales del proyecto, no
   inventadas, y documenta en esta bitácora las validaciones realizadas."

6. **SPA unificada.** "Unifica toda la operación (Dashboard, Inventario, Despachos, Integración
   B2B y Usuarios) en la app React con navegación y permisos según el rol (Operador, Supervisor,
   Administrador). Amplía `/api/v0/` con dashboard, despachos (crear y despachar descontando stock
   en `transaction.atomic()`), puente de integración hacia `ClienteBodegaAliada` y gestión de
   usuarios solo para administradores, sin romper `/api/v0/`, `/api/v1/` ni `/bodega/`."

Restricción transversal en todos los prompts: código claro, explícito y defendible oralmente,
sin romper las rutas web de la Evaluación 3.

## 3. Validaciones y correcciones críticas sobre el código generado

### 3.1 Modelo de datos y contrato

| Situación detectada | Decisión tomada |
|---------------------|-----------------|
| El enunciado pedía un campo `rol`, pero el `User` de Django no lo tiene | No se modificó el modelo de usuario. El rol se deriva en `obtener_rol()`: superusuario → `administrador`, staff → `supervisor`, resto → `operador` |
| El contrato hablaba de `ubicacion`, pero el modelo real es `UbicacionFisica` | Se mantuvo el nombre real del modelo; la FK de `Producto` se sigue llamando `ubicacion` |
| El frontend y la bodega aliada esperan `sku`, `precio` y `stock`, pero el modelo usa `codigo`, `precio_unitario` y `stock_actual` | Se agregaron alias de solo lectura en el serializador. Se escribe siempre con los nombres reales para no tener dos fuentes de verdad |
| `OrdenDespacho` no tiene un campo para la referencia del sistema externo | La referencia se guarda en `numero_guia` como `EXT-<referencia>`. Como `numero_guia` es único, repetir la referencia responde 409 |
| La bodega aliada puede enviar un `sucursal_codigo` que no existe en nuestra base | Se crea automáticamente como `SucursalDestino` con `get_or_create`, dentro de la misma transacción |
| ¿El POST de solicitudes debe descontar stock? | Se valida que haya stock suficiente (si no, 400 y no se crea nada), pero no se descuenta: la orden queda `PENDIENTE`, igual que las órdenes creadas desde la web |

### 3.2 Rendimiento con más de un millón de productos

- Se revisó que ningún listado cargue la tabla completa: `/api/v0/products/` pagina de 25 y
  `/api/v1/` corta en SQL con `[:100]` (se traduce a `LIMIT`).
- Se agregó `select_related()` en todas las consultas que muestran categoría, marca, proveedor o
  ubicación, para evitar el problema N+1.
- El buscador `?search=` usa coincidencia exacta para el SKU (aprovecha el índice único de
  `codigo`) y `icontains` solo para el nombre.
- `/api/v0/catalogos/` limita cada lista a 100 registros.

### 3.3 Seguridad y manejo de errores

- `DELETE` se restringió a usuarios `is_staff` (403 para `demo_operador`), y un producto con
  despachos asociados responde 409 en vez de un error 500 (`ProtectedError` de `on_delete=PROTECT`).
- El cliente `ClienteBodegaAliada` nunca lanza excepciones hacia la vista: timeouts y errores de
  conexión se devuelven como mensaje y quedan en la bitácora con código 0.
- Se verificó que la contraseña del usuario técnico **no** quede guardada en la bitácora (se
  reemplaza por `********`); hay una prueba automatizada para esto.
- En el frontend, los errores 500 y de red muestran un mensaje amigable; el cuerpo de la
  respuesta nunca se muestra, porque en modo DEBUG Django puede devolver trazas.

### 3.4 Frontend React

- **Renovación de token:** se revisó que el reintento ocurra una sola vez (parámetro
  `reintentar: false` en la segunda llamada) para evitar ciclos infinitos si el refresh también
  vence.
- **Login con 401:** la petición de login se marca como no autenticada para que un 401 por
  contraseña incorrecta no se confunda con un token vencido ni dispare el refresh.
- **Paginación:** se usan directamente las URL `next` y `previous` que entrega DRF, que ya incluyen
  `?page=` y `?search=`.
- **Errores 400:** el formulario se envía con `noValidate` para que sea el backend quien valide, y
  cada mensaje de DRF (`{campo: [mensajes]}`) se muestra bajo su campo.
- **403 visible:** el botón Eliminar se muestra a todos los roles a propósito, para que el permiso
  lo decida el servidor y la alerta de acceso denegado pueda demostrarse con `demo_operador`.
- **Corrección aplicada:** una primera versión de la edición rápida de stock modificaba
  directamente el objeto `producto` recibido por props. Se reemplazó por un estado local
  (`stockConfirmado`), que es la forma correcta en React.

### 3.5 Documentación

- Los Excel se generan con `docs/generar_documentacion.py`, que ejecuta los endpoints reales sobre
  la base real dentro de una transacción con `set_rollback(True)`. Se comprobó, contando filas antes
  y después, que no quedan productos, órdenes ni registros de bitácora nuevos.
- Para la hoja "Servicios Cliente (Consumidos)" se ejecutó el código real de `ClienteBodegaAliada`
  contra nuestra propia `/api/v1/` (prueba loopback), porque ambas bodegas implementan el mismo
  contrato y el servidor de la aliada no estaba disponible al documentar. Esto se indica en la hoja.
- **Corrección aplicada:** Excel no admite nombres de hoja de más de 31 caracteres, y
  "Servicios Proveedor (Publicados)" tiene 32. La hoja se llama "Serv. Proveedor (Publicados)".
- Se reemplazó el host interno `testserver` del cliente de pruebas por `http://127.0.0.1:8000` en
  las URL `next` documentadas.

### 3.6 SPA unificada y endpoints de operación

- **Estado real del modelo:** el requerimiento hablaba de `DESPACHADA`, pero `OrdenDespacho.ESTADOS`
  define `DESPACHADO`. Se usó el valor del modelo para no crear un estado que las vistas web y
  `/api/v1/` no reconocen.
- **Despacho todo o nada:** primero se valida el stock de **todas** las líneas y recién después se
  descuenta con `F('stock_actual') - cantidad`, dentro de `transaction.atomic()`. Si un SKU
  aparece dos veces en la orden se suman sus cantidades antes de validar. Despachar una orden que
  ya no está `PENDIENTE` devuelve 409 para impedir descontar el stock dos veces.
- **Rendimiento:** se midieron las consultas del dashboard sobre la base real (1.000.022 productos):
  `COUNT(*)` ≈ 13 ms, stock crítico con `F('stock_minimo')` ≈ 65 ms, top 8 críticos ≈ 67 ms.
  El listado de despachos (≈100.000 órdenes) se ordena por `-id` (clave primaria) y pagina de 25.
- **Errores de la aliada:** `POST /integracion/ejecutar/` devuelve **502 Bad Gateway** cuando la
  bodega aliada falla o está caída: nuestra API funcionó, el fallo es del sistema remoto. El
  cliente React muestra el mensaje controlado de `error`, nunca un 500.
- **Usuarios:** la contraseña pasa por `validate_password` (validadores de `settings.py`, mensajes
  en español) y se crea con `create_user`, que guarda el hash PBKDF2. Se verificó en las pruebas
  que el campo `password` empieza con `pbkdf2_sha256$`. Un administrador no puede desactivarse ni
  quitarse el rol a sí mismo (400).
- **Permisos en dos capas:** el frontend oculta las secciones según el rol y muestra "Nivel de
  acceso insuficiente" si se escribe la URL a mano; el backend vuelve a validar con las clases
  `EsSupervisor` y `EsAdministrador` (403). Se comprobó en el navegador con `demo_operador`
  entrando a `#/usuarios`.

## 4. Verificación final

| Verificación | Resultado |
|--------------|-----------|
| `python manage.py test api` | 38 pruebas, todas OK (25 originales + 13 de los endpoints de operación) |
| `npm run build` (en `frontend/`) | Compila sin errores |
| `python docs/generar_documentacion.py` | 14 de 14 casos aprobados (P01 a P11 más 3 extra) |
| Rutas web de la Evaluación 3 (`/bodega/...`) | Sin cambios; cubiertas por pruebas de redirección a login |
