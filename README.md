# MusicPro — Bodega Central (INACAP · Programación Back End)

Sistema de bodega construido con Django 6, SQLite3 y Django REST Framework.

- **Evaluación 3:** vistas web de la app `bodega` (login, CRUD de productos y despachos, gestión de usuarios).
- **Evaluación 4:** API interna `/api/v0/` con autenticación JWT (app `api`), API externa bilateral
  `/api/v1/`, frontend React (carpeta `frontend/`) y documentación en `docs/`.

## Requisitos

- Python 3.12
- pip
- Node.js 20 o superior (incluye npm), solo para el frontend React

## Instalación

```powershell
# 1. Crear y activar el entorno virtual
python -m venv venv
.\venv\Scripts\Activate.ps1

# 2. Instalar dependencias
pip install -r requirements.txt

# 3. Aplicar migraciones
python manage.py migrate

# 4. (Opcional) Poblar la base con datos de prueba (Faker)
python manage.py poblar_datos

# 5. Crear los usuarios de prueba
python manage.py crear_usuarios_demo

# 6. Levantar el servidor
python manage.py runserver
```

Abrir <http://127.0.0.1:8000/>: la raíz redirige automáticamente al login de la bodega.

## Credenciales de prueba

Las crea el comando `python manage.py crear_usuarios_demo` (si ya existen, restablece su contraseña).

| Usuario         | Contraseña      | Rol           | Permisos                                                  |
|-----------------|-----------------|---------------|-----------------------------------------------------------|
| `demo_admin`    | `MusicPro2026!` | administrador | Todo: gestión de usuarios, Django Admin, DELETE en la API |
| `demo_operador` | `MusicPro2026!` | operador      | CRUD web de productos/despachos; en la API no puede DELETE |
| `partner_bodega`| `MusicPro2026!` | operador      | Usuario técnico con el que la bodega aliada consume nuestra `/api/v1/` |

> Son credenciales solo para desarrollo y evaluación. No usarlas en producción.

## Rutas web (Evaluación 3)

| Ruta                     | Descripción                          |
|--------------------------|--------------------------------------|
| `/`                      | Redirige a `/bodega/login/`          |
| `/bodega/login/`         | Inicio de sesión                     |
| `/bodega/`               | Panel de inventario (requiere login) |
| `/bodega/movimiento/`    | Movimiento de mercadería (requiere login) |
| `/bodega/productos/`     | CRUD de productos (paginado, 25)     |
| `/bodega/despachos/`     | CRUD de órdenes de despacho          |
| `/bodega/usuarios/`      | Gestión de usuarios (solo staff)     |
| `/bodega/integracion/`   | Panel de integración con la bodega aliada (requiere login) |
| `/admin/`                | Django Admin                         |

## API interna `/api/v0/` (Evaluación 4)

Todas las rutas, salvo login y refresh, exigen el encabezado `Authorization: Bearer <access>`.

| Método | Ruta                          | Respuestas            |
|--------|-------------------------------|-----------------------|
| POST   | `/api/v0/auth/login/`         | 200, 400, 401         |
| POST   | `/api/v0/auth/refresh/`       | 200, 400, 401         |
| GET    | `/api/v0/auth/me/`            | 200, 401              |
| GET    | `/api/v0/catalogos/`          | 200, 401 (categorías, marcas, proveedores y ubicaciones, máx. 100 c/u) |
| GET    | `/api/v0/products/`           | 200, 401 (paginado de 25, `?page=N`, buscador `?search=<sku o nombre>`) |
| POST   | `/api/v0/products/`           | 201, 400, 401         |
| GET    | `/api/v0/products/<id>/`      | 200, 401, 404         |
| PUT    | `/api/v0/products/<id>/`      | 200, 400, 401, 404    |
| PATCH  | `/api/v0/products/<id>/`      | 200, 400, 401, 404    |
| DELETE | `/api/v0/products/<id>/`      | 204, 401, 403 (no staff), 404, 409 (tiene despachos) |

Duración de tokens: access 60 minutos, refresh 1 día.

### Ejemplo rápido (PowerShell)

```powershell
$login = Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/v0/auth/login/ `
  -ContentType 'application/json' -Body '{"username":"demo_admin","password":"MusicPro2026!"}'
$headers = @{ Authorization = "Bearer $($login.access)" }
Invoke-RestMethod -Uri http://127.0.0.1:8000/api/v0/auth/me/ -Headers $headers
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v0/products/?page=1" -Headers $headers
```

### Campos de producto

`id`, `codigo` (alias `sku`), `nombre`, `categoria`, `categoria_nombre`, `marca`, `marca_nombre`,
`proveedor_principal`, `ubicacion`, `precio_unitario` (alias `precio`), `stock_actual` (alias `stock`), `stock_minimo`.

Los alias y los `*_nombre` son de solo lectura. Validaciones: precio mayor a 0 y stock mayor o igual a 0.

## API Externa Bilateral `/api/v1/` (Evaluación 4)

La integración con la bodega aliada funciona en los dos sentidos y cada intercambio queda en la
tabla `BitacoraIntegracion` (visible en `/bodega/integracion/` y en el Django Admin).

### Rol Proveedor: lo que publicamos

Todas las rutas, salvo login y refresh, exigen `Authorization: Bearer <access>`.

| Método | Ruta                                        | Respuestas | Descripción |
|--------|---------------------------------------------|------------|-------------|
| POST   | `/api/v1/auth/login/`                       | 200, 401   | Obtiene `access` y `refresh` |
| POST   | `/api/v1/auth/refresh/`                     | 200, 401   | Renueva el `access` |
| GET    | `/api/v1/productos/`                        | 200, 401   | Filtros `?sku=`, `?nombre=`, `?categoria=`, `?limit=` (máximo 100) |
| GET    | `/api/v1/productos/stock/?sku=<SKU>`        | 200, 400, 401, 404 | Stock de un producto |
| GET    | `/api/v1/inventario/`                       | 200, 401   | Primeros 100 productos con stock mayor a 0 |
| GET    | `/api/v1/solicitudes-productos/`            | 200, 401   | Últimas 50 órdenes de despacho |
| POST   | `/api/v1/solicitudes-productos/`            | 201, 400, 401, 409 | Crea una orden de despacho con sus detalles |
| GET    | `/api/v1/solicitudes-productos/<id>/`       | 200, 401, 404 | Estado y detalle de una orden |

Formato de producto: `id`, `sku`, `codigo`, `nombre`, `categoria`, `precio`, `precio_unitario`,
`stock_actual`, `stock_minimo`, `disponible`, `activo`.

Cuerpo del POST de solicitudes:

```json
{
  "sistema_origen": "BodegaAliada",
  "referencia_externa": "REF-001",
  "sucursal_codigo": "SUC-01",
  "observaciones": "Reposición urgente",
  "items": [{"sku": "SKU-GTR-001", "cantidad": 2}]
}
```

Reglas: todos los SKU deben existir y tener stock suficiente (si no, 400 y no se crea nada).
La orden y sus detalles se crean dentro de `transaction.atomic()`. La referencia externa se guarda
en el número de guía como `EXT-<referencia>`; repetirla devuelve 409. Si el código de sucursal no
existe, se registra como nueva `SucursalDestino`. La orden queda en estado `PENDIENTE` y el stock
no se descuenta al crearla (igual que las órdenes creadas desde la web).

### Rol Cliente: lo que consumimos

`api/cliente_v1.py` contiene la clase `ClienteBodegaAliada`, que usa `requests` con `timeout=10`,
se autentica en `{PARTNER_API_URL}/api/v1/auth/login/` y llama con el token Bearer a
`listar_productos()`, `consultar_stock(sku)`, `crear_solicitud(payload)` y `consultar_solicitud(id)`.
Los errores de red (conexión, timeout) y los HTTP 400/401/403/404 se devuelven como mensaje,
nunca como error 500, y quedan registrados en la bitácora. La contraseña no se guarda en la bitácora.

El panel `/bodega/integracion/` permite usar estas cuatro operaciones en vivo y muestra los
últimos 20 registros de la bitácora (entrantes y salientes).

### Variables de entorno

| Variable               | Valor por defecto        | Uso |
|------------------------|--------------------------|-----|
| `PARTNER_API_URL`      | `http://127.0.0.1:8001`  | URL base de la bodega aliada |
| `PARTNER_API_USER`     | `partner_bodega`         | Usuario con el que nos autenticamos en la bodega aliada |
| `PARTNER_API_PASSWORD` | `MusicPro2026!`          | Contraseña de ese usuario |

Ejemplo en PowerShell (antes de `runserver`):

```powershell
$env:PARTNER_API_URL = "http://192.168.1.50:8000"
$env:PARTNER_API_USER = "usuario_que_nos_dio_la_aliada"
$env:PARTNER_API_PASSWORD = "clave_que_nos_dio_la_aliada"
python manage.py runserver
```

Prueba local sin compañero: levantar una segunda instancia con `python manage.py runserver 8001`
y el panel consumirá nuestra propia API como si fuera la bodega aliada.

## Frontend React (Evaluación 4)

Aplicación React + Vite en la carpeta `frontend/` que consume la API interna `/api/v0/`.

```powershell
# Terminal 1: backend
python manage.py runserver

# Terminal 2: frontend
cd frontend
npm install
npm run dev
```

Abrir <http://localhost:5173/> e ingresar con `demo_admin` o `demo_operador` (clave `MusicPro2026!`).
Para generar la versión de producción: `npm run build` (queda en `frontend/dist/`).

La URL de la API se configura en `frontend/.env`:

```
VITE_API_URL=http://127.0.0.1:8000/api/v0
```

| Archivo | Responsabilidad |
|---------|-----------------|
| `src/services/api.js` | Cliente HTTP centralizado: guarda `access`/`refresh` en localStorage, agrega `Authorization: Bearer`, renueva el token una vez ante un 401 y, si falla, cierra la sesión con el mensaje "Sesión expirada, vuelve a iniciar sesión" |
| `src/App.jsx` | Muestra Login o la aplicación según haya sesión |
| `src/components/Login.jsx` | `POST /auth/login/`, alerta de credenciales inválidas (401) |
| `src/components/Navbar.jsx` | Usuario y rol desde `GET /auth/me/`, botón Cerrar sesión |
| `src/components/Productos.jsx` | Listado paginado (total, página, Anterior/Siguiente con `next`/`previous`), buscador por SKU o nombre y DELETE con alerta de acceso denegado (403) |
| `src/components/FilaProducto.jsx` | Edición rápida de stock con `PATCH` |
| `src/components/BuscarPorId.jsx` | `GET /products/<id>/` con mensaje "Producto inexistente" (404) |
| `src/components/FormularioProducto.jsx` | Crear (`POST`) y editar (`PUT`) con `<select>` de `/catalogos/` y errores por campo (400) |

Los errores de red y HTTP 500 se muestran con un mensaje amigable, sin trazas técnicas.

## Documentación (`docs/`)

| Archivo | Contenido |
|---------|-----------|
| `E4_Documentacion_CRUD_Products_API_v0.xlsx` | Hojas `API v0 - CRUD` (endpoints con JSON reales) y `Pruebas v0` (P01 a P11 y casos extra) |
| `E4_Documentacion_Integracion_API_v1.xlsx` | Hojas `Serv. Proveedor (Publicados)` y `Servicios Cliente (Consumidos)` |
| `Bitacora_Uso_IA_EV4.md` | Herramientas de IA, prompts y validaciones realizadas |
| `generar_documentacion.py` | Script que regenera los dos Excel |

Los Excel se regeneran con `python docs/generar_documentacion.py`. El script ejecuta cada endpoint
sobre la base real con los usuarios demo, dentro de una transacción que se revierte al final,
así que no deja productos, órdenes ni registros de bitácora nuevos.

## Pruebas

```powershell
python manage.py test api
```
