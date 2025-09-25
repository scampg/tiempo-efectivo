from sqlmodel import create_engine
from app.config import Settings

settings = Settings()
DATABASE_URL = settings.db_url

engine = create_engine(DATABASE_URL, echo=True)