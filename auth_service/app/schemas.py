from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class LogoutRequest(BaseModel):
    refresh_token: str


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"

class PermissionOut(BaseModel):
    id: str
    name: str = Field(..., examples=["document:create"])
    description: str | None = None

    model_config = {"from_attributes": True}

class RoleOut(BaseModel):
    id: str
    name: str = Field(..., examples=["admin", "editor"])
    description: str | None = None
    permissions: list[PermissionOut] = []

    model_config = {"from_attributes": True}

class UserOut(BaseModel):
    id: str
    email: EmailStr
    roles: list[str]
    is_active: bool

    model_config = {"from_attributes": True}


class PermissionCreate(BaseModel):
    name: str = Field(..., min_length=3, max_length=100)
    description: str | None = Field(None, max_length=255)


class RoleCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    description: str | None = Field(None, max_length=255)


class AssignPermissionsToRole(BaseModel):
    permission_ids: list[str]


class AssignRolesToUser(BaseModel):
    role_ids: list[str]