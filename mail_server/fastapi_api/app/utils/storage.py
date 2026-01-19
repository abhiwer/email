from pathlib import Path

from app.core.config import BASE_DIR, AppConfig


def storage_root_path(config: AppConfig) -> Path:
    root = Path(config.storage_root)
    if root.is_absolute():
        return root
    return (BASE_DIR / root).resolve()
