from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    ai_engine_internal_token: str = "devmind-internal-service-token-change-me"
    llm_provider: str = "groq"
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    anthropic_api_key: str = ""
    gemini_api_key: str = ""
    ollama_base_url: str = "http://localhost:11434"
    sandbox_enabled: bool = True
    sandbox_timeout_seconds: int = 60
    sandbox_memory_limit: str = "512m"
    sandbox_cpu_limit: str = "1.0"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
