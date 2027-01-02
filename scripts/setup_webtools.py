"""Installs ScrapeGraphAI and Agent-Reach for KOCHERLA, in an environment of their own (docs/actions.md, "Web pages").

  python scripts/setup_webtools.py            # install, or bring to the versions in requirements-webtools.txt
  python scripts/setup_webtools.py --remove   # delete that environment again

They need Python 3.12 or newer and git, about 500 MB of disk, and are not needed to run KOCHERLA. Their browsers are not
downloaded, and their reporting is switched off (backend/web/helpers.py).
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.web.helpers import folder, python  # noqa: E402


def newer_python() -> list[str]:
    for cmd in ([sys.executable], ["py", "-3.13"], ["py", "-3.12"], ["python3.13"], ["python3.12"]):
        try:
            r = subprocess.run([*cmd, "-c", "import sys, sysconfig; sys.exit(not (sys.version_info[:2] in ((3, 12), (3, 13)) and not sysconfig.get_config_var('Py_GIL_DISABLED')))"],
                               capture_output=True, timeout=20)
        except (OSError, subprocess.TimeoutExpired):
            continue
        if r.returncode == 0:
            return cmd
    sys.exit("Python 3.12 or 3.13 is needed. Install it from python.org, then run this again.")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--remove", action="store_true")
    place = folder()
    if ap.parse_args().remove:
        if python():  # only a folder that this script made
            shutil.rmtree(place)
        print("Removed.")
        return
    if python() is None:
        subprocess.run([*newer_python(), "-m", "venv", str(place)], check=True)
    env = {**os.environ, "PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD": "1", "DO_NOT_TRACK": "1", "PIP_DISABLE_PIP_VERSION_CHECK": "1"}
    subprocess.run([str(python()), "-m", "pip", "install", "--no-deps", "-r", str(ROOT / "requirements-webtools.txt")], check=True, env=env)
    subprocess.run([str(python()), "-m", "pip", "check"], check=True)
    print(f"Installed in {place}. Restart KOCHERLA.")


if __name__ == "__main__":
    main()
