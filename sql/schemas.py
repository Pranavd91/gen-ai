from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, EmailStr

class UserBase(BaseModel):
    username : str = Field(min_length=1)
    email : str = Field(min_length=1)
    author : EmailStr = Field(min_length=1)

class UserCreate(UserBase):
    pass

class UserResponse(UserBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    date_posted: str

class PostBase(BaseModel):
    title : str = Field(min_length=1)
    content : str = Field(min_length=1)
    author : str = Field(min_length=1)

class PostCreate(PostBase):
    user_id:int

class PostResponse(PostBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id:int
    date_posted: datetime
    author: UserResponse
