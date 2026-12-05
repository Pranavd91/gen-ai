from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase , sessionmaker

DB_URL = "sqlite:///.blog.db"

engine = create_engine(
    DB_URL,
    connect_args={"check_same_thread":False},
)


SessionLocal = sessionmaker(autoflush=False,bind=engine,autocommit=False)

class Base(DeclarativeBase):
    pass


def get_db():
    with SessionLocal() as db:
        yield db