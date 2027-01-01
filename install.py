"""Install from a trusted checkout into the standard Windows OpenClaw profile."""
import os
import shutil
import subprocess
import sys
import tempfile
import venv
from pathlib import Path

ROOT=Path(__file__).resolve().parent


def stage(target):
    if target.exists():
        raise FileExistsError("Existing skill preserved: "+str(target))
    target.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        folder=Path(tmp)/target.name
        folder.mkdir()
        for file in [*ROOT.glob("*.py"),ROOT/"SKILL.md",ROOT/"README.md"]:
            if not file.name.startswith("test_") and file.name!="install.py":
                shutil.copy2(file,folder)
        folder.rename(target)


def main():
    if os.name!="nt" or sys.maxsize<=2**32 or sys.version_info<(3,9):
        raise SystemExit("Requires Windows x64 and 64-bit Python 3.9+")
    cli=shutil.which("openclaw")
    if not cli:
        raise SystemExit("Install OpenClaw CLI first")
    help_text=subprocess.check_output([cli,"agent","--help"])
    for flag in (b"--session-key",b"--message-file",b"--json",b"--timeout",b"--agent"):
        if flag not in help_text:
            raise SystemExit("Unsupported CLI option "+flag.decode())
    target=Path.home()/".openclaw"/"skills"/"openclaw-xau-intelligence"
    if target.exists():
        raise SystemExit("Existing skill preserved. Move it aside before installing.")
    env=Path.home()/".openclaw-xau-intelligence"/"venv"
    venv.create(env,with_pip=True)
    python=str(env/"Scripts"/"python.exe")
    for command in (["-m","pip","install","--only-binary=:all:","MetaTrader5","tzdata"],
                    ["-c","import MetaTrader5"],["-m","unittest","discover"]):
        subprocess.run([python,*command],cwd=ROOT,check=True)
    stage(target)
    print("Installed",target,"using",python,"(paper only)")


if __name__=="__main__":
    main()
