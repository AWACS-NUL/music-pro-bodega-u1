# MusicPro — Bodega Central (INACAP · Programación Back End)

Sistema de bodega construido con Django 6, SQLite3 y Django REST Framework.

- **Evaluación 3:** vistas web de la app `bodega` (login, CRUD de productos y despachos, gestión de usuarios).
- **Evaluación 4:** API interna `/api/v0/` con autenticación JWT (app `api`).

## Requisitos

- Python 3.12
- pip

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
| `/admin/`                | Django Admin                         |

## API interna `/api/v0/` (Evaluación 4)

Todas las rutas, salvo login y refresh, exigen el encabezado `Authorization: Bearer <access>`.

| Método | Ruta                          | Respuestas            |
|--------|-------------------------------|-----------------------|
| POST   | `/api/v0/auth/login/`         | 200, 400, 401         |
| POST   | `/api/v0/auth/refresh/`       | 200, 400, 401         |
| GET    | `/api/v0/auth/me/`            | 200, 401              |
| GET    | `/api/v0/products/`           | 200, 401 (paginado de 25, `?page=N`) |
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
