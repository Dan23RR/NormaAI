"""Write the locked English texts as plain files, one per article, for reading.

    python solver/export_texts.py

Reads ``texts/*.norma-lock.json`` (checking every SHA-256) and writes
``texts/en/<article>.txt``: "113.txt" for Article 113 of the AI Act,
"1744-4.txt" for Article 4 of Regulation (EU) 2026/1744. Each file starts with
the version, the URL and the SHA-256 of the text, then the text itself.
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from engine import PILOT, locked_texts  # noqa: E402


def main() -> int:
    out = PILOT / "texts" / "en"
    out.mkdir(parents=True, exist_ok=True)
    for key, entry in sorted(locked_texts("EN").items()):
        name = key.replace(":", "-")
        header = (
            f"# {entry['nome']}, {entry['articolo']}\n"
            f"# version {entry['versione']} ({entry['consolidato_al'] or 'as adopted'})\n"
            f"# {entry['url']}\n"
            f"# sha256 of the text below: {entry['sha256_testo']}\n"
            "# EUR-Lex/CELLAR text: not authentic, only the Official Journal is.\n\n"
        )
        (out / f"{name}.txt").write_text(header + entry["testo"] + "\n", encoding="utf-8")
    print(f"scritti {len(list(out.glob('*.txt')))} file in {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
