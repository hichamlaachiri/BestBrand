import os
import datetime
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / '.env')

BASE_DIR = Path(__file__).resolve().parent.parent

# GestCaisse Path Discovery (Env -> Dev Relative Path -> Production C:\)
GESTCAISSE_ENV = os.getenv("GESTCAISSE_DIR")
if GESTCAISSE_ENV and (Path(GESTCAISSE_ENV) / "SMARTBASE-2026").exists():
    APP_DIR = Path(GESTCAISSE_ENV)
elif (Path(r"C:\SMART gestcaisse") / "SMARTBASE-2026").exists():
    APP_DIR = Path(r"C:\SMART gestcaisse")
elif (BASE_DIR.parent / "SMART gestcaisse" / "SMARTBASE-2026").exists():
    APP_DIR = BASE_DIR.parent / "SMART gestcaisse"
elif Path(r"C:\SMART gestcaisse").exists():
    APP_DIR = Path(r"C:\SMART gestcaisse")
else:
    APP_DIR = BASE_DIR.parent / "SMART gestcaisse"

DATA_DIR = APP_DIR / "SMARTBASE-2026"
IMAGES_DIR = APP_DIR / "Images"
LOG_FILE = BASE_DIR / "@AutomationLog.txt"
CAISSE_LOG_FILE = BASE_DIR / "@CaisseDetectionLog.txt"
STATE_FILE = BASE_DIR / ".sync_state.json"

# Ensure image directory exists
try:
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
except Exception:
    pass

# Web API Settings (WooCommerce REST API)
WEB_API_URL = os.getenv("WEB_API_URL", "https://yourwebsite.com/wp-json/wc/v3").rstrip("/")
API_KEY = os.getenv("API_KEY", "").strip()
API_SECRET = os.getenv("API_SECRET", "").strip()
WP_USER = os.getenv("WP_USER", "").strip()
WP_APP_PASSWORD = os.getenv("WP_APP_PASSWORD", "").strip()
SYNC_INTERVAL_SECONDS = int(os.getenv("SYNC_INTERVAL_SECONDS", "30"))
ENABLE_AUTO_IMAGE_UPLOAD = os.getenv("ENABLE_AUTO_IMAGE_UPLOAD", "true").lower() in ("true", "1", "yes")

# SerpApi / Serper / ScraperAPI Keys (loaded from .env)
SERPAPI_API_KEY = os.getenv("SERPAPI_API_KEY", "").strip()
SERPAPI_API_KEY_BACKUP = os.getenv("SERPAPI_API_KEY_BACKUP", "").strip()
SERPER_API_KEY = os.getenv("SERPER_API_KEY", "").strip()
SCRAPERAPI_KEY = os.getenv("SCRAPERAPI_KEY", "").strip()

# Google Gemini AI Vision & Metadata API
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
REMOVE_BG_API_KEY = os.getenv("REMOVE_BG_API_KEY", "").strip()

# Performance Tuning (Low-Resource Mode for older POS hardware)
LOW_RESOURCE_MODE = os.getenv("LOW_RESOURCE_MODE", "true").lower() in ("true", "1", "yes")

# Auto-lower process priority on Windows so GestCaisse always has 100% CPU priority
if LOW_RESOURCE_MODE:
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetCurrentProcess()
        # 0x00004000 = BELOW_NORMAL_PRIORITY_CLASS
        kernel32.SetPriorityClass(handle, 0x00004000)
    except Exception:
        pass

def log(msg: str):
    """Prints formatted message and appends to @AutomationLog.txt."""
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    formatted = f"[{timestamp}] {msg}"
    try:
        print(formatted)
    except UnicodeEncodeError:
        try:
            print(formatted.encode("ascii", "replace").decode("ascii"))
        except Exception:
            pass
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(formatted + "\n")
    except Exception:
        pass



def log_caisse(msg: str):
    """Prints formatted message and appends to @CaisseDetectionLog.txt specifically for Smart Caisse events."""
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    formatted = f"[{timestamp}] {msg}"
    try:
        print(formatted)
    except UnicodeEncodeError:
        try:
            print(formatted.encode("ascii", "replace").decode("ascii"))
        except Exception:
            pass
    try:
        with open(CAISSE_LOG_FILE, "a", encoding="utf-8") as f:
            f.write(formatted + "\n")
    except Exception:
        pass
