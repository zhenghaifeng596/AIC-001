from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator


def validate_password_strength(value: str) -> str:
    if len(value) < 12:
        raise ValueError("密码至少需要 12 个字符")
    if len(value) > 128:
        raise ValueError("密码不能超过 128 个字符")
    if not any(character.isalpha() for character in value) or not any(
        character.isdigit() for character in value
    ):
        raise ValueError("密码必须同时包含字母和数字")
    return value


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class BootstrapRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    email: EmailStr
    display_name: str = Field(min_length=1, max_length=100)
    password: str

    @field_validator("password")
    @classmethod
    def strong_password(cls, value: str) -> str:
        return validate_password_strength(value)


class UserCreateRequest(BootstrapRequest):
    role: Literal["founder", "admin", "manager", "reviewer", "member"] = "member"
    department_id: UUID | None = None


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: EmailStr
    display_name: str
    role: str
    department_id: UUID | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class UserUpdateRequest(BaseModel):
    """Founder-only account status/role update (never password material)."""

    model_config = ConfigDict(extra="forbid")

    role: Literal["founder", "admin", "manager", "reviewer", "member"] | None = None
    is_active: bool | None = None

    @model_validator(mode="after")
    def at_least_one_non_null_update(self) -> UserUpdateRequest:
        if self.role is None and self.is_active is None:
            raise ValueError("至少需要提供一个非空的 role 或 is_active")
        return self


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_minutes: int
