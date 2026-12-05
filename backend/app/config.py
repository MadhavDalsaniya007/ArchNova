from pathlib import Path
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "mysql+pymysql://root:@127.0.0.1:3306/archnova"
    jwt_secret: str = "archnova-dev-secret-change-in-prod"
    jwt_algorithm: str = "HS256"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    anthropic_api_key: str = ""
    cache_dir: str = str(Path(__file__).resolve().parent / "ai" / "cache")

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
