from __future__ import annotations

import re
from datetime import datetime
from urllib.parse import urlsplit
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

MIME_TYPE_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.+-]*/[A-Za-z0-9][A-Za-z0-9.+-]*$")


def _normalize_tags(value: list[str]) -> list[str]:
    cleaned: list[str] = []
    for raw in value:
        tag = raw.strip()
        if not tag:
            raise ValueError("标签不能为空")
        if len(tag) > 64:
            raise ValueError("标签最长 64 个字符")
        if any(character in tag for character in ("\x00", "\n", "\r", "\t")):
            raise ValueError("标签不能包含控制字符")
        if tag not in cleaned:
            cleaned.append(tag)
    if len(cleaned) > 20:
        raise ValueError("标签最多 20 个")
    return cleaned


def _validate_mime_type(value: str | None) -> str | None:
    if value is not None and not MIME_TYPE_PATTERN.fullmatch(value):
        raise ValueError("mime_type 格式无效")
    return value


def _validate_source_uri(value: str | None) -> str | None:
    if value is not None:
        if any(character in value for character in ("\x00", "\n", "\r")):
            raise ValueError("source_uri 不能包含控制字符")
        try:
            parsed = urlsplit(value)
        except ValueError as exc:
            raise ValueError("source_uri 格式无效") from exc
        if parsed.username is not None or parsed.password is not None:
            raise ValueError("source_uri 不能包含用户名或密码等凭据信息")
    return value


class KnowledgeDocBase(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=240)
    content: str = Field(min_length=1, max_length=200_000)
    excerpt: str | None = Field(default=None, max_length=1000)
    source_uri: str | None = Field(default=None, max_length=2000)
    mime_type: str = Field(default="text/plain", min_length=1, max_length=120)
    tags: list[str] = Field(default_factory=list, max_length=20)
    project_id: UUID | None = None

    @field_validator("mime_type")
    @classmethod
    def validate_mime_type(cls, value: str) -> str:
        validated = _validate_mime_type(value)
        assert validated is not None
        return validated

    @field_validator("source_uri")
    @classmethod
    def validate_source_uri(cls, value: str | None) -> str | None:
        return _validate_source_uri(value)

    @field_validator("tags")
    @classmethod
    def normalize_tags(cls, value: list[str]) -> list[str]:
        return _normalize_tags(value)


class KnowledgeDocCreate(KnowledgeDocBase):
    pass


class KnowledgeDocUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str | None = Field(default=None, min_length=1, max_length=240)
    content: str | None = Field(default=None, min_length=1, max_length=200_000)
    excerpt: str | None = Field(default=None, max_length=1000)
    source_uri: str | None = Field(default=None, max_length=2000)
    mime_type: str | None = Field(default=None, min_length=1, max_length=120)
    tags: list[str] | None = Field(default=None, max_length=20)
    project_id: UUID | None = None

    @field_validator("mime_type")
    @classmethod
    def validate_mime_type(cls, value: str | None) -> str | None:
        return _validate_mime_type(value)

    @field_validator("source_uri")
    @classmethod
    def validate_source_uri(cls, value: str | None) -> str | None:
        return _validate_source_uri(value)

    @field_validator("tags")
    @classmethod
    def normalize_tags(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        return _normalize_tags(value)

    @model_validator(mode="after")
    def validate_updates(self) -> KnowledgeDocUpdate:
        if not self.model_fields_set:
            raise ValueError("至少需要提供一个要修改的字段")
        required_fields = {"title", "content", "mime_type", "tags"}
        invalid = sorted(
            field
            for field in required_fields
            if field in self.model_fields_set and getattr(self, field) is None
        )
        if invalid:
            raise ValueError(f"这些字段不能为空: {', '.join(invalid)}")
        return self


class KnowledgeDocSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID | None
    title: str
    excerpt: str | None
    source_uri: str | None
    mime_type: str
    checksum_sha256: str
    tags: list[str]
    version: int
    is_archived: bool
    uploaded_by_id: UUID | None
    created_at: datetime
    updated_at: datetime


class KnowledgeDocRead(KnowledgeDocSummary):
    content: str


class KnowledgeDocListResponse(BaseModel):
    items: list[KnowledgeDocSummary]
    total: int
    limit: int
    offset: int


class KnowledgeSearchItem(KnowledgeDocSummary):
    score: int
    match_excerpt: str


class KnowledgeSearchResponse(BaseModel):
    items: list[KnowledgeSearchItem]
    total: int
    limit: int
    offset: int
