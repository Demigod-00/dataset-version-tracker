import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    app_name: str = os.getenv("APP_NAME", "Dataset Version Tracker")
    app_version: str = os.getenv("APP_VERSION", "1.0.0")
    storage_path: str = os.getenv("STORAGE_PATH", "storage")
    max_file_size_mb: int = int(os.getenv("MAX_FILE_SIZE_MB", "25"))
    allowed_extensions: tuple[str, ...] = tuple(
        ext.strip().lower()
        for ext in os.getenv("ALLOWED_EXTENSIONS", ".csv,.json,.txt").split(",")
        if ext.strip()
    )


settings = Settings()
