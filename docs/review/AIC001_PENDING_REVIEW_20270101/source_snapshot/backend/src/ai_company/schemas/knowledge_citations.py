from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ModelKnowledgeCitation(BaseModel):
    """A model-authored reference to an authorized knowledge excerpt.

    The field is parsed for server-side verification but is excluded from
    serialized model output. Verified copies are stored separately as
    ``model_knowledge_citations`` task metadata.
    """

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    document_id: UUID
    quote: str = Field(min_length=8, max_length=240)
