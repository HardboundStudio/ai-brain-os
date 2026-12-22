#!/usr/bin/env python3
"""Make your own working folder from the template.

    python tools/new_folder.py ../my-brain

It copies the template and the tools. It refuses a folder that already has files in it, so it
cannot overwrite anything.
"""
import argparse
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def make(target):
    target = Path(target).expanduser().resolve()
    if target.exists() and (not target.is_dir() or any(target.iterdir())):
        raise FileExistsError("%s already exists and is not an empty folder" % target)
    skip = shutil.ignore_patterns("__pycache__", "new_folder.py")
    shutil.copytree(REPO / "template", target, dirs_exist_ok=True, ignore=skip)
    shutil.copytree(REPO / "tools", target / "tools", ignore=skip)
    shutil.copy(REPO / ".gitignore", target / ".gitignore")
    return target


def main(argv=None):
    parser = argparse.ArgumentParser(description="Make a working folder from the template.")
    parser.add_argument("target")
    a = parser.parse_args(argv)
    try:
        print("made %s" % make(a.target))
    except FileExistsError as error:
        print("REFUSED: %s" % error, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
