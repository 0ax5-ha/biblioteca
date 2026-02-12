# Sistema de Biblioteca (Flask + SQLAlchemy + SQLite)

## Cómo ejecutar

```bash
# Desde la raíz del proyecto (c:\Users\maxi\vsc)
pip install -r requirements.txt
python app_biblioteca.py
```

Abre **http://127.0.0.1:5000**. La primera vez conviene cargar libros de ejemplo y un usuario administrador:

```bash
flask --app app_biblioteca seed
```

- **Admin:** RUT `11111111-1`, contraseña `admin123`
- Cualquier otro usuario puede **registrarse** (RUT, nombre, contraseña) y luego **iniciar sesión**.

## Qué hace cada uno

- **Usuario:** ve el **catálogo** (27 libros de ejemplo), puede pedir libros en préstamo y ver/devolver **Mis préstamos**. En cada libro: pasar el cursor muestra la **sinopsis**; **Pedir** para préstamo; **Más info** abre un agente que trae descripción ampliada (Open Library) y, si configuras IA, una recomendación.
- **Administrador:** **Administración** → agregar libros, ver usuarios y todos los préstamos.

## Interfaz (minimalista)

- **Tema:** botón 🌙/☀️ para cambiar entre **claro** y **oscuro** (se guarda en el navegador).
- **Catálogo:** portadas desde [Open Library](https://openlibrary.org/dev/docs/api/covers). Sinopsis al pasar el cursor; botones **Pedir** y **Más info** sin solaparse.
- **Más información:** al pulsar **Más info** se consulta Open Library y, si existe `OPENAI_API_KEY`, se añade una recomendación breve generada por IA.

## Modelo de datos

- **usuarios**: id, rut, nombre, password_hash, es_admin
- **libros**: id, titulo, autor, stock, sinopsis, cover_url
- **prestamos**: id, usuario_id, libro_id, fecha, devuelto, fecha_devolucion

## Endpoints (resumen)

| Ruta | Quién | Descripción |
|------|--------|-------------|
| POST /registro | Público | Registrarse (rut, nombre, password) |
| POST /login | Público | Iniciar sesión |
| POST /logout | Logueado | Cerrar sesión |
| GET /sesion | Público | Usuario actual (o null) |
| GET /libros | Público | Catálogo |
| GET /libros/:id/mas-info | Público | Descripción ampliada + opcional IA |
| POST /libros | Admin | Agregar libro |
| GET /prestamos | Logueado | Mis préstamos (admin: todos) |
| POST /prestamos | Logueado | Pedir préstamo (libro_id) |
| POST /prestamos/:id/devolucion | Logueado (dueño o admin) | Devolver |
| GET /usuarios | Admin | Listar usuarios |

## Recomendación con IA (opcional)

Si defines la variable de entorno `OPENAI_API_KEY`, el botón **Más info** de cada libro mostrará además una breve recomendación generada por IA (por qué puede interesarte el libro). Sin la variable, solo se muestra la descripción de Open Library.

## Inicializar solo tablas

```bash
flask --app app_biblioteca init-db
```
