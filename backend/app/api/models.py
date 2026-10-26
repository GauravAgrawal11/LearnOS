import os
import re

import httpx
from fastapi import APIRouter

from app.core.config import settings
from app.schemas.model import ModelItem, ModelsDiscoveryResponse

router = APIRouter(tags=["Models"])


def _estimate_vram(param_str: str | None) -> float | None:
    if not param_str:
        return None
    match = re.search(r"(\d+(?:\.\d+)?)b", param_str.lower())
    if match:
        params_b = float(match.group(1))
        # Estimate: 4-bit/8-bit quantization ~ 1.0 to 1.5 GB per 1B params + 1GB runtime overhead
        return round(params_b * 1.2 + 1.0, 1)
    return None


@router.get(
    "/models",
    response_model=ModelsDiscoveryResponse,
    summary="Discover locally installed Ollama models and configured hosted providers (A6)",
)
def discover_models() -> ModelsDiscoveryResponse:
    items: list[ModelItem] = []
    providers_found: set[str] = set()

    # 1. Discover local Ollama models via /api/tags
    ollama_url = getattr(settings, "OLLAMA_BASE_URL", "http://localhost:11434")
    try:
        with httpx.Client(timeout=1.5) as client:
            resp = client.get(f"{ollama_url}/api/tags")
            if resp.status_code == 200:
                data = resp.json()
                providers_found.add("ollama")
                for m in data.get("models", []):
                    model_tag = m.get("name", "")
                    details = m.get("details", {})
                    param_size = details.get("parameter_size") or ""

                    caps = ["chat"]
                    lower_tag = model_tag.lower()
                    if "embed" in lower_tag or "bge" in lower_tag or "nomic" in lower_tag:
                        caps = ["embedding"]
                    if "vision" in lower_tag or "llava" in lower_tag or "-vl" in lower_tag:
                        caps.append("vision")
                    if "r1" in lower_tag or "reason" in lower_tag or "qwq" in lower_tag:
                        caps.append("reasoning")

                    vram = _estimate_vram(param_size)
                    too_large = (vram is not None) and (vram > settings.GPU_VRAM_GB)

                    items.append(
                        ModelItem(
                            id=model_tag,
                            name=model_tag,
                            provider="ollama",
                            size_band=param_size.upper() if param_size else "Local",
                            parameter_size=param_size,
                            capabilities=caps,
                            installed=True,
                            requires_api_key=False,
                            key_present=True,
                            vram_required_gb=vram,
                            too_large_for_vram=too_large,
                            install_hint=f"ollama run {model_tag}",
                        )
                    )
    except Exception:
        # Ollama not running or unreachable
        pass

    # If Ollama has no models or wasn't running, provide discoverable uninstalled options with pull hint
    if not any(it.provider == "ollama" for it in items):
        items.extend(
            [
                ModelItem(
                    id="llama3.2:3b",
                    name="Llama 3.2 (3B)",
                    provider="ollama",
                    size_band="3B",
                    parameter_size="3B",
                    capabilities=["chat"],
                    installed=False,
                    requires_api_key=False,
                    key_present=True,
                    vram_required_gb=4.5,
                    too_large_for_vram=4.5 > settings.GPU_VRAM_GB,
                    install_hint="ollama pull llama3.2:3b",
                ),
                ModelItem(
                    id="nomic-embed-text",
                    name="Nomic Embed Text",
                    provider="ollama",
                    size_band="Embedding",
                    parameter_size="137M",
                    capabilities=["embedding"],
                    installed=False,
                    requires_api_key=False,
                    key_present=True,
                    vram_required_gb=1.0,
                    too_large_for_vram=False,
                    install_hint="ollama pull nomic-embed-text",
                ),
            ]
        )

    # 2. Hosted providers
    openai_key = os.environ.get("OPENAI_API_KEY", "")
    has_openai = bool(openai_key.strip())
    providers_found.add("openai")
    items.extend(
        [
            ModelItem(
                id="gpt-4o-mini",
                name="GPT-4o Mini",
                provider="openai",
                size_band="hosted",
                capabilities=["chat", "vision"],
                installed=has_openai,
                requires_api_key=True,
                key_present=has_openai,
                vram_required_gb=0.0,
                too_large_for_vram=False,
                install_hint="Set OPENAI_API_KEY environment variable",
            ),
            ModelItem(
                id="text-embedding-3-small",
                name="Text Embedding 3 Small",
                provider="openai",
                size_band="hosted",
                capabilities=["embedding"],
                installed=has_openai,
                requires_api_key=True,
                key_present=has_openai,
                vram_required_gb=0.0,
                too_large_for_vram=False,
                install_hint="Set OPENAI_API_KEY environment variable",
            ),
        ]
    )

    gemini_key = os.environ.get("GEMINI_API_KEY", "")
    has_gemini = bool(gemini_key.strip())
    providers_found.add("gemini")
    items.append(
        ModelItem(
            id="gemini-1.5-flash",
            name="Gemini 1.5 Flash",
            provider="gemini",
            size_band="hosted",
            capabilities=["chat", "vision"],
            installed=has_gemini,
            requires_api_key=True,
            key_present=has_gemini,
            vram_required_gb=0.0,
            too_large_for_vram=False,
            install_hint="Set GEMINI_API_KEY environment variable",
        )
    )

    anthropic_key = os.environ.get("ANTHROPIC_API_KEY", "")
    has_anthropic = bool(anthropic_key.strip())
    providers_found.add("anthropic")
    items.append(
        ModelItem(
            id="claude-3-5-sonnet-latest",
            name="Claude 3.5 Sonnet",
            provider="anthropic",
            size_band="hosted",
            capabilities=["chat", "vision", "reasoning"],
            installed=has_anthropic,
            requires_api_key=True,
            key_present=has_anthropic,
            vram_required_gb=0.0,
            too_large_for_vram=False,
            install_hint="Set ANTHROPIC_API_KEY environment variable",
        )
    )

    return ModelsDiscoveryResponse(
        models=items,
        providers=sorted(list(providers_found)),
        default_chat_model=settings.LLM_MODEL,
        default_embedding_model=settings.EMBEDDING_MODEL,
    )
