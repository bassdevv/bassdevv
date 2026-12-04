
"""
Genera gráficos SVG en español a partir de la actividad de GitHub.

Gráficos generados:
- habits.svg: commits por hora y día de la semana.
- recent-langs.svg: lenguajes en commits recientes.
- issues.svg: Issues abiertos y cerrados (histórico).
- pull-requests.svg: PR abiertos, integrados y cerrados (histórico).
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

W = 480
TITLE = "#58a6ff"
MUTED = "#8b949e"
BAR = "#40c463"
FONT = "-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif"


# Extensiones de archivo reconocidas

EXT = {
    "js": "JavaScript",
    "jsx": "JavaScript",
    "mjs": "JavaScript",
    "cjs": "JavaScript",
    "ts": "TypeScript",
    "tsx": "TypeScript",
    "py": "Python",
    "php": "PHP",
    "dart": "Dart",
    "html": "HTML",
    "htm": "HTML",
    "css": "CSS",
    "scss": "SCSS",
    "sql": "SQL",
    "java": "Java",
    "kt": "Kotlin",
    "swift": "Swift",
    "go": "Go",
    "rs": "Rust",
    "rb": "Ruby",
    "cs": "C#",
    "c": "C",
    "cpp": "C++",
    "h": "C",
    "sh": "Shell",
    "ps1": "PowerShell",
    "vue": "Vue",
    "svelte": "Svelte",
}

COLORS = {
    "JavaScript": "#f1e05a",
    "TypeScript": "#3178c6",
    "Python": "#3572A5",
    "PHP": "#4F5D95",
    "Dart": "#00B4AB",
    "HTML": "#e34c26",
    "CSS": "#663399",
    "SCSS": "#c6538c",
    "SQL": "#e38c00",
    "Java": "#b07219",
    "Kotlin": "#A97BFF",
    "Vue": "#41b883",
    "Shell": "#89e051",
    "Blade": "#f7523f",
    "C++": "#f34b7d",
    "C": "#555555",
    "C#": "#178600",
    "Go": "#00ADD8",
}


# API de GitHub

def api(path):
    """Realiza una petición autenticada a la API de GitHub."""
    url = path if path.startswith("http") else f"https://api.github.com{path}"

    req = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "profile-metrics",
        },
    )

    with urllib.request.urlopen(req) as response:
        return json.load(response)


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


def esc(value):
    """Escapa caracteres especiales para utilizarlos en SVG."""
    return (
        str(value)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


# Gráficos de actividad

class Svg:
    """Construye gráficos SVG de commits."""

    def __init__(self):
        self.parts = []
        self.y = 20

    def heading(self, text):
        """Añade un título centrado."""
        self.parts.append(
            f'<text x="{W/2}" y="{self.y}" fill="{TITLE}" '
            f'font-size="14" text-anchor="middle">'
            f'{esc(text)}</text>'
        )
        self.y += 26

    def text(self, x, y, value, size=10, anchor="middle"):
        """Añade texto al gráfico."""
        self.parts.append(
            f'<text x="{x:.1f}" y="{y:.1f}" fill="{MUTED}" '
            f'font-size="{size}" text-anchor="{anchor}">'
            f'{esc(value)}</text>'
        )

    def columns(self, values, labels, chart_h, bar_w=None):
        """Dibuja columnas para representar cantidades."""
        vmax = max(values) or 1
        cw = (W - 20) / len(values)
        bw = bar_w or cw - 8

        for i, (value, label) in enumerate(zip(values, labels)):
            cx = 10 + i * cw + cw / 2
            bh = round(value / vmax * chart_h)

            if value:
                self.parts.append(
                    f'<rect x="{cx - bw/2:.1f}" '
                    f'y="{self.y + chart_h - bh}" '
                    f'width="{bw:.1f}" height="{max(bh, 2)}" '
                    f'rx="3" fill="{BAR}"/>'
                )

                self.text(cx, self.y + chart_h - bh - 3, value, 9)

            self.text(
                cx,
                self.y + chart_h + 12,
                label,
                9 if len(values) > 7 else 10,
            )

        self.y += chart_h + 34

    def save(self, name, footer=None):
        """Guarda el gráfico generado como archivo SVG."""
        if footer:
            self.y += 6
            self.text(W / 2, self.y + 8, footer, 10)
            self.y += 8

        height = self.y + 10

        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" '
            f'width="{W}" height="{height}" '
            f'viewBox="0 0 {W} {height}" '
            f'font-family="{FONT}">\n'
            + "\n".join(self.parts)
            + "\n</svg>\n"
        )

        os.makedirs(OUT_DIR, exist_ok=True)

        with open(
            os.path.join(OUT_DIR, name),
            "w",
            encoding="utf-8",
        ) as file:
            file.write(svg)


# Gráfico de lenguajes

def langs_card(counter, subtitle, name):
    """Genera una barra de lenguajes con su distribución porcentual."""
    items = counter.most_common()
    total = sum(counter.values()) or 1
    rows = (len(items) + 1) // 2

    parts = [
        f'<text x="{W/2}" y="24" fill="{TITLE}" '
        f'font-size="14" text-anchor="middle">'
        f'{esc(subtitle)}</text>',
        '<clipPath id="bar">'
        '<rect x="8" y="34" width="464" height="8" rx="4"/>'
        '</clipPath>',
    ]

    x = 8

    for lang, value in items:
        width = 464 * value / total

        parts.append(
            f'<rect clip-path="url(#bar)" '
            f'x="{x:.2f}" y="34" '
            f'width="{width + 0.5:.2f}" height="8" '
            f'fill="{COLORS.get(lang, BAR)}"/>'
        )

        x += width

    for i, (lang, value) in enumerate(items):
        col, row = divmod(i, rows)
        bx = 8 + col * 236
        y = 62 + row * 21

        parts.append(
            f'<circle cx="{bx + 8}" cy="{y - 4}" '
            f'r="4" fill="{COLORS.get(lang, BAR)}"/>'
        )

        parts.append(
            f'<text x="{bx + 22}" y="{y}" '
            f'fill="{MUTED}" font-size="14">'
            f'{esc(lang)}</text>'
        )

        parts.append(
            f'<text x="{bx + 226}" y="{y}" '
            f'fill="{MUTED}" font-size="10" '
            f'text-anchor="end">'
            f'{100 * value / total:.2f}%</text>'
        )

    height = 58 + rows * 21

    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{W}" height="{height}" '
        f'viewBox="0 0 {W} {height}" '
        f'font-family="{FONT}">\n'
        + "\n".join(parts)
        + "\n</svg>\n"
    )

    os.makedirs(OUT_DIR, exist_ok=True)

    with open(
        os.path.join(OUT_DIR, name),
        "w",
        encoding="utf-8",
    ) as file:
        file.write(svg)


# Repositorios y commits

def own_repos():
    """Obtiene los repositorios propios y colaborativos que no son forks."""
    return [
        repo
        for repo in paged(
            "/user/repos?affiliation=owner,collaborator,organization_member"
        )
        if not repo.get("fork")
    ]


def recent_commits(repos):
    """Obtiene los commits del usuario realizados durante el periodo."""
    since = (
        datetime.now(timezone.utc) - timedelta(days=DAYS)
    ).strftime("%Y-%m-%dT%H:%M:%SZ")

    commits = []

    for repo in repos:
        if repo.get("pushed_at", "") < since:
            continue

        try:
            for commit in paged(
                f"/repos/{repo['full_name']}/commits"
                f"?author={USER}&since={since}"
            ):
                commits.append(
                    (
                        repo["full_name"],
                        commit["sha"],
                        commit["commit"]["author"]["date"],
                    )
                )

        except urllib.error.HTTPError:
            continue

    return commits


def recent_languages(commits):
    """Calcula los lenguajes según los cambios de commits recientes."""
    languages = Counter()

    for repo, sha, _ in sorted(
        commits,
        key=lambda commit: commit[2],
        reverse=True,
    )[:MAX_DETAILS]:

        try:
            files = api(f"/repos/{repo}/commits/{sha}").get("files", [])

        except urllib.error.HTTPError:
            continue

        for file in files:
            name = file["filename"]
            ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""

            if ext in EXT:
                languages[EXT[ext]] += file.get("changes", 0) or 1

    return languages


# Issues y Pull Requests

def activity_counts(repos):
    """Cuenta Issues y PR históricos creados por el usuario."""
    issues = Counter({"open": 0, "closed": 0})
    pulls = Counter({"open": 0, "merged": 0, "closed": 0})

    for repo in repos:
        name = repo["full_name"]

        try:
            for item in paged(
                f"/repos/{name}/issues?state=all&creator={USER}"
            ):
                if item.get("pull_request"):
                    continue

                state = item.get("state")

                if state in issues:
                    issues[state] += 1

        except urllib.error.HTTPError:
            pass

        try:
            for item in paged(
                f"/repos/{name}/pulls?state=all"
            ):
                author = item.get("user") or {}

                if author.get("login", "").lower() != USER.lower():
                    continue

                if item.get("merged_at"):
                    pulls["merged"] += 1

                elif item.get("state") == "open":
                    pulls["open"] += 1

                else:
                    pulls["closed"] += 1

        except urllib.error.HTTPError:
            pass

    return issues, pulls


def activity_card(counts, title, filename, labels, colors):
    """Genera una tarjeta SVG con el total y la distribución por estado."""
    total = sum(counts.values())
    width = 440
    x = 20
    y = 76
    height = 14

    parts = [
        f'<text x="{W/2}" y="25" fill="{TITLE}" '
        f'font-size="14" text-anchor="middle">'
        f'{esc(title)}</text>',

        f'<text x="{W/2}" y="57" fill="{MUTED}" '
        f'font-size="24" text-anchor="middle" '
        f'font-weight="600">{total}</text>',

        f'<text x="{W/2}" y="68" fill="{MUTED}" '
        f'font-size="9" text-anchor="middle">'
        f'Total histórico</text>',

        f'<clipPath id="bar">'
        f'<rect x="{x}" y="{y}" width="{width}" '
        f'height="{height}" rx="7"/></clipPath>',
    ]

    current_x = x

    if total:
        for status, value in counts.items():
            segment_width = width * value / total

            if value:
                parts.append(
                    f'<rect clip-path="url(#bar)" '
                    f'x="{current_x:.2f}" y="{y}" '
                    f'width="{segment_width + 0.5:.2f}" '
                    f'height="{height}" '
                    f'fill="{colors[status]}"/>'
                )

            current_x += segment_width

    for i, (status, value) in enumerate(counts.items()):
        col = i % 2
        row = i // 2
        lx = 95 + col * 220
        ly = 119 + row * 22

        parts.append(
            f'<circle cx="{lx}" cy="{ly - 4}" '
            f'r="4" fill="{colors[status]}"/>'
        )

        parts.append(
            f'<text x="{lx + 12}" y="{ly}" '
            f'fill="{MUTED}" font-size="11">'
            f'{esc(labels[status])}</text>'
        )

        parts.append(
            f'<text x="{lx + 105}" y="{ly}" '
            f'fill="{MUTED}" font-size="11" '
            f'text-anchor="end">{value}</text>'
        )

    rows = (len(counts) + 1) // 2
    svg_height = 105 + rows * 22

    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{W}" height="{svg_height}" '
        f'viewBox="0 0 {W} {svg_height}" '
        f'font-family="{FONT}">\n'
        + "\n".join(parts)
        + "\n</svg>\n"
    )

    os.makedirs(OUT_DIR, exist_ok=True)

    with open(
        os.path.join(OUT_DIR, filename),
        "w",
        encoding="utf-8",
    ) as file:
        file.write(svg)


# Ejecución principal

def main():
    """Obtiene los datos y genera todos los gráficos."""
    repos = own_repos()
    commits = recent_commits(repos)

    hours = Counter()
    days = Counter()

    for _, _, date in commits:
        timestamp = datetime.fromisoformat(
            date.replace("Z", "+00:00")
        ).astimezone(TZ)

        hours[timestamp.hour] += 1
        days[timestamp.weekday()] += 1

    # Commits por hora y día.

    chart = Svg()

    chart.heading(
        f"Commits por hora del día (últimos {DAYS} días)"
    )

    chart.columns(
        [hours[hour] for hour in range(24)],
        [f"{hour:02d}" for hour in range(24)],
        60,
    )

    chart.heading("Commits por día de la semana")

    chart.columns(
        [days[day] for day in range(7)],
        ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"],
        50,
        bar_w=20,
    )

    chart.y -= 14
    chart.save("habits.svg", f"{len(commits)} commits")

    # Lenguajes en commits recientes.

    langs_card(
        recent_languages(commits),
        "Lenguajes en commits recientes",
        "recent-langs.svg",
    )

    # Issues y Pull Requests históricos.

    issues, pulls = activity_counts(repos)

    activity_card(
        issues,
        "Issues",
        "issues.svg",
        {
            "open": "Abiertos",
            "closed": "Cerrados",
        },
        {
            "open": "#238636",
            "closed": "#8957e5",
        },
    )

    activity_card(
        pulls,
        "Pull Requests",
        "pull-requests.svg",
        {
            "open": "Abiertos",
            "merged": "Integrados",
            "closed": "Cerrados",
        },
        {
            "open": "#238636",
            "merged": "#8957e5",
            "closed": "#d29922",
        },
    )

    print(
        f"{len(repos)} repositorios, "
        f"{len(commits)} commits, "
        f"{sum(issues.values())} Issues, "
        f"{sum(pulls.values())} Pull Requests"
    )


if __name__ == "__main__":
    main()
