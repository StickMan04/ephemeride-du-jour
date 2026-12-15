from __future__ import annotations

import json
import html as html_lib
import random
import os
import re
import smtplib
from datetime import date, datetime, timedelta
from email.mime.text import MIMEText
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
from bs4 import BeautifulSoup
from jinja2 import Template

ROOT = Path(__file__).parent
CFG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
TZ = ZoneInfo(CFG["timezone"])
NOW = datetime.now(TZ)
TODAY = NOW.date()
MD = TODAY.strftime("%m-%d")
FR_DAYS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
FR_MONTHS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
HEADERS = {"User-Agent": "EphemerideCannes/2.0 (personal project; contact via repository)"}


def get_json(url, params=None, timeout=30):
    response = requests.get(url, params=params, headers=HEADERS, timeout=timeout)
    response.raise_for_status()
    return response.json()


def format_duration(seconds):
    hours, remainder = divmod(int(seconds), 3600)
    minutes = remainder // 60
    return f"{hours:02d} h {minutes:02d} min"


def format_daylight_difference(seconds):
    seconds = int(round(seconds))
    if seconds == 0:
        return "Durée identique à la veille"
    sign = "+" if seconds > 0 else "−"
    minutes, remaining_seconds = divmod(abs(seconds), 60)
    if minutes and remaining_seconds:
        value = f"{minutes} min {remaining_seconds:02d} s"
    elif minutes:
        value = f"{minutes} min"
    else:
        value = f"{remaining_seconds} s"
    return f"{sign} {value} par rapport à la veille"


def moon_phase_from_illumination(today_value, tomorrow_value):
    """Détermine la phase selon l'illumination et son évolution."""
    today_value = float(today_value)
    tomorrow_value = float(tomorrow_value)
    growing = tomorrow_value > today_value
    if today_value <= 0.5:
        return "Nouvelle lune"
    if today_value >= 99.5:
        return "Pleine lune"
    if 47 <= today_value <= 53:
        return "Premier quartier" if growing else "Dernier quartier"
    if growing:
        return "Premier croissant" if today_value < 50 else "Lune gibbeuse croissante"
    return "Dernier croissant" if today_value < 50 else "Lune gibbeuse décroissante"


def moon_phase_emoji(phase):
    return {
        "Nouvelle lune": "🌑",
        "Premier croissant": "🌒",
        "Premier quartier": "🌓",
        "Lune gibbeuse croissante": "🌔",
        "Pleine lune": "🌕",
        "Lune gibbeuse décroissante": "🌖",
        "Dernier quartier": "🌗",
        "Dernier croissant": "🌘",
    }.get(phase, "🌙")


def sun_and_moon_data():
    yesterday = TODAY - timedelta(days=1)
    tomorrow = TODAY + timedelta(days=1)

    def fetch(day):
        return get_json(
            "https://api.sunrise-sunset.org/v2",
            params={
                "lat": CFG["latitude"],
                "lng": CFG["longitude"],
                "date": day.isoformat(),
                "tz": CFG["timezone"],
            },
        )

    try:
        today_data = fetch(TODAY)
        yesterday_data = fetch(yesterday)
        tomorrow_data = fetch(tomorrow)
        today_length = int(today_data["day_length"])
        yesterday_length = int(yesterday_data["day_length"])
        today_moon = float(today_data.get("moon_illumination", 0))
        tomorrow_moon = float(tomorrow_data.get("moon_illumination", 0))
        phase = moon_phase_from_illumination(today_moon, tomorrow_moon)
        return {
            "sunrise": datetime.fromisoformat(today_data["sunrise"]).strftime("%H h %M"),
            "sunset": datetime.fromisoformat(today_data["sunset"]).strftime("%H h %M"),
            "zenith": datetime.fromisoformat(today_data["solar_noon"]).strftime("%H h %M"),
            "day_length": format_duration(today_length),
            "daylight_difference": format_daylight_difference(today_length - yesterday_length),
            "moon_phase": phase,
            "moon_emoji": moon_phase_emoji(phase),
            "moon_percentage": today_moon,
        }
    except Exception as exc:
        print(f"Soleil/Lune: failed: {exc}")
        return {
            "sunrise": "indisponible",
            "sunset": "indisponible",
            "zenith": "indisponible",
            "day_length": "indisponible",
            "daylight_difference": "comparaison indisponible",
            "moon_phase": "indisponible",
            "moon_emoji": "🌙",
            "moon_percentage": 0.0,
        }


def fete_francaise_du_jour():
    """Fête civile française prioritaire, Nominis en secours."""
    import json
    import time
    from pathlib import Path

    path = ROOT / "data" / "fetes_francaises.json"
    try:
        records = json.loads(path.read_text(encoding="utf-8"))
        entry = records.get(MD, {})
        name = entry.get("nom", "") if isinstance(entry, dict) else entry
        if isinstance(name, str) and name.strip():
            print("Fête du jour: calendrier français local")
            return name.strip()
    except (OSError, ValueError, TypeError) as exc:
        print(f"Fête du jour: base locale indisponible: {type(exc).__name__}")

    for attempt in range(3):
        try:
            response = get_json(
                "https://nominis.cef.fr/json/saintdujour.php",
                params={"jour": TODAY.day, "mois": TODAY.month, "annee": TODAY.year},
                timeout=20,
            )
            name = response.get("response", {}).get("saintdujour", {}).get("nom", "")
            if isinstance(name, str) and name.strip():
                print("Fête du jour: Nominis (secours liturgique)")
                return name.strip()
            print("Fête du jour: réponse Nominis sans nom")
        except Exception as exc:
            print(f"Fête du jour: tentative Nominis {attempt+1}/3: {type(exc).__name__}")
        if attempt < 2:
            time.sleep(3)

    print("Fête du jour: toutes les sources indisponibles")
    return "Fête du jour temporairement indisponible"


def saint_du_jour():
    return fete_francaise_du_jour()


def saints():
    return fete_francaise_du_jour()



def normaliser_saint(name):
    """Conserve le titre fourni et n'invente jamais un saint."""
    if not isinstance(name, str) or not name.strip():
        return "Fête du jour temporairement indisponible"
    name = name.strip()
    prefixes = ("saint ", "sainte ", "saints ", "saintes ", "tous les saints", "bienheureux ", "bienheureuse ")
    if name.lower().startswith(prefixes) or "indisponible" in name.lower():
        return name
    return "Saint " + name



def history_event():
    """Priorité à la sélection éditoriale de Wikipédia, puis API générale."""
    page = (
        "https://fr.wikipedia.org/wiki/Wikipédia:Éphéméride/"
        f"{TODAY.day}_{FR_MONTHS[TODAY.month - 1]}"
    )
    try:
        response = requests.get(page, headers=HEADERS, timeout=20)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")
        body = soup.select_one(".mw-parser-output") or soup
        events = []
        for li in body.find_all("li"):
            text = " ".join(li.get_text(" ", strip=True).split())
            match = re.match(r"^(\d{3,4})\s*:\s*(.+)", text)
            if not match:
                continue
            year = int(match.group(1))
            description = re.sub(r"\s*\(photo\)\.?$", "", match.group(2), flags=re.I).strip().rstrip(".")
            if year > TODAY.year - 20 or not (25 <= len(description) <= 450):
                continue
            link = page
            for a in li.find_all("a", href=True):
                href = a["href"]
                if href.startswith("/wiki/") and not re.match(r"^\d{3,4}$", a.get_text(strip=True)):
                    link = "https://fr.wikipedia.org" + href
                    break
            events.append((year, description, link))
        if events:
            # Choix stable, éditorialement présélectionné. Rotation annuelle.
            year, description, link = events[TODAY.year % len(events)]
            print(f"Histoire: sélection éditoriale Wikipédia ({year})")
            return f"En {year}, {description}.", link
        print("Histoire: sélection éditoriale indisponible ou vide")
    except Exception as exc:
        print(f"Histoire: sélection éditoriale inaccessible: {type(exc).__name__}")

    # Repli : API générale, avec filtre d'ancienneté et exclusions simples.
    try:
        url = f"https://fr.wikipedia.org/api/rest_v1/feed/onthisday/events/{TODAY.month:02d}/{TODAY.day:02d}"
        items = get_json(url).get("events", [])
        candidates = []
        for item in items:
            year = item.get("year")
            text = item.get("text", "").strip().rstrip(".")
            if not isinstance(year, int) or year > TODAY.year - 20 or len(text) < 45:
                continue
            if re.search(r"\b(annonce|déclare|tweet|réseaux sociaux)\b", text, re.I):
                continue
            pages = item.get("pages") or [{}]
            link = pages[0].get("content_urls", {}).get("desktop", {}).get("page", "")
            candidates.append((year, text, link))
        if candidates:
            year, text, link = candidates[TODAY.year % len(candidates)]
            print(f"Histoire: repli API Wikipédia ({year})")
            return f"En {year}, {text}.", link
    except Exception as exc:
        print(f"Histoire: repli API inaccessible: {type(exc).__name__}")
    return "Aucun événement historique vérifié disponible aujourd’hui.", ""


def extraire_celebrations_onu(html_source, jour, mois):
    """Extrait les titres, jamais les numéros de résolutions ONU/UNESCO."""
    soup = BeautifulSoup(html_source, "html.parser")
    for element in soup(["script", "style", "nav", "footer"]):
        element.decompose()
    months = {1: "Jan", 2: "Feb", 3: "Mar", 4: "Apr", 5: "May", 6: "Jun",
              7: "Jul", 8: "Aug", 9: "Sep", 10: "Oct", 11: "Nov", 12: "Dec"}
    target = f"{jour:02d} {months[mois]}"
    lines = [" ".join(line.split()) for line in soup.get_text("\n", strip=True).splitlines()]
    lines = [line for line in lines if line]
    date_pattern = re.compile(r"^\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)$", re.I)
    title_pattern = re.compile(r"^(?:Journée|Semaine|Année)\s+(?:internationale?|mondiale?|des?|de|du|d['’]|pour|contre|\u00ab)", re.I)
    document_pattern = re.compile(r"^(?:A/RES/|RES/|\d+\s*C/\d+|\d+/\d+|\(?\s*(?:A/RES|ECOSOC|UNESCO))", re.I)
    results = []
    for i, line in enumerate(lines):
        if line.lower() != target.lower():
            continue
        # Un titre peut être du texte simple, suivi d'une résolution cliquable.
        # Ne pas choisir le premier lien rencontré en remontant.
        for previous in reversed(lines[max(0, i - 12):i]):
            if date_pattern.fullmatch(previous):
                break
            if document_pattern.match(previous) or previous in ("(", ")", "[UNESCO]", "[ONU]"):
                continue
            candidate = previous.strip(" ([)")
            candidate = re.sub(r"\s*\[(?:UNESCO|ONU)\]\s*$", "", candidate, flags=re.I).strip()
            if title_pattern.match(candidate) and len(candidate) >= 18:
                if candidate not in results:
                    results.append(candidate)
                break
    return results


def un_celebrations():
    url = "https://www.un.org/fr/observances/list-days-weeks"
    try:
        response = requests.get(url, headers=HEADERS, timeout=30)
        response.raise_for_status()
        found = extraire_celebrations_onu(response.text, TODAY.day, TODAY.month)
        print(f"Célébrations ONU: {len(found)} titre(s) valide(s)")
        return found
    except Exception as exc:
        print(f"Célébrations ONU: récupération impossible: {type(exc).__name__}: {exc}")
        return []


def zodiac(day_date):
    signs = [
        ((1, 20), (2, 18), "♒", "Verseau"), ((2, 19), (3, 20), "♓", "Poissons"),
        ((3, 21), (4, 19), "♈", "Bélier"), ((4, 20), (5, 20), "♉", "Taureau"),
        ((5, 21), (6, 20), "♊", "Gémeaux"), ((6, 21), (7, 22), "♋", "Cancer"),
        ((7, 23), (8, 22), "♌", "Lion"), ((8, 23), (9, 22), "♍", "Vierge"),
        ((9, 23), (10, 22), "♎", "Balance"), ((10, 23), (11, 21), "♏", "Scorpion"),
        ((11, 22), (12, 21), "♐", "Sagittaire"), ((12, 22), (1, 19), "♑", "Capricorne"),
    ]
    reference_year = 2000
    for start, end, emoji, name in signs:
        if start[0] == 12:
            start_date = date(reference_year, *start)
            end_date = date(reference_year + 1, *end)
            current = date(reference_year if day_date.month == 12 else reference_year + 1, day_date.month, day_date.day)
        else:
            start_date = date(reference_year, *start)
            end_date = date(reference_year, *end)
            current = date(reference_year, day_date.month, day_date.day)
        if start_date <= current <= end_date:
            span = (end_date - start_date).days + 1
            decan = min(3, ((current - start_date).days * 3) // span + 1)
            return emoji, name, decan
    return "♑", "Capricorne", 1


def decan_label(value):
    return "1er décan" if value == 1 else f"{value}e décan"


def load_json_file(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"Lecture {path.name}: failed: {exc}")
        return default



# Sources éditoriales facultatives : une indisponibilité n'empêche pas l'envoi.
MON_POEME = "https://www.mon-poeme.fr/dicton-du-jour/"
WIKISOURCE = "https://fr.wikisource.org/wiki/Quelque_six_mille_proverbes/Proverbes_fran%C3%A7ais"
CURIOSITES = "https://www.365curiosites.com/toutes-les-pepites/"


def dicton_depuis_mon_poeme():
    """Lit un court dicton associé au jour si la page est accessible."""
    try:
        r = requests.get(MON_POEME, headers=HEADERS, timeout=12)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")
        # La page liste les dates par rubrique (ex. « Le dicton du 8 décembre »).
        day_pattern = re.compile(rf"\b{TODAY.day}(?:er)?\s+{FR_MONTHS[TODAY.month-1]}\b", re.I)
        for tag in soup.find_all(["h2", "h3", "h4", "strong", "b"]):
            title = tag.get_text(" ", strip=True)
            if "dicton" not in title.lower() or not day_pattern.search(title):
                continue
            for node in tag.next_elements:
                if getattr(node, "name", None) in ("h2", "h3", "h4") and node is not tag:
                    break
                if getattr(node, "name", None) in ("p", "li"):
                    text = " ".join(node.get_text(" ", strip=True).split())
                    if 15 <= len(text) <= 190 and "dicton" not in text.lower():
                        return text
    except Exception as exc:
        print(f"Dicton Mon-Poème indisponible : {type(exc).__name__}")
    return None


def proverbe_depuis_wikisource():
    """Sélection stable d'un proverbe bref issu du recueil ancien."""
    try:
        r = requests.get(WIKISOURCE, headers=HEADERS, timeout=12)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")
        body = soup.select_one(".mw-parser-output") or soup
        options = []
        for li in body.select("li"):
            text = " ".join(li.get_text(" ", strip=True).split())
            text = re.sub(r"^\d+\.\s*", "", text)
            if 20 <= len(text) <= 115 and not text.startswith(("Cf.", "Catégorie", "Modifier")):
                options.append(text)
        if options:
            return options[TODAY.timetuple().tm_yday % len(options)]
    except Exception as exc:
        print(f"Proverbes Wikisource indisponibles : {type(exc).__name__}")
    return None


def curiosite_du_jour():
    """Curiosités rédigées localement ; pas de reprise de textes tiers."""
    entries = json.loads((ROOT / "data" / "curiosites.json").read_text(encoding="utf-8"))
    return entries[(TODAY.timetuple().tm_yday - 1) % len(entries)]


def escape(value):
    return html_lib.escape(str(value), quote=False)


dictons = load_json_file(ROOT / "data" / "dictons.json", {"default": "Chaque jour apporte son enseignement."})
proverbes = load_json_file(ROOT / "data" / "proverbes.json", {"default": "À chaque jour suffit sa peine."})

astro = sun_and_moon_data()
event, event_url = history_event()
saint = normaliser_saint(saint_du_jour())
celebrations = un_celebrations()
zodiac_emoji, sign, decan = zodiac(TODAY)
full_date = f"{FR_DAYS[TODAY.weekday()]} {TODAY.day} {FR_MONTHS[TODAY.month - 1]} {TODAY.year}".capitalize()
day_of_year = TODAY.timetuple().tm_yday
remaining = (date(TODAY.year, 12, 31) - TODAY).days
def dicton_du_jour():
    """Base locale d'abord ; Mon-Poème seulement en secours."""
    value = dictons.get(MD)
    if isinstance(value, dict):
        value = value.get("texte")
    if isinstance(value, str) and value.strip():
        print("Dicton: base locale")
        return value.strip()
    print("Dicton: secours Mon-Poème")
    fallback = dicton_depuis_mon_poeme()
    if isinstance(fallback, str) and fallback.strip():
        return fallback.strip()
    return "Chaque jour apporte son enseignement."


dicton = dicton_du_jour()
# La base locale est prioritaire. Wikisource n'est consulté qu'en secours.
def proverbe_du_jour():
    entree = proverbes.get(MD)
    if isinstance(entree, dict):
        entree = entree.get("texte", "")
    if isinstance(entree, str) and entree.strip():
        print("Proverbe: base locale")
        return entree.strip()

    print("Proverbe: entrée locale absente ou invalide, tentative Wikisource")
    secours = proverbe_depuis_wikisource()
    if isinstance(secours, str) and secours.strip():
        print("Proverbe: secours Wikisource")
        return secours.strip()

    print("Proverbe: secours final")
    return "À chaque jour suffit sa peine."


proverbe = proverbe_du_jour()
def curiosite_documentee_du_jour():
    path = ROOT / "data" / "curiosites_documentees.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        entry = data.get(MD, {})
        if entry.get("texte") and entry.get("url"):
            print("Curiosité: base documentée locale")
            return entry["texte"]
    except (OSError, ValueError, TypeError) as exc:
        print(f"Curiosité documentée indisponible: {exc}")
    print("Curiosité: base existante de secours")
    return curiosite_du_jour()


curiosite = curiosite_documentee_du_jour()
moon_percentage_text = f"{astro['moon_percentage']:.2f}".replace(".", ",")

ctx = {
    "title": CFG.get("site_title", "L'Éphéméride du jour"),
    "full_date": full_date,
    "week": TODAY.isocalendar().week,
    "day_of_year": day_of_year,
    "remaining": remaining,
    "saint": saint,
    "dicton": dicton,
    "proverbe": proverbe,
    "curiosite": curiosite,
    "city": CFG["ville"],
    "event": event,
    "event_url": event_url,
    "celebrations": celebrations,
    "zodiac_emoji": zodiac_emoji,
    "sign": sign,
    "decan_text": decan_label(decan),
    "moon_percentage_text": moon_percentage_text,
    "generated": NOW.strftime("%d/%m/%Y à %H:%M"),
    **astro,
}

TEMPLATE = Template(r'''<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{{ title }}</title>
<style>
:root{color-scheme:light dark;--card:#fffaf2;--text:#2c261f;--accent:#99723e;--muted:#6d6255}*{box-sizing:border-box}body{margin:0;font:17px/1.55 system-ui,sans-serif;background:linear-gradient(145deg,#eee4d3,#f8f4ec);color:var(--text)}main{max-width:760px;margin:auto;padding:20px}.hero{text-align:center;padding:24px 12px}.hero h1{font-family:Georgia,serif;margin:.2rem;font-size:clamp(2rem,7vw,3.8rem)}.date{color:var(--accent);font-weight:700}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:18px}.card{background:var(--card);border:1px solid #d9c8ac;border-radius:18px;padding:20px;box-shadow:0 6px 20px #5c452016}.card h2{margin:0 0 12px;font-size:1.13rem}.big{font-size:1.35rem;font-weight:700}.source{font-size:.86rem;color:var(--muted)}footer{text-align:center;color:var(--muted);padding:24px}a{color:var(--accent)}@media(prefers-color-scheme:dark){:root{--card:#241e18;--text:#f2e8d8;--accent:#e0b878;--muted:#b6a995}body{background:#17130f}.card{border-color:#554735}}
</style></head><body><main>
<header class="hero"><div>ÉPHÉMÉRIDE DU JOUR</div><h1>{{ full_date }}</h1><p class="date">Semaine {{ week }} · {{ day_of_year }}ᵉ jour de l’année</p></header>
<section class="grid">
<article class="card"><h2>⌛ Compte à rebours</h2><div class="big">{{ remaining }} jour{% if remaining != 1 %}s{% endif %}</div><p>avant la fin de l’année</p></article>
<article class="card"><h2>🎉 Fêtes et saints</h2><p><strong>Nous fêtons :</strong> {{ saint }}</p></article>
<article class="card"><h2>💬 Dicton du jour</h2><p><strong>Dicton du jour :</strong> « {{ dicton }} »</p></article>
<article class="card"><h2>📖 Proverbe du jour</h2><p><strong>Proverbe du jour :</strong> « {{ proverbe }} »</p></article>
<article class="card"><h2>🌅 Soleil à {{ city }}</h2><p>🌅 &nbsp;Lever : {{ sunrise }}<br>🌇 &nbsp;Coucher : {{ sunset }}<br><strong>Durée d’ensoleillement :</strong> {{ day_length }}<br><strong>Zénith :</strong> {{ zenith }}<br><span class="source">{{ daylight_difference }}</span></p></article>
<article class="card"><h2>🌙 Phase lunaire</h2><p><strong>Phase lunaire :</strong> {{ moon_emoji }} {{ moon_phase }}<br>Pleine à : <b>{{ moon_percentage_text }} %</b></p></article>
<article class="card"><h2>📜 Événement historique</h2><p><strong>Événement historique :</strong> {{ event }}</p>{% if event_url %}<a href="{{ event_url }}">En savoir plus</a>{% endif %}</article>
{% if celebrations %}<article class="card"><h2>🥳 Que célèbre-t-on aujourd’hui ?</h2><ul>{% for item in celebrations %}<li>{{ item }}</li>{% endfor %}</ul></article>{% endif %}
<article class="card"><h2>🧠 Curiosité du jour</h2><p><strong>Curiosité du jour :</strong> {{ curiosite }}</p></article>
<article class="card"><h2>{{ zodiac_emoji }} Signe astrologique</h2><p><strong>Les personnes nées ce jour sont du signe du :</strong> {{ sign }}, {{ decan_text }}.</p></article>
</section><footer>Généré le {{ generated }} · Sources : Nominis, Nations Unies, Sunrise-Sunset.org et Wikipédia</footer>
</main></body></html>''')

html = TEMPLATE.render(**ctx)
docs = ROOT / "docs"
archives = docs / "archives"
archives.mkdir(parents=True, exist_ok=True)
(docs / "index.html").write_text(html, encoding="utf-8")
(archives / f"{TODAY.isoformat()}.html").write_text(html, encoding="utf-8")

celebration_section = ""
if celebrations:
    celebration_section = "\n🥳 Que célèbre-t-on aujourd’hui ? " + " ; ".join(celebrations) + "\n"

# HTML Telegram : uniquement les libellés en gras, jamais les valeurs.
celebration_section = ""
if celebrations:
    celebration_section = "\n🥳 <b>Que célèbre-t-on aujourd’hui ?</b> " + escape(" ; ".join(celebrations)) + "\n"

summary = (
    f"🌞 L’ÉPHÉMÉRIDE DU JOUR\n\n📅 {escape(full_date)}\n"
    f"Semaine {TODAY.isocalendar().week} • {day_of_year}ᵉ jour de l’année\n\n"
    f"⌛ {remaining} jours avant la fin de l’année\n\n"
    f"🎉 <b>Nous fêtons :</b> {escape(saint)}\n\n"
    f"💬 <b>Dicton du jour :</b> « {escape(dicton)} »\n\n"
    f"📖 <b>Proverbe du jour :</b> « {escape(proverbe)} »\n\n"
    f"☀️ <b>Soleil à {escape(CFG['ville'])} :</b>\n"
    f"    🌅 Lever : {escape(astro['sunrise'])}\n"
    f"    🌇 Coucher : {escape(astro['sunset'])}\n"
    f"<b>Durée d’ensoleillement :</b> {escape(astro['day_length'])}\n"
    f"{escape(astro['daylight_difference'])}\n"
    f"<b>Zénith :</b> {escape(astro['zenith'])}\n\n"
    f"🌙 <b>Phase lunaire :</b> {astro['moon_emoji']} {escape(astro['moon_phase'])}\n"
    f"Pleine à : {moon_percentage_text} %\n\n"
    f"📜 <b>Événement historique :</b> {escape(event)}\n"
    f"{celebration_section}\n"
    f"🧠 <b>Curiosité du jour :</b> {escape(curiosite)}\n\n"
    f"{zodiac_emoji} <b>Les personnes nées ce jour sont du signe du :</b> "
    f"{escape(sign)}, {escape(decan_label(decan))}."
)

# Pour les autres canaux, convertir le HTML en texte lisible.
plain_summary = BeautifulSoup(summary, "html.parser").get_text()

# Telegram is the primary channel. A configured failure stops the workflow visibly.
telegram_token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
telegram_chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
print(f"Telegram configuration: token={'present' if telegram_token else 'absent'}, chat_id={'present' if telegram_chat_id else 'absent'}")
if telegram_token and telegram_chat_id:
    response = requests.post(
        f"https://api.telegram.org/bot{telegram_token}/sendMessage",
        json={"chat_id": telegram_chat_id, "text": summary, "parse_mode": "HTML", "disable_web_page_preview": True},
        timeout=30,
    )
    if not response.ok:
        try:
            description = response.json().get("description", response.text)
        except ValueError:
            description = response.text
        raise RuntimeError(f"Telegram HTTP {response.status_code}: {description}")
    print("Telegram: sent successfully")
else:
    print("Telegram: secrets not configured")

# WhatsApp CallMeBot : formatage natif et découpage fiable.
def convertir_html_whatsapp(message):
    import html
    import re
    message = re.sub(
        r"<\s*(?:b|strong)\s*>(.*?)<\s*/\s*(?:b|strong)\s*>",
        lambda match: "*" + html.unescape(match.group(1)) + "*",
        message,
        flags=re.I | re.S,
    )
    return html.unescape(re.sub(r"<[^>]+>", "", message))


def decouper_whatsapp(message, taille=600):
    """Découpe entre rubriques, puis à la ligne si une rubrique est trop longue."""
    rubriques = [x.strip() for x in message.split("\n\n") if x.strip()]
    parties = []
    courant = ""
    for rubrique in rubriques:
        if len(rubrique) <= taille:
            morceaux = [rubrique]
        else:
            morceaux = []
            bloc = ""
            for ligne in rubrique.splitlines():
                sous_lignes = [ligne[i:i + taille] for i in range(0, len(ligne), taille)] or [""]
                for sous_ligne in sous_lignes:
                    tentative = bloc + ("\n" if bloc else "") + sous_ligne
                    if bloc and len(tentative) > taille:
                        morceaux.append(bloc)
                        bloc = sous_ligne
                    else:
                        bloc = tentative
            if bloc:
                morceaux.append(bloc)
        for morceau in morceaux:
            tentative = courant + ("\n\n" if courant else "") + morceau
            if courant and len(tentative) > taille:
                parties.append(courant)
                courant = morceau
            else:
                courant = tentative
    if courant:
        parties.append(courant)
    return parties


def envoyer_whatsapp_complet(message, phone, api_key):
    import time
    texte = convertir_html_whatsapp(message)
    morceaux = decouper_whatsapp(texte)
    total = len(morceaux)
    print(f"WhatsApp: {len(texte)} caractères, {total} parties")
    for numero, contenu in enumerate(morceaux, 1):
        prefixe = f"ÉPHÉMÉRIDE ({numero}/{total})\n\n" if total > 1 else ""
        response = requests.get(
            "https://api.callmebot.com/whatsapp.php",
            params={"phone": phone, "text": prefixe + contenu, "apikey": api_key},
            timeout=35,
        )
        response.raise_for_status()
        print(f"WhatsApp: partie {numero}/{total} acceptée par CallMeBot")
        if numero < total:
            time.sleep(5)
    print("WhatsApp: toutes les parties transmises (livraison à vérifier)")


phone = os.getenv("CALLMEBOT_PHONE", "").strip()
callmebot_key = os.getenv("CALLMEBOT_APIKEY", "").strip()
if phone and callmebot_key:
    try:
        envoyer_whatsapp_complet(summary, phone, callmebot_key)
    except Exception as exc:
        print(f"WhatsApp: failed: {type(exc).__name__}: {exc}")
else:
    print("WhatsApp: secrets not configured")


# Optional backup email. Supports comma-separated recipients.
smtp_host = os.getenv("SMTP_HOST", "").strip()
smtp_user = os.getenv("SMTP_USER", "").strip()
smtp_password = os.getenv("SMTP_PASSWORD", "").strip()
email_to = os.getenv("EMAIL_TO", "").strip()
smtp_port = int(os.getenv("SMTP_PORT") or "587")
if smtp_host and smtp_user and smtp_password and email_to:
    recipients = [item.strip() for item in email_to.split(",") if item.strip()]
    try:
        message = MIMEText(plain_summary, "plain", "utf-8")
        message["Subject"] = f"Éphéméride - {full_date}"
        message["From"] = smtp_user
        message["To"] = ", ".join(recipients)
        with smtplib.SMTP(smtp_host, smtp_port, timeout=30) as smtp:
            smtp.starttls()
            smtp.login(smtp_user, smtp_password)
            smtp.send_message(message, to_addrs=recipients)
        print("Email: sent")
    except Exception as exc:
        print(f"Email: failed: {exc}")
else:
    print("Email: secrets not configured")
