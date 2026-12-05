
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from sql.models import User
from sql.db import Base, engine, get_db
from sql.schemas import UserCreate, UserResponse

Base.metadata.create_all(bind=engine)

app = FastAPI()

DBSession = Annotated[Session, Depends(get_db)]


@app.post(
    "/api/users",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED
)
def create_user(user: UserCreate, db: DBSession):

    existing_user = db.scalar(
        select(User).where(
            User.username == user.username
        )
    )

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="Username already exists"
        )

    existing_email = db.scalar(
        select(User).where(
            User.email == user.email
        )
    )

    if existing_email:
        raise HTTPException(
            status_code=409,
            detail="Email already registered"
        )

    new_user = User(
        username=user.username,
        email=user.email
    )

    try:
        db.add(new_user)
        db.commit()
        db.refresh(new_user)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="User conflicts with existing data"
        )

    return new_user
