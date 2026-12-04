
import json
import os
import urllib.error
import urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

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

# Extensiones asociadas a cada tecnología.
EXT = {
    "js": "JavaScript", "jsx": "JavaScript", "mjs": "JavaScript", "cjs": "JavaScript",
    "ts": "TypeScript", "tsx": "TypeScript",
    "py": "Python",
    "php": "PHP",
    "dart": "Dart",
    "html": "HTML", "htm": "HTML",
    "css": "CSS", "scss": "SCSS", "sass": "SCSS",
    "sql": "SQL",
    "java": "Java", "kt": "Kotlin", "swift": "Swift",
    "go": "Go", "rs": "Rust", "rb": "Ruby",
    "cs": "C#", "c": "C", "cpp": "C++", "h": "C",
    "sh": "Shell", "ps1": "PowerShell",
    "vue": "Vue", "svelte": "Svelte",
}

# Colores representativos de cada tecnología.
COLORS = {
    "JavaScript": "#f1e05a",
    "TypeScript": "#3178c6",
    "Python": "#3572A5",
    "PHP": "#4F5D95",
    "Dart": "#00B4AB",
    "HTML": "#e34c26",
    "CSS": "#563d7c",
    "SCSS": "#c6538c",
    "SQL": "#e38c00",
    "Java": "#b07219",
    "Kotlin": "#A97BFF",
    "Vue": "#41b883",
    "Svelte": "#ff3e00",
    "Shell": "#89e051",
    "C++": "#f34b7d",
    "C": "#555555",
    "C#": "#178600",
    "Go": "#00ADD8",
    "Rust": "#dea584",
    "Ruby": "#701516",
    "Swift": "#F05138",
    "PowerShell": "#012456",
}


def api(path):
    """Realiza una petición autenticada a la API de GitHub."""
    url = path if path.startswith("http") else f"https://api.github.com{path}"

    req = urllib.request.Request(url, headers={
        "Authorization": f"Bearer {TOKEN}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "profile-metrics",
    })

    with urllib.request.urlopen(req) as response:
        return json.load(response)


def paged(path):
    """Recorre todas las páginas de una respuesta paginada."""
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


class Svg:
    """Construye gráficos SVG con dimensiones y estilos comunes."""

    def __init__(self):
        self.parts = []
        self.y = 20

    def heading(self, text):
        """Añade un título centrado."""
        self.parts.append(
            f'<text x="{W/2}" y="{self.y}" fill="{TITLE}" '
            f'font-size="14" text-anchor="middle">{esc(text)}</text>'
        )
        self.y += 26

    def text(self, x, y, value, size=10, anchor="middle"):
        """Añade una etiqueta de texto."""
        self.parts.append(
            f'<text x="{x:.1f}" y="{y:.1f}" fill="{MUTED}" '
            f'font-size="{size}" text-anchor="{anchor}">'
            f'{esc(value)}</text>'
        )

    def columns(self, values, labels, chart_h, bar_w=None):
        """Dibuja columnas proporcionales a los valores recibidos."""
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
                9 if len(values) > 7 else 10
            )

        self.y += chart_h + 34

    def bars(self, counter, limit=6):
        """Dibuja barras horizontales con los valores más frecuentes."""
        top = counter.most_common(limit)
        total = sum(counter.values()) or 1

        if not top:
            self.text(W / 2, self.y + 10, "Sin datos", 11)
            self.y += 20
            return

        for name, value in top:
            pct = value / total

            self.text(110, self.y + 9, name, 11, "end")

            self.parts.append(
                f'<rect x="120" y="{self.y}" width="300" '
                f'height="10" rx="5" fill="{MUTED}" fill-opacity="0.2"/>'
            )

            self.parts.append(
                f'<rect x="120" y="{self.y}" '
                f'width="{max(300 * pct, 4):.1f}" '
                f'height="10" rx="5" fill="{COLORS.get(name, BAR)}"/>'
            )

            self.text(430, self.y + 9, f"{pct:.0%}", 10, "start")
            self.y += 18

    def save(self, name, footer=None):
        """Guarda el contenido generado como un archivo SVG."""
        if footer:
            self.y += 6
            self.text(W / 2, self.y + 8, footer, 10)
            self.y += 8

        height = self.y + 10

        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" '
            f'width="{W}" height="{height}" '
            f'viewBox="0 0 {W} {height}" font-family="{FONT}">\n'
            + "\n".join(self.parts)
            + "\n</svg>\n"
        )

        os.makedirs(OUT_DIR, exist_ok=True)

        with open(os.path.join(OUT_DIR, name), "w", encoding="utf-8") as file:
            file.write(svg)


def langs_card(counter, subtitle, name):
    """Genera un gráfico de lenguajes con barra apilada y leyenda."""
    blue = "#0366d6"
    items = counter.most_common()
    total = sum(counter.values()) or 1
    rows = (len(items) + 1) // 2

    parts = [
        f'<text x="{W/2}" y="24" fill="{blue}" '
        f'font-size="14" text-anchor="middle">{esc(subtitle)}</text>',
        '<clipPath id="bar"><rect x="8" y="34" width="464" height="8" rx="4"/></clipPath>'
    ]

    x = 8

    for lang, value in items:
        width = 464 * value / total

        parts.append(
            f'<rect clip-path="url(#bar)" x="{x:.2f}" y="34" '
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
            f'<text x="{bx + 22}" y="{y}" fill="{MUTED}" '
            f'font-size="14">{esc(lang)}</text>'
        )

        parts.append(
            f'<text x="{bx + 226}" y="{y}" fill="{MUTED}" '
            f'font-size="10" text-anchor="end">'
            f'{100 * value / total:.2f}%</text>'
        )

    height = 58 + rows * 21

    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{W}" height="{height}" '
        f'viewBox="0 0 {W} {height}" font-family="{FONT}">\n'
        + "\n".join(parts)
        + "\n</svg>\n"
    )

    os.makedirs(OUT_DIR, exist_ok=True)

    with open(os.path.join(OUT_DIR, name), "w", encoding="utf-8") as file:
        file.write(svg)


def activity_card(issues, prs, name):
    """Genera un gráfico comparativo de Issues y Pull Requests."""
    values = [
        ("Issues", issues, "#8957e5"),
        ("Pull Requests", prs, "#238636"),
    ]

    maximum = max(issues, prs) or 1
    parts = [
        f'<text x="{W/2}" y="24" fill="{TITLE}" '
        f'font-size="14" text-anchor="middle">'
        f'Issues y Pull Requests (últimos {DAYS} días)</text>'
    ]

    for i, (label, value, color) in enumerate(values):
        y = 65 + i * 55
        width = 300 * value / maximum

        parts.append(
            f'<text x="110" y="{y + 5}" fill="{MUTED}" '
            f'font-size="12" text-anchor="end">{label}</text>'
        )

        parts.append(
            f'<rect x="120" y="{y - 8}" width="300" height="16" '
            f'rx="8" fill="{MUTED}" fill-opacity="0.2"/>'
        )

        if value:
            parts.append(
                f'<rect x="120" y="{y - 8}" width="{width:.1f}" '
                f'height="16" rx="8" fill="{color}"/>'
            )

        parts.append(
            f'<text x="430" y="{y + 5}" fill="{MUTED}" '
            f'font-size="12" text-anchor="start">{value}</text>'
        )

    height = 150

    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{W}" height="{height}" '
        f'viewBox="0 0 {W} {height}" font-family="{FONT}">\n'
        + "\n".join(parts)
        + "\n</svg>\n"
    )

    os.makedirs(OUT_DIR, exist_ok=True)

    with open(os.path.join(OUT_DIR, name), "w", encoding="utf-8") as file:
        file.write(svg)


def own_repos():
    """Obtiene los repositorios accesibles y excluye los forks."""
    return [
        repo
        for repo in paged(
            "/user/repos?affiliation=owner,collaborator,organization_member"
        )
        if not repo.get("fork")
    ]


def recent_commits(repos):
    """Obtiene los commits del usuario dentro del período seleccionado."""
    since = (
        datetime.now(timezone.utc) - timedelta(days=DAYS)
    ).strftime("%Y-%m-%dT%H:%M:%SZ")

    commits = []

    for repo in repos:
        if repo.get("pushed_at", "") < since:
            continue

        try:
            for commit in paged(
                f"/repos/{repo['full_name']}/commits?author={USER}&since={since}"
            ):
                commits.append((
                    repo["full_name"],
                    commit["sha"],
                    commit["commit"]["author"]["date"]
                ))

        except urllib.error.HTTPError:
            continue

    return commits


def recent_languages(commits):
    """Calcula los lenguajes según los cambios de archivos en commits recientes."""
    langs = Counter()

    recent = sorted(commits, key=lambda commit: commit[2], reverse=True)

    for repo, sha, _ in recent[:MAX_DETAILS]:
        try:
            files = api(f"/repos/{repo}/commits/{sha}").get("files", [])

        except urllib.error.HTTPError:
            continue

        for file in files:
            filename = file["filename"]

            ext = (
                filename.rsplit(".", 1)[-1].lower()
                if "." in filename
                else ""
            )

            if ext in EXT:
                langs[EXT[ext]] += file.get("changes", 0) or 1

    return langs


def recent_activity(repos):
    """Cuenta Issues y Pull Requests creados durante el período."""
    since = (
        datetime.now(timezone.utc) - timedelta(days=DAYS)
    ).strftime("%Y-%m-%dT%H:%M:%SZ")

    issues = 0
    prs = 0

    for repo in repos:
        try:
            path = (
                f"/repos/{repo['full_name']}/issues"
                f"?state=all&since={since}"
            )

            for item in paged(path):
                created = item.get("created_at", "")

                if created < since:
                    continue

                if "pull_request" in item:
                    prs += 1
                else:
                    issues += 1

        except urllib.error.HTTPError:
            continue

    return issues, prs


def main():
    """Recopila la actividad y genera los tres gráficos."""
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

    # Actividad por hora y día.
    chart = Svg()

    chart.heading(f"Commits por hora del día (últimos {DAYS} días)")
    chart.columns(
        [hours[hour] for hour in range(24)],
        [f"{hour:02d}" for hour in range(24)],
        60
    )

    chart.heading("Commits por día de la semana")
    chart.columns(
        [days[day] for day in range(7)],
        ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"],
        50,
        bar_w=20
    )

    chart.y -= 14
    chart.save("habits.svg", f"{len(commits)} commits")

    # Tecnologías de commits recientes.
    langs = recent_languages(commits)

    langs_card(
        langs,
        "Lenguajes en commits recientes",
        "recent-langs.svg"
    )

    # Issues y Pull Requests.
    issues, prs = recent_activity(repos)

    activity_card(
        issues,
        prs,
        "activity.svg"
    )

    print(
        f"{len(repos)} repos, {len(commits)} commits, "
        f"{issues} issues y {prs} PR"
    )


if __name__ == "__main__":
    main()
