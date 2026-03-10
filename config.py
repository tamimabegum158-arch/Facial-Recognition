"""Application configuration."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
# On Vercel, use /tmp (writable); project dir is read-only
VERCEL = os.environ.get("VERCEL") == "1"
WORK_DIR = Path("/tmp/face_attendance") if VERCEL else BASE_DIR

class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY") or "dev-secret-change-in-production"
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL") or f"sqlite:///{WORK_DIR / 'attendance.db'}"
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Face dataset storage
    FACE_DATASET_DIR = WORK_DIR / "face_dataset"
    FACE_ENCODINGS_DIR = WORK_DIR / "face_encodings"

    # Capture settings
    CAPTURE_IMAGES_COUNT = 1  # One face image per user for attendance
    FACE_MATCH_TOLERANCE = 0.5  # Lower = stricter (0.4–0.6 typical)
    MIN_FACE_CONFIDENCE = 0.6

    # Report export
    REPORTS_DIR = WORK_DIR / "reports"

    # Email (optional – leave empty to disable)
    MAIL_SERVER = os.environ.get("MAIL_SERVER", "")
    MAIL_PORT = int(os.environ.get("MAIL_PORT", 587))
    MAIL_USE_TLS = os.environ.get("MAIL_USE_TLS", "true").lower() in ("1", "true", "yes")
    MAIL_USERNAME = os.environ.get("MAIL_USERNAME", "")
    MAIL_PASSWORD = os.environ.get("MAIL_PASSWORD", "")
    MAIL_DEFAULT_SENDER = os.environ.get("MAIL_DEFAULT_SENDER") or os.environ.get("MAIL_USERNAME", "noreply@example.com")

    def __init__(self):
        try:
            for d in (self.FACE_DATASET_DIR, self.FACE_ENCODINGS_DIR, self.REPORTS_DIR):
                d.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
