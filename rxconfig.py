import reflex as rx
import os

class AppConfig(rx.Config):
    pass

# Get environment
environment = os.getenv("ENVIRONMENT", "development")

config = AppConfig(
    app_name="app",
    db_url=os.getenv("DATABASE_URL", "sqllite://reflex.db"),
    env=rx.Env.PROD if environment == "production" else rx.Env.DEV,
    # Frontend configuration
    frontend_port=3000,
    frontend_host="0.0.0.0",
    # Backend configuration
    backend_port=8000,
    backend_host="0.0.0.0",
    # API URL for frontend-backend comunication
    api_url="http://localhost:8000",
    deploy_url="http://localhost:3000",
    # Optional: disable tailwind if not needed
    tailwind=os.getenv("ENABLE_TAILWIND", "true").lower() == "true"
)