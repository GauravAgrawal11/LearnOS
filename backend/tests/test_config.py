from app.core.config import Settings


def test_config_defaults():
    settings = Settings()
    assert settings.HOST == "127.0.0.1", "Backend must bind to 127.0.0.1 only by default"
    assert "http://localhost:3000" in settings.CORS_ORIGINS
    assert settings.EMBEDDING_DIMENSION == 1024
    assert settings.GPU_VRAM_GB >= 1
    assert settings.LLM_PROVIDER in ["ollama", "openai", "gemini"]


def test_cors_origins_parsing():
    settings = Settings(CORS_ORIGINS=["http://localhost:3000", "http://127.0.0.1:3000"])
    assert "http://127.0.0.1:3000" in settings.CORS_ORIGINS

    settings_str = Settings(CORS_ORIGINS='["http://localhost:3000", "http://localhost:3001"]')  # type: ignore[arg-type]
    assert len(settings_str.CORS_ORIGINS) == 2
    assert "http://localhost:3001" in settings_str.CORS_ORIGINS
