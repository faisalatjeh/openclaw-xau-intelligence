"""Install the independent research skill without modifying other skills."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def main():
    source=Path(__file__).resolve().parent
    target=Path.home()/".openclaw"/"skills"/"xau-news"
    if target.exists():
        raise SystemExit("Existing xau-news preserved")
    subprocess.run([sys.executable,"-m","unittest","test_news","test_labor","test_history","test_inflation","test_fed","test_monitor","test_panel"],cwd=source,check=True)
    target.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        folder=Path(tmp)/target.name
        folder.mkdir()
        for name in ("SKILL.md","README.md","news.py","labor.py","NewsWire.mq5",
                     "panel.py","monitor.py","sources.py","fed.py","dots.tsv","december2024.example","inflation.py","inflation.tsv","energy.tsv","history.py","nfp.tsv","previews.tsv"):
            shutil.copy2(source/name,folder)
        folder.rename(target)
    print(target)


if __name__=="__main__":
    main()
