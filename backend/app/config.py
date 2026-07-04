import os
import json
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict

SETTINGS_FILE = "settings.json"

def get_dynamic_settings() -> dict:
    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, "r") as f:
                return json.load(f)
        except Exception:
            pass
    return {}

def save_dynamic_settings(new_settings: dict):
    try:
        with open(SETTINGS_FILE, "w") as f:
            json.dump(new_settings, f, indent=4)
    except Exception:
        pass

class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    serper_api_key: Optional[str] = None
    openrouter_api_key: Optional[str] = None
    
    # Discord & Applicant details (can be configured via env or dynamically in Settings page)
    discord_bot_token: Optional[str] = None
    discord_channel_id: Optional[str] = None
    applicant_name: Optional[str] = "Applicant"
    applicant_email: Optional[str] = "applicant@example.com"
    
    host: str = "0.0.0.0"
    port: int = 8000
    environment: str = "development"

settings = Settings()
