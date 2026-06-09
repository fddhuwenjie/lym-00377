from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_URL: str = "sqlite:///./rss_reader.db"
    FEED_REFRESH_INTERVAL: int = 30
    MAX_RETRIES: int = 3
    REQUEST_TIMEOUT: int = 10
    USER_AGENT: str = "Mozilla/5.0 (compatible; RSSReader/1.0; +https://example.com)"

    class Config:
        env_file = ".env"


settings = Settings()
