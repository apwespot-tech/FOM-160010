from datetime import date

from pydantic import BaseModel, ConfigDict, Field
from typing import Literal

class CategoryBase(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=100)

class CategoryCreate(CategoryBase):
    pass

class CategoryResponse(CategoryBase):
    id: int

    model_config = ConfigDict(from_attributes=True)

class ImpressionBase(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=200)
    description: str = ""
    date: date
    image: str | None = None
    size: Literal["large", "medium", "small"] = "medium"
    is_favorite: bool = False
    category_id: int

class ImpressionCreate(ImpressionBase):
    pass

class ImpressionUpdate(ImpressionBase):
    pass

class ImpressionResponse(ImpressionBase):
    id: int

    model_config = ConfigDict(from_attributes=True)

class AchievementNotification(BaseModel):
    id: str
    title: str
    description: str

class ImpressionCreatedResponse(BaseModel):
    impression: ImpressionResponse
    new_achievements: list[AchievementNotification]

class UserCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    username: str = Field(min_length=3, max_length=100)
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=8, max_length=128)

class UserLogin(BaseModel):
    email: str
    password: str

class UserResponse(BaseModel):
    id: int
    username: str
    email: str

    model_config = ConfigDict(from_attributes=True)