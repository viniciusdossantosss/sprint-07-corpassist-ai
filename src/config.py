"""Gerenciamento centralizado de configurações da aplicação CorpAssist AI."""

from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Parâmetros de configuração carregados via variáveis de ambiente ou arquivo .env."""

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Metadados da aplicação
    app_name: str = "CorpAssist AI"
    app_version: str = "1.0.0"
    company_name: str = "NexusTech Soluções Corporativas Ltda."

    # Integração com serviço de IA (Ação 1)
    ai_provider: str = "gemini"  # gemini | openai | bedrock | local_fallback
    gemini_model: str = "gemini-2.5-flash"
    gemini_api_key: str = ""
    gemini_api_base: str = "https://generativelanguage.googleapis.com/v1beta"

    openai_model: str = "gpt-4o-mini"
    openai_api_key: str = ""
    openai_api_base: str = "https://api.openai.com/v1"

    aws_region: str = "us-east-1"
    bedrock_model_id: str = "amazon.nova-micro-v1:0"

    # Parâmetros de inferência e resiliência
    ai_temperature: float = 0.2
    ai_top_p: float = 0.85
    ai_max_output_tokens: int = 700
    ai_timeout_seconds: float = 20.0
    ai_max_retries: int = 3
    ai_retry_base_delay: float = 0.5

    # Autorização HTTP e proteção da API
    app_api_key: str = "corpassist-dev-key-2026"
    app_bearer_token: str = "corpassist-bearer-token-2026"
    require_auth: bool = True
    rate_limit_per_minute: int = 60

    # Automação / Workflow (Ação 3)
    automation_webhook_url: str = ""
    escalation_confidence_threshold: float = 0.35

    # Caminhos de dados e observabilidade
    data_raw_dir: str = "data/raw"
    data_processed_dir: str = "data/processed"
    database_path: str = "data/corp_assist.db"
    logs_dir: str = "logs"

    @property
    def raw_dir_path(self) -> Path:
        path = Path(self.data_raw_dir)
        return path if path.is_absolute() else BASE_DIR / path

    @property
    def processed_dir_path(self) -> Path:
        path = Path(self.data_processed_dir)
        return path if path.is_absolute() else BASE_DIR / path

    @property
    def db_file_path(self) -> Path:
        path = Path(self.database_path)
        return path if path.is_absolute() else BASE_DIR / path

    @property
    def logs_dir_path(self) -> Path:
        path = Path(self.logs_dir)
        return path if path.is_absolute() else BASE_DIR / path


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Retorna instância singleton das configurações."""
    return Settings()
