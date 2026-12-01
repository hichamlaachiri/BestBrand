import os, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tools.rebuild_canonical_maps import main as rebuild_maps

if __name__ == "__main__":
    rebuild_maps()
