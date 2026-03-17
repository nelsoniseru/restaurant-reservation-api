from pydantic_settings import BaseSettings
from typing import Optional

class Settings(BaseSettings):
    PROJECT_NAME: str = "Restaurant Reservation API"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"
    
    DATABASE_URL: str = "sqlite:///./restaurant.db"
    SECRET_KEY: str = "your-secret-key-here-change-in-production"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    
    # Restaurant settings
    RESTAURANT_NAME: str = "Gourmet Restaurant"
    OPENING_TIME: str = "11:00"
    CLOSING_TIME: str = "22:00"
    MAX_PARTY_SIZE: int = 20
    MIN_ADVANCE_HOURS: int = 1
    MAX_ADVANCE_DAYS: int = 30
    
    class Config:
        env_file = ".env"

settings = Settings()