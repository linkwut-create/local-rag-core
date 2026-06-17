from typing import Literal

from pydantic import BaseModel, Field


class PackManifest(BaseModel):
    pack_id: str = Field(..., description="Unique identifier for the pack")
    name: str = Field(..., description="Human-readable name of the pack")
    source_type: Literal["private", "pack", "private_project", "source_code_index"] = Field(..., description="Whether the pack is private, public pack, or private project")
    domain: str | None = Field(None, description="Topic or category domain of the pack")
    description: str | None = Field(None, description="A description of the pack contents")
    version: str | None = Field("local", description="Version of the pack data")
    language: list[str] | None = Field(default_factory=list, description="Supported languages (e.g. ['zh', 'en'])")
    embedding_model: str | None = Field(None, description="Model used for chunk embedding")
    chunker_version: str | None = Field("v1", description="Version of chunker configuration")
    status: Literal["installed", "indexed", "enabled", "disabled", "broken"] = Field("enabled", description="Current operational status")
    license_note: str | None = Field(None, description="Upstream license restrictions")
    created_at: str | None = Field(None, description="Creation timestamp")

class Pack(BaseModel):
    pack_id: str
    name: str
    source_type: Literal["private", "pack", "private_project", "source_code_index"]
    domain: str | None = None
    description: str | None = None
    version: str | None = None
    status: Literal["installed", "indexed", "enabled", "disabled", "broken"]
    path: str
    manifest_path: str | None = None
    embedding_model: str | None = None
    chunker_version: str | None = None
    created_at: str
    updated_at: str

class Chunk(BaseModel):
    chunk_id: str
    pack_id: str
    source_type: Literal["private", "pack", "private_project", "source_code_index"]
    title: str | None = None
    text: str
    source_path: str | None = None
    url: str | None = None
    page: int | None = None
    section: str | None = None
    language: str | None = None
    token_count: int | None = None
    checksum: str | None = None
    created_at: str

class SearchResult(BaseModel):
    chunk_id: str
    source_type: Literal["private", "pack", "private_project", "source_code_index"]
    pack_id: str
    title: str | None = None
    section: str | None = None
    score: float
    semantic_score: float | None = None
    keyword_score: float | None = None
    rerank_score: float | None = None
    source_path: str | None = None
    url: str | None = None
    page: int | None = None
    text: str

class SearchQuery(BaseModel):
    query: str
    limit: int = Field(8, ge=1, le=100)
    mode: Literal["hybrid", "semantic", "keyword"] = "hybrid"
    scope_private: bool = True
    scope_packs: list[str] | None = None
    rerank: Literal["none", "bge"] = "none"
