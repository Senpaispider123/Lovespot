"""Local launcher for simple KEY=value files."""
import os
import runpy
from pathlib import Path

if __name__ == "__main__":
    for line in Path(".env").read_text(encoding="utf-8-sig").splitlines():
        if line.strip() and not line.lstrip().startswith("#"):
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())
    runpy.run_module("bot", run_name="__main__")
