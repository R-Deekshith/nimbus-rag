from api.main import create_app
from config.settings import Settings

settings = Settings.from_env()
app = create_app(settings)

__all__ = ["app"]


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        app,
        host=settings.app_host,
        port=settings.app_port,
        log_level=settings.log_level.lower(),
    )
