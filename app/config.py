import os
from dotenv import load_dotenv
from pydantic_settings import BaseSettings
from urllib.parse import quote_plus

class Settings(BaseSettings):
    # Database Configuration
    db_user: str
    db_password: str
    db_host: str
    db_name: str
    db_port: str = "3306"

    # App configuration
    environment: str = "development"
    database_url: str = ""
    enable_tailwind: str = "false"

    @property
    def db_url(self) -> str:
        escaped_password = quote_plus(self.db_password)
        return f"mysql+pymysql://{self.db_user}:{escaped_password}@{self.db_host}:{self.db_port}/{self.db_name}"
    
    class Config:
        env_file = ".env"
        case_sensitive = False

# Load environment variables
load_dotenv()

settings = Settings()