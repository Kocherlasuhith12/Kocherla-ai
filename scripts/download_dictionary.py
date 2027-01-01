"""Download and install the offline English dictionary (about 17 MB to download, 43 MB installed).

Usage:  python scripts/download_dictionary.py            download, verify (SHA-256) and build
        python scripts/download_dictionary.py --status   show what is installed
        python scripts/download_dictionary.py --word serendipity   look a word up (after installing)

Sources: Open English WordNet 2024 (CC BY 4.0) and dwyl/english-words (Unlicense); see THIRD_PARTY_NOTICES.md.
Requires internet only while downloading. The database goes to <data_dir>/dictionary/english.sqlite.
Restart KOCHERLA afterwards so the voice commands see it.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.config import get_settings  # noqa: E402
from backend.dictionary import Dictionary  # noqa: E402
from backend.dictionary.build import db_path, install  # noqa: E402


def main(argv: list[str]) -> int:
    data_dir = get_settings().data_dir
    d = Dictionary(db_path(data_dir))
    if argv[:1] == ["--status"]:
        print(json.dumps(d.info(), indent=2))
        return 0
    if argv[:1] == ["--word"] and len(argv) > 1:
        if not d.available():
            print("Not installed yet: run this script without arguments first.")
            return 1
        print(json.dumps(d.lookup(" ".join(argv[1:])), indent=2, ensure_ascii=False))
        return 0
    if argv:
        print(__doc__)
        return 2
    stats = install(data_dir)
    print(json.dumps(stats, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
