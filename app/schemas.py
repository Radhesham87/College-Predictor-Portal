from typing import List, Optional

from pydantic import BaseModel, EmailStr, Field


class RegisterIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    mobile: Optional[str] = None
    state: Optional[str] = None
    city: Optional[str] = None


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    full_name: str
    is_approved: bool


class PredictIn(BaseModel):
    mode: str = "score"                 # score | air | sml
    value: float
    category: str = "OPEN"
    gender: str = "M"
    degrees: List[str] = []
    statuses: List[str] = []
    include_open: bool = True


class UserOut(BaseModel):
    id: int
    full_name: str
    email: EmailStr
    mobile: Optional[str] = None
    role: str
    is_active: bool
    is_approved: bool

    class Config:
        from_attributes = True
