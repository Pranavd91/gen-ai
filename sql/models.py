from __future__ import annotations
from datetime import UTC ,datetime

from sqlalchemy import DateTime, ForeignKey , Integer , String , Text
from sqlalchemy.orm import Mapped, MappedColumn , relationship


from .db import Base

class User(Base):
    __tablename__ = "users"

    id : Mapped[int] = MappedColumn(Integer, primary_key=True, index=True)
    username: Mapped[str] = MappedColumn(String(50), unique=True, nullable=False)
    posts: Mapped[list[Post]] = relationship(back_populates="author")

class Post(Base):
     __tablename__ = "posts"

     id: Mapped[int] = MappedColumn(Integer, primary_key=True, index=True)
     title: Mapped[str] = MappedColumn(String(100), nullable=False)
     content: Mapped[str] = MappedColumn(Text, nullable=False)
     user_id: Mapped[int] = MappedColumn(
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )   
     date_posted: Mapped[datetime] = MappedColumn(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
    )
     author: Mapped[User] = relationship(back_populates="posts")


