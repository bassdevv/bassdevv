
"""
Genera gráficos SVG en español a partir de la actividad de GitHub.

Archivos generados:
- metrics/habits.svg: commits por hora y día de la semana.
- metrics/recent-langs.svg: lenguajes utilizados en commits recientes.
"""

import json
import os
import urllib.error
import urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo


# Configuración
USER = os.environ.get("GH_USER", "bassdevv")
TOKEN = os.environ["GH_TOKEN"]
DAYS = int(os.environ.get("DAYS", "30"))
TZ = ZoneInfo(os.environ.get("TZ_NAME", "America/Santiago"))
OUT_DIR = os.environ.get("OUT_DIR", "metrics")
MAX_DETAILS = 150

# Dimensiones y colores de los gráficos.
W = 480
TITLE = "#58a6ff"
MUTED = "#8b949e"
BAR = "#40c463"
FONT = "-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif"

# Extensiones agrupadas por lenguaje.
EXT = {
    "JavaScript": ["js", "jsx", "mjs", "cjs"],
    "TypeScript": ["ts", "tsx"],
    "Python": ["py"],
    "PHP": ["php"],
    "Java": ["java"],
    "Kotlin": ["kt", "kts"],
    "Swift": ["swift"],
    "Go": ["go"],
    "Rust": ["rs"],
    "Ruby": ["rb"],
    "C#": ["cs"],
    "C": ["c", "h"],
    "C++": ["cpp", "cc", "cxx", "hpp", "hh", "hxx"],
    "Dart": ["dart"],
    "HTML": ["html", "htm"],
    "CSS": ["css", "less"],
    "SCSS": ["scss", "sass"],
    "Vue": ["vue"],
    "Svelte": ["svelte"],
    "SQL": ["sql"],
    "Prisma": ["prisma"],
    "Shell": ["sh", "bash", "zsh"],
    "PowerShell": ["ps1", "psm1"],
    "Batch": ["bat", "cmd"],
    "Perl": ["pl"],
    "Lua": ["lua"],
    "R": ["r"],
    "Elixir": ["ex", "exs"],
    "JSON": ["json", "jsonc", "json5"],
    "YAML": ["yaml", "yml"],
    "TOML": ["toml"],
    "XML": ["xml"],
    "INI": ["ini"],
    "Dotenv": ["env"],
    "Properties": ["properties"],
    "Markdown": ["md"],
    "MDX": ["mdx"],
    "reStructuredText": ["rst"],
    "Text": ["txt"],
}

# Colores asociados a cada lenguaje.
COLORS = {
    "JavaScript": "#f1e05a",
    "TypeScript": "#3178c6",
    "Python": "#3572A5",
    "PHP": "#4F5D95",
    "Java": "#b07219",
    "Kotlin": "#A97BFF",
    "Swift": "#F05138",
    "Go": "#00ADD8",
    "Rust": "#DEA584",
    "Ruby": "#701516",
    "C#": "#178600",
    "C": "#555555",
    "C++": "#f34b7d",
    "Dart": "#00B4AB",
    "HTML": "#e34c26",
    "CSS": "#563d7c",
    "SCSS": "#c6538c",
    "Vue": "#41b883",
    "Svelte": "#ff3e00",
    "SQL": "#e38c00",
    "Prisma": "#2D3748",
    "Shell": "#89e051",
    "PowerShell": "#012456",
    "Batch": "#C1F12E",
    "Perl": "#0298c3",
    "Lua": "#000080",
    "R": "#198CE7",
    "Elixir": "#6e4a7e",
    "JSON": "#292929",
    "YAML": "#cb171e",
    "TOML": "#9c4221",
    "XML": "#0060ac",
    "INI": "#8b949e",
    "Dotenv": "#ecd53f",
    "Properties": "#8b949e",
    "Markdown": "#083fa1",
    "MDX": "#fcb32c",
    "reStructuredText": "#141414",
    "Text": "#8b949e",
}


def api(path):
    """Realiza una petición autenticada a la API de GitHub."""
    url = path if path.startswith("http") else f"https://api.github.com{path}"
    req = urllib.request.Request(url, headers={
        "Authorization": f"Bearer {TOKEN}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "profile-metrics",
    })

    with urllib.request.urlopen(req) as r:
        return json.load(r)


def paged(path):
    """Recorre todas las páginas de resultados de un endpoint."""
    page = 1

    while True:
        sep = "&" if "?" in path else "?"
        items = api(f"{path}{sep}per_page=100&page={page}")

        if not items:
            return

        yield from items

        if len(items) < 100:
            return

        page += 1


def esc(s):
    """Escapa caracteres especiales para mostrarlos correctamente en SVG."""
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


class Svg:
    """Construye gráficos SVG mediante textos, barras y formas."""

    def __init__(self):
        """Inicializa el contenido y la posición vertical del gráfico."""
        self.parts, self.y = [], 20

    def heading(self, text):
        """Añade un título centrado."""
        self.parts.append(
            f'<text x="{W/2}" y="{self.y}" fill="{TITLE}" font-size="14" text-anchor="middle">{esc(text)}</text>'
        )
        self.y += 26

    def text(self, x, y, s, size=10, anchor="middle"):
        """Añade texto con posición y alineación personalizadas."""
        self.parts.append(
            f'<text x="{x:.1f}" y="{y:.1f}" fill="{MUTED}" font-size="{size}" text-anchor="{anchor}">{esc(str(s))}</text>'
        )

    def columns(self, values, labels, chart_h, bar_w=None):
        """Genera un gráfico de columnas con valores y etiquetas."""
        vmax = max(values) or 1
        cw = (W - 20) / len(values)
        bw = bar_w or cw - 8

        for i, (v, label) in enumerate(zip(values, labels)):
            cx = 10 + i * cw + cw / 2
            bh = round(v / vmax * chart_h)

            if v:
                self.parts.append(
                    f'<rect x="{cx - bw/2:.1f}" y="{self.y + chart_h - bh}" width="{bw:.1f}" height="{max(bh, 2)}" rx="3" fill="{BAR}"/>'
                )
                self.text(cx, self.y + chart_h - bh - 3, v, 9)

            self.text(cx, self.y + chart_h + 12, label, 9 if len(values) > 7 else 10)

        self.y += chart_h + 34

    def bars(self, counter, limit=6):
        """Genera barras horizontales con las categorías más frecuentes."""
        top = counter.most_common(limit)
        total = sum(counter.values()) or 1

        if not top:
            self.text(W / 2, self.y + 10, "Sin datos", 11)
            self.y += 20

        for name, v in top:
            pct = v / total

            self.text(110, self.y + 9, name, 11, "end")
            self.parts.append(
                f'<rect x="120" y="{self.y}" width="300" height="10" rx="5" fill="{MUTED}" fill-opacity="0.2"/>'
            )
            self.parts.append(
                f'<rect x="120" y="{self.y}" width="{max(300 * pct, 4):.1f}" height="10" rx="5" fill="{COLORS.get(name, BAR)}"/>'
            )
            self.text(430, self.y + 9, f"{pct:.0%}", 10, "start")

            self.y += 18

    def save(self, name, footer=None):
        """Genera el SVG y lo guarda en el directorio de salida."""
        if footer:
            self.y += 6
            self.text(W / 2, self.y + 8, footer, 10)
            self.y += 8

        h = self.y + 10
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h}" viewBox="0 0 {W} {h}" font-family="{FONT}">\n'
            + "\n".join(self.parts)
            + "\n</svg>\n"
        )

        os.makedirs(OUT_DIR, exist_ok=True)

        with open(os.path.join(OUT_DIR, name), "w", encoding="utf-8") as f:
            f.write(svg)


def langs_card(counter, header, subtitle, name):
    """Genera una tarjeta SVG con la distribución de lenguajes."""
    blue, font = "#0366d6", FONT
    items = counter.most_common()
    total = sum(counter.values()) or 1
    rows = (len(items) + 1) // 2

    p = [
        f'<text x="{W/2}" y="24" fill="{blue}" font-size="14" text-anchor="middle">{esc(subtitle)}</text>',
        '<clipPath id="bar"><rect x="8" y="34" width="464" height="8" rx="4"/></clipPath>'
    ]

    x = 8

    for lang, v in items:
        w = 464 * v / total
        p.append(
            f'<rect clip-path="url(#bar)" x="{x:.2f}" y="34" width="{w + 0.5:.2f}" height="8" fill="{COLORS.get(lang, BAR)}"/>'
        )
        x += w

    for i, (lang, v) in enumerate(items):
        col, row = divmod(i, rows)
        bx, y = 8 + col * 236, 62 + row * 21

        p.append(
            f'<circle cx="{bx + 8}" cy="{y - 4}" r="4" fill="{COLORS.get(lang, BAR)}"/>'
        )
        p.append(
            f'<text x="{bx + 22}" y="{y}" fill="{MUTED}" font-size="14">{esc(lang)}</text>'
        )
        p.append(
            f'<text x="{bx + 226}" y="{y}" fill="{MUTED}" font-size="10" text-anchor="end">{100 * v / total:.2f}%</text>'
        )

    h = 58 + rows * 21

    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h}" viewBox="0 0 {W} {h}" font-family="{font}">\n'
        + "\n".join(p)
        + "\n</svg>\n"
    )

    os.makedirs(OUT_DIR, exist_ok=True)

    with open(os.path.join(OUT_DIR, name), "w", encoding="utf-8") as f:
        f.write(svg)


def own_repos():
    """Obtiene los repositorios accesibles que no son forks."""
    return [
        r for r in paged("/user/repos?affiliation=owner,collaborator,organization_member")
        if not r.get("fork")
    ]


def recent_commits(repos):
    """Obtiene los commits del usuario dentro del periodo configurado."""
    since = (
        datetime.now(timezone.utc) - timedelta(days=DAYS)
    ).strftime("%Y-%m-%dT%H:%M:%SZ")

    commits = []

    for repo in repos:
        if repo.get("pushed_at", "") < since:
            continue

        try:
            for c in paged(
                f"/repos/{repo['full_name']}/commits?author={USER}&since={since}"
            ):
                commits.append((
                    repo["full_name"],
                    c["sha"],
                    c["commit"]["author"]["date"]
                ))

        except urllib.error.HTTPError:
            continue

    return commits


def recent_languages(commits):
    """Calcula los lenguajes utilizados en los commits más recientes."""
    langs = Counter()

    # Convierte las extensiones en un índice para buscar el lenguaje.
    extensions = {
        ext: lang
        for lang, exts in EXT.items()
        for ext in exts
    }

    for repo, sha, _ in sorted(
        commits, key=lambda c: c[2], reverse=True
    )[:MAX_DETAILS]:

        try:
            files = api(f"/repos/{repo}/commits/{sha}").get("files", [])

        except urllib.error.HTTPError:
            continue

        for f in files:
            name = f["filename"]
            ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
            lang = extensions.get(ext)

            if lang:
                langs[lang] += f.get("changes", 0) or 1

    return langs


def main():
    """Obtiene la actividad de GitHub y genera los dos gráficos SVG."""
    repos = own_repos()
    commits = recent_commits(repos)

    hours, days = Counter(), Counter()

    for _, _, date in commits:
        t = datetime.fromisoformat(
            date.replace("Z", "+00:00")
        ).astimezone(TZ)

        hours[t.hour] += 1
        days[t.weekday()] += 1

    # Gráfico de actividad por hora y día.
    s = Svg()
    s.heading(f"Commits por hora del día (últimos {DAYS} días)")
    s.columns(
        [hours[h] for h in range(24)],
        [f"{h:02d}" for h in range(24)],
        60
    )

    s.heading("Commits por día de la semana")
    s.columns(
        [days[d] for d in range(7)],
        ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"],
        50,
        bar_w=20
    )

    s.y -= 14
    s.save("habits.svg", f"{len(commits)} commits")

    # Tarjeta de lenguajes utilizados recientemente.
    langs_card(
        recent_languages(commits),
        f"Últimos {DAYS} días",
        "Lenguajes en commits recientes",
        "recent-langs.svg"
    )

    print(f"{len(repos)} repos, {len(commits)} commits")


if __name__ == "__main__":
    main()
