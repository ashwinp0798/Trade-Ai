#!/usr/bin/env python3
"""Build standalone skill bundles from canonical scripts/ (no dependencies)."""
import argparse
from pathlib import Path
import shutil
import zipfile

ROOT = Path(__file__).resolve().parents[1]
MODULES = {"india-scanner": "scan.py", "india-news": "news.py",
           "india-options": "options.py", "india-plan": "plan.py",
           "india-timemachine": "timemachine.py"}


def sync():
    for name, filename in MODULES.items():
        target = ROOT / "skills" / name / "scripts"
        target.mkdir(exist_ok=True)
        for folder in ("india-common", name):
            shutil.copytree(ROOT / "scripts" / folder, target / folder,
                            dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        assert (target / name / filename).is_file()
        shutil.copyfile(ROOT / "LICENSE", ROOT / "skills" / name / "LICENSE")


def zips(out):
    out.mkdir(parents=True, exist_ok=True)
    for name in MODULES:
        folder = ROOT / "skills" / name
        with zipfile.ZipFile(out / (name + ".zip"), "w", zipfile.ZIP_DEFLATED) as z:
            for path in sorted(folder.rglob("*")):
                if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc":
                    z.write(path, path.relative_to(folder.parent).as_posix())


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--zip-dir", type=Path)
    a = p.parse_args()
    sync()
    if a.zip_dir:
        zips(a.zip_dir)
