from pydantic import BaseModel, Field


class ModelItem(BaseModel):
    id: str = Field(..., description="Unique model identifier or Ollama tag")
    name: str = Field(..., description="Human-readable model name")
    provider: str = Field(..., description="Provider name: ollama, openai, gemini, anthropic")
    size_band: str = Field(..., description="Size category: 1B, 3B, 7B, 14B, 70B, hosted")
    parameter_size: str | None = None
    capabilities: list[str] = Field(..., description="List of capabilities: chat, embedding, vision, reasoning")
    installed: bool = Field(..., description="Whether model is locally installed or key is present")
    requires_api_key: bool = Field(False)
    key_present: bool = Field(True)
    vram_required_gb: float | None = None
    too_large_for_vram: bool = Field(False)
    install_hint: str | None = None


class ModelsDiscoveryResponse(BaseModel):
    models: list[ModelItem]
    providers: list[str]
    default_chat_model: str
    default_embedding_model: str
