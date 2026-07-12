from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_URL: str = "mysql+pymysql://arcede:arcede_secret@mysql:3306/arcede"
    SECRET_KEY: str = "change-me-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30
    CONNECT_TOKEN_EXPIRE_SECONDS: int = 60

    HEADSCALE_URL: str = "http://localhost:8080"
    HEADSCALE_API_KEY: str = ""

    class Config:
        env_file = ".env"


settings = Settings()
