"""Central settings. Reads a local .env file if present (python-dotenv); on Render/Railway/Docker
the platform's environment variables are used instead. Import this BEFORE anything reads os.environ."""
import os
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")  # never overrides real env vars
except ImportError:  # python-dotenv is optional
    pass


def _bool(name, default):
    return os.getenv(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


class Settings:
    port = int(os.getenv("PORT") or 8000)
    demo_mode = _bool("DEMO_MODE", False)          # feed simulated nodes so the dashboard is never empty
    demo_interval = float(os.getenv("DEMO_INTERVAL_SEC") or 0.5)
    auto_train = _bool("AUTO_TRAIN", True)         # train the model at startup if model.joblib is missing


settings = Settings()
