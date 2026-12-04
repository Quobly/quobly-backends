from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class AdapterClientSettings(BaseSettings):
    server_address: str = "default-address"
    scoped_token: SecretStr

    model_config = SettingsConfigDict(
        env_prefix="ADAPTER_CLIENT_",
        env_file_encoding="utf-8",
        env_file=PROJECT_ROOT / ".env",
        extra="ignore",
    )


def get_adapter_client_settings() -> AdapterClientSettings:
    return AdapterClientSettings()
