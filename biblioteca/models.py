"""
Modelos SQLAlchemy para el sistema de biblioteca.
Relaciones: Usuario 1:N Préstamos, Libro 1:N Préstamos.
"""
from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import ForeignKey

db = SQLAlchemy()


class Usuario(db.Model):
    """Usuario registrado con RUT, nombre y contraseña. Puede ser admin."""
    __tablename__ = "usuarios"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    rut: Mapped[str] = mapped_column(unique=True, nullable=False, index=True)
    nombre: Mapped[str] = mapped_column(nullable=False)
    password_hash: Mapped[str] = mapped_column(nullable=False, default="")
    es_admin: Mapped[bool] = mapped_column(nullable=False, default=False)

    prestamos: Mapped[list["Prestamo"]] = relationship("Prestamo", back_populates="usuario")

    def to_dict(self):
        return {
            "id": self.id,
            "rut": self.rut,
            "nombre": self.nombre,
            "es_admin": self.es_admin,
        }


class Libro(db.Model):
    """Libro con título, autor, stock y sinopsis."""
    __tablename__ = "libros"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    titulo: Mapped[str] = mapped_column(nullable=False)
    autor: Mapped[str] = mapped_column(nullable=False)
    stock: Mapped[int] = mapped_column(nullable=False, default=0)
    sinopsis: Mapped[str | None] = mapped_column(nullable=True, default=None)
    cover_url: Mapped[str | None] = mapped_column(nullable=True, default=None)

    prestamos: Mapped[list["Prestamo"]] = relationship("Prestamo", back_populates="libro")

    def to_dict(self):
        return {
            "id": self.id,
            "titulo": self.titulo,
            "autor": self.autor,
            "stock": self.stock,
            "sinopsis": self.sinopsis or "",
            "cover_url": self.cover_url or "",
        }

    @property
    def disponible(self) -> bool:
        return self.stock > 0


class Prestamo(db.Model):
    """Préstamo: asocia usuario + libro; fecha; devolución opcional."""
    __tablename__ = "prestamos"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), nullable=False)
    libro_id: Mapped[int] = mapped_column(ForeignKey("libros.id"), nullable=False)
    fecha: Mapped[datetime] = mapped_column(nullable=False, default=datetime.utcnow)
    devuelto: Mapped[bool] = mapped_column(nullable=False, default=False)
    fecha_devolucion: Mapped[datetime | None] = mapped_column(nullable=True)

    usuario: Mapped["Usuario"] = relationship("Usuario", back_populates="prestamos")
    libro: Mapped["Libro"] = relationship("Libro", back_populates="prestamos")

    def to_dict(self):
        return {
            "id": self.id,
            "usuario_id": self.usuario_id,
            "libro_id": self.libro_id,
            "fecha": self.fecha.isoformat() if self.fecha else None,
            "devuelto": self.devuelto,
            "fecha_devolucion": self.fecha_devolucion.isoformat() if self.fecha_devolucion else None,
        }
