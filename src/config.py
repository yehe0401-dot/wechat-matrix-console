from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BASE_DIR / ".env"
DATA_DIR = BASE_DIR / "data"
PREVIEW_DIR = DATA_DIR / "previews"
ASSETS_DIR = BASE_DIR / "assets"
STATIC_DIR = BASE_DIR / "static"
DB_PATH = DATA_DIR / "console.db"
DEFAULT_COVER_PATH = ASSETS_DIR / "default_cover.jpg"

for _d in (DATA_DIR, PREVIEW_DIR, ASSETS_DIR, STATIC_DIR):
    _d.mkdir(parents=True, exist_ok=True)

PLATFORM_POOLS = ["知乎", "小红书", "抖音", "微博", "头条百度新浪"]


def reload_env() -> None:
    load_dotenv(ENV_PATH, override=True)


reload_env()


def get_gemini_api_key() -> str:
    reload_env()
    return os.getenv("GEMINI_API_KEY", "").strip()


def get_gemini_model() -> str:
    reload_env()
    return os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"


def get_writer_engine() -> str:
    reload_env()
    val = os.getenv("WRITER_ENGINE", "agy").strip().lower()
    return val if val in ("agy", "gemini", "local") else "agy"


def get_agy_model() -> str:
    reload_env()
    return os.getenv("AGY_MODEL", "").strip()


def get_agy_path() -> str:
    import shutil
    found = shutil.which("agy")
    if found:
        return found
    local_app = os.getenv("LOCALAPPDATA", "")
    if local_app:
        candidate = Path(local_app) / "agy" / "bin" / "agy.exe"
        if candidate.exists():
            return str(candidate)
    return ""


def is_dry_run() -> bool:
    reload_env()
    return os.getenv("DRY_RUN", "true").strip().lower() in ("1", "true", "yes", "on")


def set_env_key(key: str, value: str) -> None:
    lines = ENV_PATH.read_text(encoding="utf-8").splitlines() if ENV_PATH.exists() else []
    updated = False
    out: list[str] = []
    for line in lines:
        s = line.strip()
        if not s.startswith("#") and "=" in s and s.split("=", 1)[0].strip() == key:
            out.append(f"{key}={value}")
            updated = True
        else:
            out.append(line)
    if not updated:
        out.append(f"{key}={value}")
    ENV_PATH.write_text("\n".join(out) + "\n", encoding="utf-8")
    reload_env()


def get_wechat_api_base() -> str:
    reload_env()
    return os.getenv("WECHAT_API_BASE", "https://api.weixin.qq.com").strip().rstrip("/") or "https://api.weixin.qq.com"


def get_hot_api_base() -> str:
    reload_env()
    return os.getenv("HOT_API_BASE", "").strip().rstrip("/")


def is_scheduler_enabled() -> bool:
    reload_env()
    return os.getenv("ENABLE_SCHEDULER", "false").strip().lower() in ("1", "true", "yes", "on")


def get_fetch_cron_hours() -> str:
    reload_env()
    return os.getenv("FETCH_CRON_HOURS", "0,2,4,6,8,10,12,14,16,18,20,22").strip() or "0,2,4,6,8,10,12,14,16,18,20,22"


def get_host_port() -> tuple[str, int]:
    reload_env()
    default_host = "0.0.0.0" if (os.getenv("K_SERVICE") or os.getenv("PORT")) else "0.0.0.0"
    host = os.getenv("HOST", default_host).strip() or default_host
    try:
        port = int(os.getenv("PORT", "8080" if os.getenv("K_SERVICE") else "8000").strip())
    except ValueError:
        port = 8080 if os.getenv("K_SERVICE") else 8000
    return host, port
