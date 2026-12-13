"""
Actualiza en el README la nota con la fecha y hora de la última
actualización de los gráficos (hora de Santiago de Chile).

Uso: python3 postprocess.py README.md
"""

import re
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

TZ = ZoneInfo("America/Santiago")
MONTHS = [
    "ene", "feb", "mar", "abr", "may", "jun",
    "jul", "ago", "sep", "oct", "nov", "dic",
]


def stamp_readme(path):
    now = datetime.now(TZ)
    hours = int(now.utcoffset().total_seconds() // 3600)
    note = (
        "<!-- UPDATED:START -->\n"
        "<p align=\"right\"><sub><i>Actualizado el "
        f"{now.day} {MONTHS[now.month - 1]} {now.year} a las "
        f"{now:%H:%M} GMT{hours:+d} (Santiago, Chile)</i></sub></p>\n"
        "<!-- UPDATED:END -->"
    )

    with open(path, encoding="utf-8") as file:
        readme = file.read()

    readme = re.sub(
        r"<!-- UPDATED:START -->.*?<!-- UPDATED:END -->",
        lambda _: note,
        readme,
        flags=re.S,
    )

    with open(path, "w", encoding="utf-8", newline="\n") as file:
        file.write(readme)


if __name__ == "__main__":
    stamp_readme(sys.argv[1])
