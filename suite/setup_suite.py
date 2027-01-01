"""One local install. Never overwrite existing skills or remove user data."""
import os
import shutil
import subprocess
import sys
import tempfile
import venv
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SOURCES = {"openclaw-btc-mt5": HERE/"btc", "openclaw-xau-intelligence": ROOT,
           "xau-news": ROOT/"xau-news"}
APP = ".openclaw-intelligence"


def files(src):
    for f in sorted(src.iterdir()):
        if (f.is_file() and not f.name.startswith("test_") and
                f.name not in ("install.py", "install_news.py") and
                (f.suffix in (".py", ".mq5", ".mqh", ".tsv", ".example")
                 or f.name in ("README.md", "SKILL.md"))):
            yield f


def install(home, offline=False):
    app = home/APP
    skills = home/".openclaw"/"skills"
    pending = {}
    if app.exists():
        raise FileExistsError(f"Existing installation preserved. See upgrade instructions: {app}")
    for name, src in SOURCES.items():
        target = skills/name
        if target.exists():
            for f in files(src):
                old = target/f.name
                if not old.is_file() or old.read_bytes().replace(b'\r\n', b'\n') != f.read_bytes().replace(b'\r\n', b'\n'):
                    raise FileExistsError(f"Different skill preserved: {target}. See upgrade instructions.")
        else:
            pending[name] = src
    skills.mkdir(parents=True, exist_ok=True)
    app.mkdir()
    created = []
    try:
        if not offline:
            venv.create(app/"venv", with_pip=True)
            py = app/"venv"/"Scripts"/"python.exe"
            subprocess.run([str(py), "-m", "pip", "install", "--only-binary=:all:",
                            "MetaTrader5", "tzdata"], check=True)
            subprocess.run([str(py), "-c", "import MetaTrader5,tzdata"], check=True)
        with tempfile.TemporaryDirectory(dir=skills) as tmp:
            for name, src in pending.items():
                folder = Path(tmp)/name
                folder.mkdir()
                for f in files(src):
                    shutil.copy2(f, folder)
            for f in ("Start.cmd", "server.py", "diagnostics.py", "index.html", "README.md"):
                shutil.copy2(HERE/f, app)
            for name in pending:
                (Path(tmp)/name).rename(skills/name)
                created.append(skills/name)
    except BaseException:
        for folder in created:
            shutil.rmtree(folder)
        shutil.rmtree(app)
        raise
    print("Installed:", app)
    return app


if __name__ == "__main__":
    if sys.argv[1:] == ["--check"]:
        for src in [*SOURCES.values(), HERE]:
            subprocess.run([sys.executable, "-m", "unittest", "discover"], cwd=src, check=True)
        print("All offline checks passed")
    else:
        if sys.argv[1:] or os.name != "nt" or sys.maxsize <= 2**32 or sys.version_info < (3, 9):
            sys.exit("Use Windows and 64-bit Python 3.9+ or run --check")
        if not shutil.which("openclaw"):
            sys.exit("OpenClaw CLI missing from PATH. Install OpenClaw first.")
        install(Path.home())
