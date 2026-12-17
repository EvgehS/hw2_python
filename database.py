from hashlib import pbkdf2_hmac
from pathlib import Path

from sqlalchemy import JSON, ForeignKey, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

DATA = Path("data")
engine = create_engine("sqlite:///data/tasks.db")
Session = sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    username: Mapped[str] = mapped_column(primary_key=True)
    salt: Mapped[bytes]
    password_hash: Mapped[bytes]


class Token(Base):
    __tablename__ = "tokens"

    value: Mapped[str] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(ForeignKey("users.username"))
    expires_at: Mapped[int]


class Task(Base):
    __tablename__ = "tasks"

    name: Mapped[str] = mapped_column(primary_key=True)
    params_schema: Mapped[dict] = mapped_column(JSON)
    result_schema: Mapped[dict] = mapped_column(JSON)


class Run(Base):
    __tablename__ = "runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(ForeignKey("users.username"))
    task: Mapped[str] = mapped_column(ForeignKey("tasks.name"))
    params: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(default="queued")
    error: Mapped[str | None]


class Result(Base):
    __tablename__ = "results"

    run_id: Mapped[int] = mapped_column(
        ForeignKey("runs.id"), primary_key=True
    )
    data: Mapped[dict] = mapped_column(JSON)
    file: Mapped[str]


def hash_password(password: str, salt: bytes) -> bytes:
    return pbkdf2_hmac("sha256", password.encode(), salt, 600_000)


def get_db():
    with Session() as db:
        yield db
