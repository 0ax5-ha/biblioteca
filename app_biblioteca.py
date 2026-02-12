"""
Sistema de biblioteca: usuarios, libros y préstamos.
Flask + SQLAlchemy + SQLite. Autenticación por sesión. Rol admin.
"""
import os
import requests
from functools import wraps
from flask import Flask, request, jsonify, render_template, session, redirect, url_for
from werkzeug.security import generate_password_hash, check_password_hash
from biblioteca.models import db, Usuario, Libro, Prestamo
from datetime import datetime

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "cambiar-en-produccion-biblioteca-2025")
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get(
    "DATABASE_URI", "sqlite:///biblioteca.db"
)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db.init_app(app)


def require_login(f):
    @wraps(f)
    def inner(*args, **kwargs):
        if "user_id" not in session:
            if request.is_json or request.headers.get("Accept", "").startswith("application/json"):
                return jsonify({"error": "Debes iniciar sesión"}), 401
            return redirect(url_for("index"))
        return f(*args, **kwargs)
    return inner


def require_admin(f):
    @wraps(f)
    def inner(*args, **kwargs):
        if "user_id" not in session:
            if request.is_json or request.headers.get("Accept", "").startswith("application/json"):
                return jsonify({"error": "Debes iniciar sesión"}), 401
            return redirect(url_for("index"))
        u = Usuario.query.get(session["user_id"])
        if not u or not u.es_admin:
            if request.is_json or request.headers.get("Accept", "").startswith("application/json"):
                return jsonify({"error": "Solo administradores"}), 403
            return redirect(url_for("index"))
        return f(*args, **kwargs)
    return inner


# ---------- Auth (público) ----------

@app.route("/registro", methods=["POST"])
def registro():
    """Registrar nuevo usuario (RUT, nombre, contraseña). No admin."""
    data = request.get_json() or {}
    rut = (data.get("rut") or "").strip()
    nombre = (data.get("nombre") or "").strip()
    password = data.get("password") or ""
    if not rut or not nombre:
        return jsonify({"error": "Se requieren rut y nombre"}), 400
    if len(password) < 4:
        return jsonify({"error": "La contraseña debe tener al menos 4 caracteres"}), 400
    if Usuario.query.filter_by(rut=rut).first():
        return jsonify({"error": "Ya existe un usuario con ese RUT. Inicia sesión."}), 409
    u = Usuario(
        rut=rut,
        nombre=nombre,
        password_hash=generate_password_hash(password),
        es_admin=False,
    )
    db.session.add(u)
    db.session.commit()
    return jsonify(u.to_dict()), 201


@app.route("/login", methods=["POST"])
def login():
    """Iniciar sesión con RUT y contraseña."""
    data = request.get_json() or {}
    rut = (data.get("rut") or "").strip()
    password = data.get("password") or ""
    if not rut or not password:
        return jsonify({"error": "RUT y contraseña requeridos"}), 400
    u = Usuario.query.filter_by(rut=rut).first()
    if not u or not u.password_hash or not check_password_hash(u.password_hash, password):
        return jsonify({"error": "RUT o contraseña incorrectos"}), 401
    session["user_id"] = u.id
    session.permanent = True
    return jsonify(u.to_dict())


@app.route("/logout", methods=["POST"])
def logout():
    """Cerrar sesión."""
    session.pop("user_id", None)
    return jsonify({"ok": True})


@app.route("/sesion", methods=["GET"])
def sesion_actual():
    """Obtener usuario actual (para la interfaz)."""
    if "user_id" not in session:
        return jsonify({"user": None}), 200
    u = Usuario.query.get(session["user_id"])
    if not u:
        session.pop("user_id", None)
        return jsonify({"user": None}), 200
    return jsonify({"user": u.to_dict()})


# ---------- Usuarios (solo admin) ----------

@app.route("/usuarios", methods=["POST"])
@require_admin
def crear_usuario_admin():
    """Solo admin: crear usuario (para dar de alta sin registro público)."""
    data = request.get_json() or {}
    rut = (data.get("rut") or "").strip()
    nombre = (data.get("nombre") or "").strip()
    password = (data.get("password") or "").strip()
    if not rut or not nombre:
        return jsonify({"error": "Se requieren rut y nombre"}), 400
    if Usuario.query.filter_by(rut=rut).first():
        return jsonify({"error": "Ya existe un usuario con ese RUT"}), 409
    u = Usuario(
        rut=rut,
        nombre=nombre,
        password_hash=generate_password_hash(password or "cambio123"),
        es_admin=data.get("es_admin") is True,
    )
    db.session.add(u)
    db.session.commit()
    return jsonify(u.to_dict()), 201


@app.route("/usuarios", methods=["GET"])
@require_admin
def listar_usuarios():
    """Solo admin: listar todos los usuarios."""
    usuarios = Usuario.query.all()
    return jsonify([u.to_dict() for u in usuarios])


@app.route("/usuarios/<int:uid>", methods=["GET"])
def obtener_usuario(uid):
    """Obtener usuario por id (propio o admin)."""
    if "user_id" in session and session["user_id"] == uid:
        u = Usuario.query.get_or_404(uid)
        return jsonify(u.to_dict())
    u = Usuario.query.get_or_404(uid)
    admin = Usuario.query.get(session.get("user_id")) if session.get("user_id") else None
    if admin and admin.es_admin:
        return jsonify(u.to_dict())
    return jsonify({"error": "No autorizado"}), 403


# ---------- Libros ----------

@app.route("/libros", methods=["GET"])
def listar_libros():
    """Catálogo público (solo lectura)."""
    libros = Libro.query.order_by(Libro.titulo).all()
    return jsonify([l.to_dict() for l in libros])


@app.route("/libros/<int:lid>", methods=["GET"])
def obtener_libro(lid):
    """Consultar un libro (público)."""
    libro = Libro.query.get_or_404(lid)
    return jsonify(libro.to_dict())


@app.route("/libros/<int:lid>/mas-info", methods=["GET"])
def libro_mas_info(lid):
    """Más información del libro: Open Library + opcional recomendación IA."""
    libro = Libro.query.get_or_404(lid)
    descripcion = None
    recomendacion_ia = None

    try:
        # Buscar en Open Library
        r = requests.get(
            "https://openlibrary.org/search.json",
            params={"title": libro.titulo[:50], "author": libro.autor[:30]},
            timeout=5,
        )
        if r.ok:
            data = r.json()
            docs = data.get("docs") or []
            if docs:
                work_key = docs[0].get("key")  # e.g. /works/OL123W
                if work_key:
                    wr = requests.get(
                        f"https://openlibrary.org{work_key}.json",
                        timeout=5,
                    )
                    if wr.ok:
                        work = wr.json()
                        descripcion = work.get("description")
                        if isinstance(descripcion, dict):
                            descripcion = descripcion.get("value") or descripcion.get("value", "")
                        if not descripcion and libro.sinopsis:
                            descripcion = libro.sinopsis
    except Exception:
        pass

    if not descripcion and libro.sinopsis:
        descripcion = libro.sinopsis
    if not descripcion:
        descripcion = "No hay descripción adicional disponible."

    # Opcional: recomendación con IA si hay API key
    api_key = os.environ.get("OPENAI_API_KEY")
    if api_key:
        try:
            resp = requests.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={
                    "model": "gpt-3.5-turbo",
                    "messages": [
                        {"role": "system", "content": "Responde en una o dos frases breves, en español. Di por qué puede interesar leer este libro o a quién le gustaría."},
                        {"role": "user", "content": f"Libro: {libro.titulo}, de {libro.autor}. Sinopsis: {libro.sinopsis or descripcion[:200]}"},
                    ],
                    "max_tokens": 120,
                },
                timeout=10,
            )
            if resp.ok:
                data = resp.json()
                choices = data.get("choices") or []
                if choices:
                    recomendacion_ia = (choices[0].get("message") or {}).get("content", "").strip()
        except Exception:
            pass

    return jsonify({
        "titulo": libro.titulo,
        "autor": libro.autor,
        "descripcion": descripcion,
        "recomendacion_ia": recomendacion_ia,
    })


@app.route("/libros", methods=["POST"])
@require_admin
def crear_libro():
    """Solo admin: agregar libro."""
    data = request.get_json() or {}
    titulo = (data.get("titulo") or "").strip()
    autor = (data.get("autor") or "").strip()
    sinopsis = (data.get("sinopsis") or "").strip() or None
    cover_url = (data.get("cover_url") or "").strip() or None
    stock = data.get("stock")
    if stock is None:
        stock = 0
    try:
        stock = int(stock)
        if stock < 0:
            raise ValueError("stock no puede ser negativo")
    except (TypeError, ValueError):
        return jsonify({"error": "stock debe ser un número entero >= 0"}), 400
    if not titulo or not autor:
        return jsonify({"error": "Se requieren titulo y autor"}), 400
    libro = Libro(titulo=titulo, autor=autor, stock=stock, sinopsis=sinopsis, cover_url=cover_url)
    db.session.add(libro)
    db.session.commit()
    return jsonify(libro.to_dict()), 201


# ---------- Préstamos ----------

@app.route("/prestamos", methods=["POST"])
@require_login
def crear_prestamo():
    """Usuario logueado: pedir préstamo (para sí mismo). Body puede tener libro_id; usuario_id = sesión."""
    data = request.get_json() or {}
    libro_id = data.get("libro_id")
    usuario_id = session.get("user_id")
    if not usuario_id:
        return jsonify({"error": "Debes iniciar sesión"}), 401
    if libro_id is None:
        return jsonify({"error": "Se requiere libro_id"}), 400
    usuario = Usuario.query.get(usuario_id)
    libro = Libro.query.get(libro_id)
    if not usuario:
        return jsonify({"error": "Usuario no encontrado"}), 404
    if not libro:
        return jsonify({"error": "Libro no encontrado"}), 404
    if libro.stock <= 0:
        return jsonify({"error": "No hay stock disponible para este libro"}), 400
    libro.stock -= 1
    prestamo = Prestamo(usuario_id=usuario_id, libro_id=libro_id)
    db.session.add(prestamo)
    db.session.commit()
    return jsonify(prestamo.to_dict()), 201


@app.route("/prestamos/<int:pid>/devolucion", methods=["POST"])
@require_login
def devolver_prestamo(pid):
    """Devolver préstamo (solo el dueño del préstamo o admin)."""
    prestamo = Prestamo.query.get_or_404(pid)
    uid = session.get("user_id")
    admin = Usuario.query.get(uid).es_admin if uid else False
    if prestamo.usuario_id != uid and not admin:
        return jsonify({"error": "No puedes devolver este préstamo"}), 403
    if prestamo.devuelto:
        return jsonify({"error": "Este préstamo ya fue devuelto"}), 400
    prestamo.devuelto = True
    prestamo.fecha_devolucion = datetime.utcnow()
    prestamo.libro.stock += 1
    db.session.commit()
    return jsonify(prestamo.to_dict())


@app.route("/prestamos", methods=["GET"])
@require_login
def listar_prestamos():
    """Listar préstamos: admin ve todos; usuario solo los suyos."""
    uid = session.get("user_id")
    u = Usuario.query.get(uid) if uid else None
    admin = u.es_admin if u else False
    q = Prestamo.query
    if not admin:
        q = q.filter_by(usuario_id=uid)
    solo_activos = request.args.get("activos", "").lower() in ("1", "true", "yes")
    if solo_activos:
        q = q.filter_by(devuelto=False)
    q = q.order_by(Prestamo.fecha.desc())
    prestamos = q.all()
    return jsonify([p.to_dict() for p in prestamos])


# ---------- Interfaz e init ----------

@app.route("/")
def index():
    """Interfaz web: login o app según sesión."""
    return render_template("biblioteca.html")


@app.cli.command("init-db")
def init_db():
    """Crear todas las tablas."""
    with app.app_context():
        db.create_all()
        _migrate_sqlite()
    print("Tablas creadas correctamente.")


@app.cli.command("seed")
def seed():
    """Crear admin y libros de ejemplo."""
    with app.app_context():
        db.create_all()
        _migrate_sqlite()
        if Usuario.query.filter_by(rut="11111111-1").first():
            print("Seed ya ejecutado (admin existe).")
            return
        admin = Usuario(
            rut="11111111-1",
            nombre="Administrador",
            password_hash=generate_password_hash("admin123"),
            es_admin=True,
        )
        db.session.add(admin)
        # (titulo, autor, sinopsis, stock, cover_url Open Library)
        base = "https://covers.openlibrary.org/b/olid/"
        ejemplos = [
            ("Cien años de soledad", "Gabriel García Márquez", "En Macondo, la familia Buendía vive un siglo de amor, guerras y prodigios. Un realismo mágico que marcó la literatura latinoamericana.", 3, base + "OL7353617M-M.jpg"),
            ("1984", "George Orwell", "Winston Smith vive bajo el régimen del Gran Hermano, donde el pensamiento está vigilado y la verdad se reescribe cada día.", 2, base + "OL7364018M-M.jpg"),
            ("El principito", "Antoine de Saint-Exupéry", "Un niño de otro planeta viaja por mundos y enseña que solo se ve bien con el corazón. Lo esencial es invisible a los ojos.", 4, base + "OL7959022M-M.jpg"),
            ("Don Quijote de la Mancha", "Miguel de Cervantes", "Alonso Quijano enloquece leyendo libros de caballerías y sale a vivir aventuras como Don Quijote, con su fiel Sancho Panza.", 2, base + "OL23276589M-M.jpg"),
            ("Rayuela", "Julio Cortázar", "La historia de Horacio Oliveira en París y Buenos Aires. Se puede leer en orden lineal o siguiendo el tablero de rayuela.", 1, base + "OL7599222M-M.jpg"),
            ("Ficciones", "Jorge Luis Borges", "Laberintos, bibliotecas infinitas y realidades que se bifurcan. Cuentos que redefinieron el género.", 2, base + "OL7483421M-M.jpg"),
            ("Pedro Páramo", "Juan Rulfo", "Juan Preciado llega a Comala en busca de su padre. Un pueblo de muertos y recuerdos en el México rural.", 2, base + "OL7353618M-M.jpg"),
            ("Harry Potter y la piedra filosofal", "J. K. Rowling", "Harry descubre que es mago y entra al colegio Hogwarts, donde vivirá aventuras y se enfrentará al mal que mató a sus padres.", 3, base + "OL82584W-M.jpg"),
            ("El amor en los tiempos del cólera", "Gabriel García Márquez", "Florentino Ariza espera décadas para declarar su amor a Fermina Daza. Una historia de amor, tiempo y perseverancia.", 2, base + "OL7353616M-M.jpg"),
            ("La casa de los espíritus", "Isabel Allende", "Saga de la familia Trueba en un país latinoamericano. Amor, política y fantasía en un relato épico.", 2, base + "OL7353620M-M.jpg"),
            ("Como agua para chocolate", "Laura Esquivel", "Tita no puede casarse y canaliza sus emociones en la cocina. Cada receta desata pasión y magia en su familia.", 2, base + "OL7483494M-M.jpg"),
            ("El túnel", "Ernesto Sábato", "Juan Pablo Castel mata a María. En este monólogo confiesa su obsesión y el amor que lo llevó al crimen.", 2, base + "OL7353622M-M.jpg"),
            ("El nombre de la rosa", "Umberto Eco", "En una abadía medieval, el franciscano Guillermo de Baskerville investiga una serie de muertes rodeadas de libros prohibidos.", 2, base + "OL7353619M-M.jpg"),
            ("Los miserables", "Victor Hugo", "Jean Valjean, condenado por robar pan, rehace su vida y se cruza con la justicia y el amor en el París del XIX.", 1, base + "OL7353621M-M.jpg"),
            ("Crimen y castigo", "Fiódor Dostoievski", "Raskolnikov asesina a una usurera y arrastra la culpa. Una exploración del bien, el mal y la redención.", 2, base + "OL7353615M-M.jpg"),
            ("Cumbres borrascosas", "Emily Brontë", "En los páramos de Yorkshire, Heathcliff y Catherine viven un amor destructivo que marca a varias generaciones.", 2, base + "OL7353614M-M.jpg"),
            ("Orgullo y prejuicio", "Jane Austen", "Elizabeth Bennet y el señor Darcy se desprecian al principio, pero el amor y la verdad acaban imponiéndose.", 3, base + "OL7353623M-M.jpg"),
            ("El gran Gatsby", "F. Scott Fitzgerald", "En los años veinte, Jay Gatsby intenta recuperar el amor de Daisy en una América de fiestas y sueños rotos.", 2, base + "OL7353612M-M.jpg"),
            ("Matar un ruiseñor", "Harper Lee", "En el sur de EE.UU., Atticus Finch defiende a un hombre negro acusado de violación. Una novela sobre justicia y moral.", 2, base + "OL7353613M-M.jpg"),
            ("Fahrenheit 451", "Ray Bradbury", "En un futuro donde los libros están prohibidos, el bombero Montag empieza a leer y a cuestionar el orden establecido.", 2, base + "OL7353611M-M.jpg"),
            ("Un mundo feliz", "Aldous Huxley", "Una sociedad futura controla la felicidad con la genética y el placer. La libertad y el arte han sido sacrificados.", 2, base + "OL7353624M-M.jpg"),
            ("El guardián entre el centeno", "J. D. Salinger", "Holden Caulfield recorre Nueva York después de ser expulsado del instituto. Un retrato de la adolescencia y la rebeldía.", 2, base + "OL7353610M-M.jpg"),
            ("El aleph", "Jorge Luis Borges", "Cuentos sobre el infinito, el tiempo y la identidad. Incluye el relato del objeto que contiene todos los puntos del universo.", 2, base + "OL7483419M-M.jpg"),
            ("La tregua", "Mario Benedetti", "Martín Santomé, viudo y cercano a la jubilación, encuentra un nuevo amor que le dará esperanza y también dolor.", 2, base + "OL7353625M-M.jpg"),
            ("Crónica de una muerte anunciada", "Gabriel García Márquez", "Todo el pueblo sabe que Santiago Nasar va a morir, pero nadie lo evita. Una crónica sobre el honor y la complicidad.", 2, base + "OL7353609M-M.jpg"),
            ("El señor de los anillos", "J. R. R. Tolkien", "Frodo debe destruir el Anillo Único en el Monte del Destino. La gran saga de la Tierra Media.", 2, base + "OL7353626M-M.jpg"),
        ]
        for titulo, autor, sinopsis, stock, cover_url in ejemplos:
            db.session.add(Libro(titulo=titulo, autor=autor, sinopsis=sinopsis, stock=stock, cover_url=cover_url))
        db.session.commit()
    print("Seed listo. Admin: RUT 11111111-1, contraseña admin123.")


def _migrate_sqlite():
    """Añadir columnas nuevas si no existen (SQLite)."""
    from sqlalchemy import text
    try:
        with db.engine.connect() as c:
            for sql in [
                "ALTER TABLE usuarios ADD COLUMN password_hash VARCHAR(255) DEFAULT ''",
                "ALTER TABLE usuarios ADD COLUMN es_admin BOOLEAN DEFAULT 0",
                "ALTER TABLE libros ADD COLUMN sinopsis VARCHAR(2000)",
                "ALTER TABLE libros ADD COLUMN cover_url VARCHAR(500)",
            ]:
                try:
                    c.execute(text(sql))
                    c.commit()
                except Exception:
                    pass
    except Exception:
        pass


if __name__ == "__main__":
    with app.app_context():
        db.create_all()
        _migrate_sqlite()
    app.run(debug=True, port=5000)
