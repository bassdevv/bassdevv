
"""
Genera gráficos SVG en español a partir de la actividad de GitHub.

Gráficos generados:
- habits.svg: commits por día de los últimos días.
- active-repos.svg: repositorios públicos con más commits recientes.
- isocalendar.svg: calendario 3D de contribuciones (12 meses completos).
- recent-langs.svg: lenguajes en commits recientes.
- issues.svg: Issues abiertos y cerrados (histórico).
- pull-requests.svg: PR abiertos, integrados y cerrados (histórico).
"""

import json
import os
import urllib.error
import urllib.request
from collections import Counter
from datetime import date, datetime, timedelta, timezone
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
TODAY = "#e85aad"
FONT = "-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif"
MONTHS = [
    "ene", "feb", "mar", "abr", "may", "jun",
    "jul", "ago", "sep", "oct", "nov", "dic",
]


MONTH_NAMES = [
    "enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
    "agosto", "septiembre", "octubre", "noviembre", "diciembre",
]


def short_date(day, year=False):
    """Formatea una fecha como '13 dic' o '13 dic 2026'."""
    text = f"{day.day} {MONTHS[day.month - 1]}"
    return f"{text} {day.year}" if year else text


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


def graphql(query, variables):
    """Realiza una consulta a la API GraphQL de GitHub."""
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Content-Type": "application/json",
            "User-Agent": "profile-metrics",
        },
    )

    with urllib.request.urlopen(req) as response:
        data = json.load(response)

    if data.get("errors"):
        raise RuntimeError(data["errors"])

    return data["data"]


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
        if self.parts:
            self.y += 10

        self.parts.append(
            f'<text x="{W/2}" y="{self.y}" fill="{TITLE}" '
            f'font-size="14" text-anchor="middle">'
            f'{esc(text)}</text>'
        )
        self.y += 26

    def subheading(self, text):
        """Añade una línea aclaratoria bajo el título."""
        self.y -= 10
        self.text(W / 2, self.y, text, 10)
        self.y += 18

    def text(self, x, y, value, size=10, anchor="middle"):
        """Añade texto al gráfico."""
        self.parts.append(
            f'<text x="{x:.1f}" y="{y:.1f}" fill="{MUTED}" '
            f'font-size="{size}" text-anchor="{anchor}">'
            f'{esc(value)}</text>'
        )

    def line(self, x1, y1, x2, y2, opacity=1.0):
        """Añade una línea (ejes y guías)."""
        self.parts.append(
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" '
            f'x2="{x2:.1f}" y2="{y2:.1f}" stroke="{MUTED}" '
            f'stroke-opacity="{opacity}" stroke-width="1"/>'
        )

    def daily(self, values, dates, chart_h):
        """Dibuja columnas por día con ejes, número de día y meses."""
        left, right = 46, W - 10
        top, base = self.y + 6, self.y + 6 + chart_h

        # Escala del eje Y con pasos redondos (1, 2, 5, 10, 20, ...).
        vmax = max(values) or 1
        step = 1

        while vmax / step > 4:
            for factor in (2, 2.5, 2):
                step = int(step * factor)

                if vmax / step <= 4:
                    break

        ymax = -(-vmax // step) * step

        for tick in range(0, ymax + 1, step):
            ty = base - tick / ymax * chart_h
            self.line(left, ty, right, ty, 0.15 if tick else 0.6)
            self.text(left - 5, ty + 3, tick, 9, "end")

        self.line(left, top - 4, left, base, 0.6)

        # Título del eje Y.
        mid = (top + base) / 2
        self.parts.append(
            f'<text x="12" y="{mid:.1f}" fill="{MUTED}" '
            f'font-size="10" text-anchor="middle" '
            f'transform="rotate(-90 12 {mid:.1f})">Commits</text>'
        )

        # Columnas y número de día.
        cw = (right - left) / len(values)
        bw = max(cw - 5, 2)

        for i, (value, day) in enumerate(zip(values, dates)):
            cx = left + i * cw + cw / 2
            bh = value / ymax * chart_h

            if value:
                self.parts.append(
                    f'<rect x="{cx - bw/2:.1f}" y="{base - bh:.1f}" '
                    f'width="{bw:.1f}" height="{max(bh, 2):.1f}" '
                    f'rx="2" fill="{BAR}"/>'
                )
                self.text(cx, base - bh - 3, value, 8)

            self.text(cx, base + 12, f"{day.day:02d}", 8)

        # Meses: una llave bajo los días de cada mes, con su nombre.
        my = base + 22
        start = 0

        for i in range(1, len(dates) + 1):
            if i < len(dates) and dates[i].month == dates[start].month:
                continue

            x1 = left + start * cw + 2
            x2 = left + i * cw - 2
            self.line(x1, my, x2, my, 0.6)
            self.line(x1, my - 3, x1, my, 0.6)
            self.line(x2, my - 3, x2, my, 0.6)

            month = dates[start]
            name = MONTH_NAMES[month.month - 1]

            if x2 - x1 > 60:
                name += f" {month.year}"

            if x2 - x1 > 18:
                self.text((x1 + x2) / 2, my + 11, name, 9)

            start = i

        # Título del eje X.
        self.text((left + right) / 2, my + 27, "Día del mes", 10)

        self.y = my + 32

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


def active_repos_card(commits, repos, subtitle, name, limit=6):
    """Barras horizontales con los repos públicos con más commits.

    Se excluye el repo del perfil (usuario/usuario).
    """
    profile = f"{USER}/{USER}".lower()
    public = {
        repo["full_name"]: repo
        for repo in repos
        if not repo.get("private") and repo["full_name"].lower() != profile
    }
    counter = Counter(repo for repo, _, _ in commits if repo in public)
    items = counter.most_common(limit)

    parts = [
        f'<text x="{W/2}" y="24" fill="{TITLE}" font-size="14" '
        f'text-anchor="middle">Repositorios más activos</text>',
        f'<text x="{W/2}" y="40" fill="{MUTED}" font-size="10" '
        f'text-anchor="middle">{esc(subtitle)}</text>',
    ]

    vmax = max(counter.values(), default=1)
    bar_x, bar_max = 190, 190

    for k, (full_name, value) in enumerate(items):
        y = 62 + k * 24
        owner, repo_name = full_name.split("/", 1)
        label = repo_name if owner.lower() == USER.lower() else full_name

        if len(label) > 26:
            label = label[:25] + "…"

        lang = public[full_name].get("language")
        width = max(bar_max * value / vmax, 3)

        parts.append(
            f'<text x="{bar_x - 10}" y="{y + 4}" fill="{MUTED}" '
            f'font-size="12" text-anchor="end">{esc(label)}</text>'
        )
        parts.append(
            f'<rect x="{bar_x}" y="{y - 6}" width="{width:.1f}" '
            f'height="12" rx="3" fill="{COLORS.get(lang, BAR)}"/>'
        )
        parts.append(
            f'<text x="{bar_x + width + 6:.1f}" y="{y + 4}" '
            f'fill="{MUTED}" font-size="11">{value}'
            + (f' · {esc(lang)}' if lang else '')
            + '</text>'
        )

    if not items:
        parts.append(
            f'<text x="{W/2}" y="70" fill="{MUTED}" font-size="12" '
            f'text-anchor="middle">Sin commits en repositorios públicos</text>'
        )

    height = 62 + max(len(items), 1) * 24

    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{W}" height="{height}" '
        f'viewBox="0 0 {W} {height}" '
        f'font-family="{FONT}">\n'
        + "\n".join(parts)
        + "\n</svg>\n"
    )

    os.makedirs(OUT_DIR, exist_ok=True)

    with open(os.path.join(OUT_DIR, name), "w", encoding="utf-8") as file:
        file.write(svg)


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


# Iconos (Octicons, MIT) usados en el calendario.
ICONS = {
    "streaks": '<path fill-rule="evenodd" d="M7.75 14A1.75 1.75 0 016 12.25v-8.5C6 2.784 6.784 2 7.75 2h6.5c.966 0 1.75.784 1.75 1.75v8.5A1.75 1.75 0 0114.25 14h-6.5zm-.25-1.75c0 .138.112.25.25.25h6.5a.25.25 0 00.25-.25v-8.5a.25.25 0 00-.25-.25h-6.5a.25.25 0 00-.25.25v8.5zM4.9 3.508a.75.75 0 01-.274 1.025.25.25 0 00-.126.217v6.5a.25.25 0 00.126.217.75.75 0 01-.752 1.298A1.75 1.75 0 013 11.25v-6.5c0-.649.353-1.214.874-1.516a.75.75 0 011.025.274zM1.625 5.533a.75.75 0 10-.752-1.299A1.75 1.75 0 000 5.75v4.5c0 .649.353 1.214.874 1.515a.75.75 0 10.752-1.298.25.25 0 01-.126-.217v-4.5a.25.25 0 01.126-.217z"/>',
    "best": '<path d="M8.5.75a.75.75 0 00-1.5 0v5.19L4.391 3.33a.75.75 0 10-1.06 1.061L5.939 7H.75a.75.75 0 000 1.5h5.19l-2.61 2.609a.75.75 0 101.061 1.06L7 9.561v5.189a.75.75 0 001.5 0V9.56l2.609 2.61a.75.75 0 101.06-1.061L9.561 8.5h5.189a.75.75 0 000-1.5H9.56l2.61-2.609a.75.75 0 00-1.061-1.06L8.5 5.939V.75z"/>',
    "commit": '<path fill-rule="evenodd" d="M10.5 7.75a2.5 2.5 0 11-5 0 2.5 2.5 0 015 0zm1.43.75a4.002 4.002 0 01-7.86 0H.75a.75.75 0 110-1.5h3.32a4.001 4.001 0 017.86 0h3.32a.75.75 0 110 1.5h-3.32z"/>',
    "max": '<path d="M7.823 1.677L4.927 4.573A.25.25 0 005.104 5H7.25v3.236a.75.75 0 101.5 0V5h2.146a.25.25 0 00.177-.427L8.177 1.677a.25.25 0 00-.354 0zM13.75 11a.75.75 0 000 1.5h.5a.75.75 0 000-1.5h-.5zm-3.75.75a.75.75 0 01.75-.75h.5a.75.75 0 010 1.5h-.5a.75.75 0 01-.75-.75zM7.75 11a.75.75 0 000 1.5h.5a.75.75 0 000-1.5h-.5zM4 11.75a.75.75 0 01.75-.75h.5a.75.75 0 010 1.5h-.5a.75.75 0 01-.75-.75zM1.75 11a.75.75 0 000 1.5h.5a.75.75 0 000-1.5h-.5z"/>',
    "avg": '<path d="M10.896 2H8.75V.75a.75.75 0 00-1.5 0V2H5.104a.25.25 0 00-.177.427l2.896 2.896a.25.25 0 00.354 0l2.896-2.896A.25.25 0 0010.896 2zM8.75 15.25a.75.75 0 01-1.5 0V14H5.104a.25.25 0 01-.177-.427l2.896-2.896a.25.25 0 01.354 0l2.896 2.896a.25.25 0 01-.177.427H8.75v1.25zm-6.5-6.5a.75.75 0 000-1.5h-.5a.75.75 0 000 1.5h.5zM6 8a.75.75 0 01-.75.75h-.5a.75.75 0 010-1.5h.5A.75.75 0 016 8zm2.25.75a.75.75 0 000-1.5h-.5a.75.75 0 000 1.5h.5zM12 8a.75.75 0 01-.75.75h-.5a.75.75 0 010-1.5h.5A.75.75 0 0112 8zm2.25.75a.75.75 0 000-1.5h-.5a.75.75 0 000 1.5h.5z"/>',
    "calendar": '<path fill-rule="evenodd" d="M4.75 0a.75.75 0 01.75.75V2h5V.75a.75.75 0 011.5 0V2h1.25c.966 0 1.75.784 1.75 1.75v10.5A1.75 1.75 0 0113.25 16H2.75A1.75 1.75 0 011 14.25V3.75C1 2.784 1.784 2 2.75 2H4V.75A.75.75 0 014.75 0zm0 3.5h8.5a.25.25 0 01.25.25V6h-11V3.75a.25.25 0 01.25-.25h2zm-2.25 4v6.75c0 .138.112.25.25.25h10.5a.25.25 0 00.25-.25V7.5h-11z"/>',
    "dot": '<circle cx="8" cy="8" r="4"/>',
    "diamond": '<path d="M8 2 14 8 8 14 2 8z"/>',
}


# Calendario de contribuciones 3D

LEVELS = {
    "NONE": "#ebedf0",
    "FIRST_QUARTILE": "#9be9a8",
    "SECOND_QUARTILE": "#40c463",
    "THIRD_QUARTILE": "#30a14e",
    "FOURTH_QUARTILE": "#216e39",
}

CALENDAR_QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar {
        weeks {
          contributionDays { date contributionCount contributionLevel }
        }
      }
    }
  }
}
"""


def add_months(day, months):
    """Suma meses a una fecha que cae en día 1."""
    total = day.year * 12 + day.month - 1 + months
    return date(total // 12, total % 12 + 1, 1)


def contributions(first, today):
    """Obtiene las contribuciones diarias entre first y hoy."""
    start = datetime(first.year, first.month, first.day, tzinfo=TZ)
    data = graphql(
        CALENDAR_QUERY,
        {
            "login": USER,
            "from": start.isoformat(),
            "to": datetime.now(TZ).isoformat(),
        },
    )

    weeks = data["user"]["contributionsCollection"]["contributionCalendar"]
    days = {}

    for week in weeks["weeks"]:
        for day in week["contributionDays"]:
            when = date.fromisoformat(day["date"])

            if first <= when <= today:
                days[when] = (day["contributionCount"], day["contributionLevel"])

    return days


def streaks(days, first, today):
    """Calcula la racha actual y la mejor racha (días seguidos)."""
    best = run = 0
    day = first

    while day <= today:
        run = run + 1 if days.get(day, (0,))[0] else 0
        best = max(best, run)
        day += timedelta(days=1)

    # La racha actual no se corta si hoy todavía no hay contribuciones.
    current = 0
    day = today if days.get(today, (0,))[0] else today - timedelta(days=1)

    while day >= first and days.get(day, (0,))[0]:
        current += 1
        day -= timedelta(days=1)

    return current, best


def calendar_card(name):
    """Genera el calendario 3D: 12 meses completos hasta el mes actual."""
    today = datetime.now(TZ).date()
    first = add_months(today.replace(day=1), -11)
    last = add_months(today.replace(day=1), 1) - timedelta(days=1)
    days = contributions(first, today)

    counts = [count for count, _ in days.values()]
    vmax = max(counts, default=0) or 1
    total = sum(counts)
    elapsed = (today - first).days + 1
    current, best = streaks(days, first, today)

    # Geometría isométrica: semana i → (1.7i, i); fila d → (-1.7d, d).
    # Cada celda es un rombo de 3.4 x 2 que se eleva hasta 6 unidades.
    scale, ox, oy, size = 4, 20, 6, 6
    sunday = first - timedelta(days=(first.weekday() + 1) % 7)
    n_weeks = (last - sunday).days // 7 + 1

    cells = []
    day = first

    while day <= last:
        i = (day - sunday).days // 7
        d = (day.weekday() + 1) % 7
        count, level = days.get(day, (0, "NONE"))
        ratio = count / vmax
        color = LEVELS.get(level, LEVELS["NONE"])
        h = ratio * size

        # Borde de la cara superior (gris suave, como la grilla).
        top_face = (
            f'fill="{color}" stroke="#1b1f23" '
            f'stroke-opacity="0.18" stroke-width="0.12"'
        )

        # Hoy en rosa: cubo sólido si tiene contribuciones; si no, solo
        # contorno con un relleno tenue.
        if day == today:
            color = TODAY
            top_face = (
                f'fill="{TODAY}" stroke="{TODAY}" stroke-width="0.3"'
                + ('' if count else ' fill-opacity="0.25"')
            )

        cells.append(
            f'<g transform="translate({1.7 * (i - d):.2f}, '
            f'{i + d + (1 - ratio) * size:.3f})">'
            f'<path {top_face} stroke-linejoin="round" '
            f'd="M1.7,2 0,1 1.7,0 3.4,1 z"/>'
            f'<path fill="{color}" filter="url(#b1)" '
            f'd="M0,1 1.7,2 1.7,{2 + h:.3f} 0,{1 + h:.3f} z"/>'
            f'<path fill="{color}" filter="url(#b2)" '
            f'd="M1.7,2 3.4,1 3.4,{1 + h:.3f} 1.7,{2 + h:.3f} z"/>'
            f'</g>'
        )

        day += timedelta(days=1)

    def point(x, y):
        """Convierte coordenadas del calendario a las del SVG."""
        return scale * (ox + x), scale * y

    # Marcas de meses: línea corta desde la esquina donde empieza la
    # columna (semana) del día 1, con el nombre a la derecha.
    marks = []
    month = first

    while month <= last:
        i = (month - sunday).days // 7
        x1, y1 = point(1.7 * i - 10.2, i + oy + 7)
        x2, y2 = point(1.7 * i - 10.2 - 1.7 * 1.6, i + oy + 8.6)
        tx, ty = x2 + 3, y2 + 2

        marks.append(
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" '
            f'y2="{y2:.1f}" stroke="{MUTED}" stroke-width="0.8"/>'
            f'<text x="{tx:.1f}" y="{ty:.1f}" fill="{MUTED}" '
            f'font-size="9" transform="rotate(30.5 {tx:.1f} {ty:.1f})">'
            f'{MONTHS[month.month - 1]}</text>'
        )

        month = add_months(month, 1)

    # Años: una llave paralela al borde inferior, bajo los meses, que
    # abarca las semanas de cada año (como en el gráfico de commits).
    def edge(i, r):
        """Punto a distancia r (en filas) del borde, en la semana i."""
        return point(1.7 * (i - r), i + oy + r + 1)

    year_r = 9.8
    year = first.year

    while year <= last.year:
        # Límites en la columna donde empieza cada año (como los meses),
        # con un pequeño espacio entre un año y el siguiente.
        start = max(first, date(year, 1, 1))
        i0 = (start - sunday).days // 7 + 0.2

        if year < last.year:
            i1 = (date(year + 1, 1, 1) - sunday).days // 7 - 0.2
        else:
            i1 = (last - sunday).days // 7 + 0.8

        (ax, ay), (bx, by) = edge(i0, year_r), edge(i1, year_r)
        (cx, cy), (dx, dy) = edge(i0, year_r - 0.6), edge(i1, year_r - 0.6)
        mx, my = edge((i0 + i1) / 2, year_r + 1.4)

        marks.append(
            f'<path d="M{cx:.1f},{cy:.1f} L{ax:.1f},{ay:.1f} '
            f'L{bx:.1f},{by:.1f} L{dx:.1f},{dy:.1f}" fill="none" '
            f'stroke="{MUTED}" stroke-opacity="0.6" stroke-width="1"/>'
            f'<text x="{mx:.1f}" y="{my:.1f}" fill="{MUTED}" '
            f'font-size="10" text-anchor="middle" '
            f'transform="rotate(30.5 {mx:.1f} {my:.1f})">{year}</text>'
        )

        year += 1

    title = "Calendario de contribuciones (últimos 12 meses)"

    def days_text(n):
        return f"{n} día" if n == 1 else f"{n} días"

    def contrib_text(n):
        return f"{n} contribución" if n == 1 else f"{n} contribuciones"

    today_count = days.get(today, (0,))[0]

    # Bloques de estadísticas al estilo de lowlighter/metrics:
    # subtítulo azul con icono y datos en gris con su icono.
    blocks = [
        (320, 50, [
            (TITLE, ICONS["streaks"], "Rachas de commits"),
            (MUTED, ICONS["dot"], f"Racha actual: {days_text(current)}"),
            (MUTED, ICONS["best"], f"Mejor racha: {days_text(best)}"),
            None,
            (TITLE, ICONS["commit"], "Commits por día"),
            (MUTED, ICONS["max"], f"Máximo en un día: {max(counts, default=0)}"),
            (MUTED, ICONS["avg"], f"Promedio diario: ~{total / elapsed:.2f}"),
        ]),
        (12, 228, [
            (TITLE, ICONS["calendar"], "Contribuciones"),
            (MUTED, ICONS["commit"], f"Total: {contrib_text(total)}"),
            (TODAY, ICONS["diamond"],
             f"Hoy, {short_date(today)}: {contrib_text(today_count)}"),
        ]),
    ]

    parts = [
        f'<text x="{W/2}" y="20" fill="{TITLE}" font-size="14" '
        f'text-anchor="middle">{esc(title)}</text>',
    ]

    for x, y, rows in blocks:
        for row in rows:
            if row is None:
                y += 6
                continue

            color, icon, label = row
            parts.append(
                f'<svg x="{x}" y="{y - 11}" width="13" height="13" '
                f'viewBox="0 0 16 16"><g fill="{color}">{icon}</g></svg>'
                f'<text x="{x + 20}" y="{y}" fill="{color}" '
                f'font-size="12">{esc(label)}</text>'
            )
            y += 18

    top = 30
    parts.append(
        '<filter id="b1"><feComponentTransfer>'
        '<feFuncR type="linear" slope="0.6"/>'
        '<feFuncG type="linear" slope="0.6"/>'
        '<feFuncB type="linear" slope="0.6"/>'
        '</feComponentTransfer></filter>'
        '<filter id="b2"><feComponentTransfer>'
        '<feFuncR type="linear" slope="0.2"/>'
        '<feFuncG type="linear" slope="0.2"/>'
        '<feFuncB type="linear" slope="0.2"/>'
        '</feComponentTransfer></filter>'
    )
    parts.append(
        f'<g transform="translate(0, {top})">'
        f'<g transform="scale({scale}) translate({ox}, 0)">'
        + "".join(cells)
        + "</g>"
        + "".join(marks)
        + "</g>"
    )

    height = top + scale * (n_weeks - 1 + oy + year_r + 3) + 6

    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{W}" height="{height:.0f}" '
        f'viewBox="0 0 {W} {height:.0f}" '
        f'font-family="{FONT}">\n'
        + "\n".join(parts)
        + "\n</svg>\n"
    )

    os.makedirs(OUT_DIR, exist_ok=True)

    with open(os.path.join(OUT_DIR, name), "w", encoding="utf-8") as file:
        file.write(svg)


# Ejecución principal

def main():
    """Obtiene los datos y genera todos los gráficos."""
    repos = own_repos()
    commits = recent_commits(repos)

    today = datetime.now(TZ).date()
    dates = [today - timedelta(days=i) for i in range(DAYS - 1, -1, -1)]
    period = (
        f"{short_date(dates[0], dates[0].year != today.year)} – "
        f"{short_date(today, True)}"
    )

    per_day = Counter()

    for _, _, date in commits:
        timestamp = datetime.fromisoformat(
            date.replace("Z", "+00:00")
        ).astimezone(TZ)

        per_day[timestamp.date()] += 1

    # Commits por día del periodo.

    chart = Svg()
    chart.heading(f"Commits por día (últimos {DAYS} días)")
    chart.subheading(f"{period} · total {len(commits)} commits")
    chart.daily([per_day[day] for day in dates], dates, 110)
    chart.save("habits.svg")

    # Repos públicos más activos.

    active_repos_card(
        commits,
        repos,
        f"Commits en repositorios públicos · {period}",
        "active-repos.svg",
    )

    # Calendario de contribuciones.

    calendar_card("isocalendar.svg")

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
