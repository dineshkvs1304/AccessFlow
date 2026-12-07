from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.models.enums import AccountRole


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int


class IdentityResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    employee_code: str
    name: str
    email: str
    department: str
    role: str
    account_role: AccountRole
    is_active: bool
