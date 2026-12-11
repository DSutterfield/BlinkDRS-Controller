"""Root-owned restricted SSH entry1.0.0,2026-12-10; isolated Python paths."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from verifier_gateway import main
main()
