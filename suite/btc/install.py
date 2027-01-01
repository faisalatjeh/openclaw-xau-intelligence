"""Local install with the OpenClaw CLI. No network bootstrap, bot start or settings changes."""
from pathlib import Path
import argparse
import importlib.util
import shutil
import subprocess
import sys

if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true",help="Check dependencies and run offline tests without installing")
    args=parser.parse_args()
    if sys.version_info<(3,9):
        parser.error("Python 3.9+ required")
    root=Path(__file__).resolve().parent
    cli=shutil.which("openclaw")
    print("OpenClaw CLI",cli or "missing",flush=True)
    print("MetaTrader5 Python", "available" if importlib.util.find_spec("MetaTrader5") else "missing (offline only)",flush=True)
    if not cli and not args.check:
        sys.exit("OpenClaw CLI tidak ditemukan di PATH.")
    subprocess.run([sys.executable,"-m","unittest","-v"],cwd=root,check=True)
    if args.check:
        sys.exit(0)
    subprocess.run([cli,"skills","install",".","--as","openclaw-btc-mt5"],cwd=root,check=True)
    subprocess.run([cli,"skills","info","openclaw-btc-mt5"],cwd=root,check=True)
