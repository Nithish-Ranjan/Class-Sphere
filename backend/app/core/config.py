"""Application settings loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed runtime configuration for Class Sphere API."""

    APP_NAME: str = "Class Sphere API"
    ENVIRONMENT: str = "development"
    DEBUG: bool = False

    DATABASE_URL: str

    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 480

    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173"

    UPLOAD_DIR: str = "uploads/timetables"
    EXTRACTION_TEMP_DIR: str = "uploads/extraction_jobs"
    MAX_UPLOAD_SIZE_MB: int = 10

    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"
    GEMINI_FALLBACK_MODEL: str = "gemini-3.1-flash-lite"
    GEMINI_TIMEOUT_SECONDS: int = 90

    # Local CPU Face Detection (YOLOv8) & Recognition (ArcFace ONNX)
    YOLO_FACE_MODEL_PATH: str = "models/detection/yolov8n_100e.pt"
    ARCFACE_ONNX_MODEL_PATH: str = "models/recognition/w600k_r50.onnx"
    BIOMETRIC_STORAGE_DIR: str = "uploads/biometrics"
    FACE_PREPROCESSING_VERSION: str = "yolo_bbox_square_pad_v1"
    FACE_DETECTION_CONFIDENCE: float = 0.25
    FACE_ENROLLMENT_CONFIDENCE: float = 0.45
    FACE_MIN_SIZE_PX: int = 16
    FACE_ENROLLMENT_MIN_SIZE_PX: int = 60
    FACE_BLUR_MIN_LAPLACIAN: float = 35.0
    FACE_CLASSROOM_BLUR_MIN_LAPLACIAN: float = 14.0
    FACE_MIN_BRIGHTNESS: float = 24.0
    FACE_MAX_BRIGHTNESS: float = 240.0
    FACE_SELFIE_MATCH_THRESHOLD: float = 0.42
    FACE_CLASSROOM_MATCH_THRESHOLD: float = 0.42
    FACE_UNCERTAIN_FLOOR_SIMILARITY: float = 0.28
    FACE_CALIBRATED_CONFIDENCE_THRESHOLD: float = 0.85
    FACE_AMBIGUITY_MARGIN: float = 0.05

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    def resolve_backend_path(self, raw_path: str) -> Path:
        """Resolve a path relative to the backend root directory."""
        path = Path(raw_path)
        if not path.is_absolute():
            backend_root = Path(__file__).resolve().parents[2]
            path = backend_root / path
        return path

    @property
    def yolo_model_path(self) -> Path:
        """Resolved path to the permitted YOLOv8 face detection checkpoint."""
        return self.resolve_backend_path(self.YOLO_FACE_MODEL_PATH)

    @property
    def arcface_model_path(self) -> Path:
        """Resolved path to the permitted ArcFace w600k_r50.onnx file."""
        return self.resolve_backend_path(self.ARCFACE_ONNX_MODEL_PATH)

    @property
    def biometric_storage_path(self) -> Path:
        """Resolved directory for student/attendance face photos (private backend storage)."""
        path = self.resolve_backend_path(self.BIOMETRIC_STORAGE_DIR)
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def cors_origins_list(self) -> List[str]:
        """Return configured CORS origins as a cleaned list."""
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def max_upload_size_bytes(self) -> int:
        """Maximum allowed upload file size in bytes."""
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    @property
    def upload_path(self) -> Path:
        """Resolved path for timetable file storage."""
        path = Path(self.UPLOAD_DIR)
        if not path.is_absolute():
            backend_root = Path(__file__).resolve().parents[2]
            path = backend_root / path
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def extraction_temp_path(self) -> Path:
        """Resolved temporary path for active background extraction jobs."""
        path = Path(self.EXTRACTION_TEMP_DIR)
        if not path.is_absolute():
            backend_root = Path(__file__).resolve().parents[2]
            path = backend_root / path
        path.mkdir(parents=True, exist_ok=True)
        return path


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
