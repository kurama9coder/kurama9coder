#!/usr/bin/env python3
"""Genera il grafico delle contribuzioni (SVG) per il README del profilo.

Usa solo la libreria standard. Legge i dati dall'API GraphQL di GitHub, quindi
include anche i contributi dei repository privati se l'opzione del profilo
"Include private contributions" e' attiva.

Variabili d'ambiente:
  GITHUB_TOKEN       token di lettura (in Actions: secrets.GITHUB_TOKEN)
  GITHUB_USER        utente da leggere (default: proprietario di GITHUB_REPOSITORY)
  DAYS               giorni da mostrare (default 60)
Argomento opzionale: percorso del file da scrivere (default dist/activity-graph.svg)
"""
import datetime as dt
import json
import os
import sys
import urllib.request

TOKEN = os.environ["GITHUB_TOKEN"]
LOGIN = os.environ.get("GITHUB_USER") or os.environ["GITHUB_REPOSITORY"].split("/")[0]
DAYS = int(os.environ.get("DAYS", "60"))
OUT = sys.argv[1] if len(sys.argv) > 1 else "dist/activity-graph.svg"

# Colori coerenti con gli altri elementi del profilo
BG, TITLE, LINE, POINT, TEXT, GRID = "#0D1117", "#00D9FF", "#1E6FFF", "#FF9A1F", "#8B949E", "#21262D"

QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar { weeks { contributionDays { date contributionCount } } }
    }
  }
}
"""


def fetch_days():
    today = dt.datetime.now(dt.timezone.utc).date()
    start = today - dt.timedelta(days=DAYS - 1)
    body = json.dumps({
        "query": QUERY,
        "variables": {
            "login": LOGIN,
            "from": f"{start}T00:00:00Z",
            "to": f"{today}T23:59:59Z",
        },
    }).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql", data=body,
        headers={"Authorization": f"Bearer {TOKEN}", "User-Agent": "profile-activity-graph"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if data.get("errors") or not data.get("data", {}).get("user"):
        sys.exit(f"Risposta GraphQL non valida: {data.get('errors') or 'utente non trovato'}")
    weeks = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    giorni = {d["date"]: d["contributionCount"] for w in weeks for d in w["contributionDays"]}
    return [(start + dt.timedelta(days=i), giorni.get(str(start + dt.timedelta(days=i)), 0))
            for i in range(DAYS)]


def render(days):
    W, H = 900, 300
    L, R, T, B = 52, 28, 78, 44
    pw, ph = W - L - R, H - T - B
    valori = [v for _, v in days]
    totale = sum(valori)
    massimo = max(max(valori), 4)
    passo = -(-massimo // 4)          # tacche intere sull'asse y
    massimo = passo * 4
    n = len(days)
    x = lambda i: L + i * pw / (n - 1)
    y = lambda v: T + ph * (1 - v / massimo)

    linea = " ".join(f"{x(i):.1f},{y(v):.1f}" for i, (_, v) in enumerate(days))
    area = f"{L},{T + ph} {linea} {L + pw},{T + ph}"

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
           f'font-family="Segoe UI, Ubuntu, Helvetica, Arial, sans-serif">',
           '<defs><linearGradient id="a" x1="0" y1="0" x2="0" y2="1">'
           f'<stop offset="0" stop-color="{LINE}" stop-opacity="0.55"/>'
           f'<stop offset="1" stop-color="{LINE}" stop-opacity="0.03"/></linearGradient></defs>',
           f'<rect width="{W}" height="{H}" rx="8" fill="{BG}"/>',
           f'<text x="{W / 2}" y="34" text-anchor="middle" font-size="19" font-weight="600" fill="{TITLE}">'
           'Contributions (including the secret ones \U0001F92B)</text>',
           f'<text x="{W / 2}" y="55" text-anchor="middle" font-size="12" fill="{TEXT}">'
           f'last {DAYS} days · {totale} contributions</text>']

    for k in range(5):
        v = passo * k
        out.append(f'<line x1="{L}" y1="{y(v):.1f}" x2="{L + pw}" y2="{y(v):.1f}" stroke="{GRID}"/>')
        out.append(f'<text x="{L - 10}" y="{y(v) + 4:.1f}" text-anchor="end" font-size="11" fill="{TEXT}">{v}</text>')

    for i in range(0, n, max(1, n // 6)):
        d = days[i][0]
        out.append(f'<text x="{x(i):.1f}" y="{H - 16}" text-anchor="middle" font-size="11" fill="{TEXT}">'
                   f'{d:%b} {d.day}</text>')

    out.append(f'<polygon points="{area}" fill="url(#a)"/>')
    out.append(f'<polyline points="{linea}" fill="none" stroke="{LINE}" stroke-width="2" '
               'stroke-linejoin="round" stroke-linecap="round"/>')
    for i, (d, v) in enumerate(days):
        if v:
            out.append(f'<circle cx="{x(i):.1f}" cy="{y(v):.1f}" r="3.5" fill="{POINT}">'
                       f'<title>{d:%b} {d.day}: {v}</title></circle>')
    out.append("</svg>")
    return "\n".join(out)


if __name__ == "__main__":
    giorni = fetch_days()
    os.makedirs(os.path.dirname(OUT) or ".", exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(render(giorni))
    print(f"Scritto {OUT}: {len(giorni)} giorni, {sum(v for _, v in giorni)} contributi")
