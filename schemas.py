from pydantic import BaseModel, EmailStr, ConfigDict


# ============================================================
# USER SCHEMAS
# ============================================================

class UserCreate(BaseModel):
    username: str
    email: EmailStr
    password: str


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserResponse(BaseModel):
    id: int
    username: str
    email: EmailStr

    model_config = ConfigDict(
        from_attributes=True
    )


class TokenResponse(BaseModel):
    access_token: str
    token_type: str


# ============================================================
# FILE SCHEMAS
# ============================================================

class FileResponse(BaseModel):
    id: int
    original_filename: str
    stored_filename: str
    content_type: str
    size: int
    uploaded_at: str
    expires_at: str

    model_config = ConfigDict(
        from_attributes=True
    )