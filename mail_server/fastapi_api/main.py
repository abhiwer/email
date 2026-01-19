from app.main import app
from app.core.config import load_config


if __name__ == "__main__":
    import uvicorn

    config = load_config()
    uvicorn.run("app.main:app", host="0.0.0.0", port=config.web_api_port, reload=False)
