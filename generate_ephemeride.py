from __future__ import annotations

import json
import os
import re
import smtplib
from datetime import date, datetime
from email.mime.text import MIMEText
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
from bs4 import BeautifulSoup
from jinja2 import Template


# ============================================================
# CONFIGURATION GÉNÉRALE
# ============================================================

ROOT = Path(__file__).parent

CFG = json.loads(
    (ROOT / "config.json").read_text(encoding="utf-8")
)

TZ = ZoneInfo(CFG["timezone"])
NOW = datetime.now(TZ)
TODAY = NOW.date()

MD = TODAY.strftime("%m-%d")
MONTH = TODAY.month
DAY = TODAY.day

FR_DAYS = [
    "lundi",
    "mardi",
    "mercredi",
    "jeudi",
    "vendredi",
    "samedi",
    "dimanche",
]

FR_MONTHS = [
    "janvier",
    "février",
    "mars",
    "avril",
    "mai",
    "juin",
    "juillet",
    "août",
    "septembre",
    "octobre",
    "novembre",
    "décembre",
]

HEADERS = {
    "User-Agent": (
        "EphemerideCannes/1.0 "
        "(personal daily ephemeris project)"
    )
}


# ============================================================
# OUTILS
# ============================================================

def get_json(url, params=None, timeout=20):
    """Effectue une requête HTTP et retourne la réponse JSON."""

    response = requests.get(
        url,
        params=params,
        headers=HEADERS,
        timeout=timeout,
    )

    response.raise_for_status()
    return response.json()


# ============================================================
# LEVER ET COUCHER DU SOLEIL
# ============================================================

def sun_times():
    """Récupère les heures du soleil et les convertit à Cannes."""

    try:
        data = get_json(
            "https://api.sunrise-sunset.org/json",
            params={
                "lat": CFG["latitude"],
                "lng": CFG["longitude"],
                "date": TODAY.isoformat(),
                "formatted": 0,
            },
        )["results"]

        def local_time(value):
            utc_datetime = datetime.fromisoformat(
                value.replace("Z", "+00:00")
            )

            return utc_datetime.astimezone(TZ).strftime(
                "%H h %M"
            )

        return (
            local_time(data["sunrise"]),
            local_time(data["sunset"]),
        )

    except Exception as exc:
        print(
            "Soleil : récupération impossible : "
            f"{exc}"
        )

        return "indisponible", "indisponible"


# ============================================================
# SAINT DU JOUR
# ============================================================

def saint_du_jour():
    """Récupère le saint principal du jour depuis Nominis."""

    try:
        data = get_json(
            "https://nominis.cef.fr/json/saintdujour.php",
            params={
                "jour": TODAY.day,
                "mois": TODAY.month,
                "annee": TODAY.year,
            },
        )

        saint = (
            data
            .get("response", {})
            .get("saintdujour", {})
            .get("nom", "")
            .strip()
        )

        if saint:
            return saint

    except Exception as exc:
        print(
            "Saint du jour : récupération impossible : "
            f"{exc}"
        )

    # Base locale de secours en cas d'indisponibilité de Nominis.
    saints_secours = {
        "01-01": "Sainte Marie, Mère de Dieu",
        "01-06": "Saint André Bessette",
        "02-14": "Saint Valentin",
        "03-17": "Saint Patrick",
        "05-01": "Saint Joseph travailleur",
        "06-24": "Saint Jean-Baptiste",
        "07-14": "Saint Camille de Lellis",
        "08-15": "Sainte Marie",
        "09-29": "Saint Michel",
        "11-01": "Tous les Saints",
        "11-11": "Saint Martin",
        "12-06": "Saint Nicolas",
        "12-07": "Saint Ambroise",
        "12-24": "Saint Charbel",
        "12-25": "Saint Emmanuel",
        "12-26": "Saint Étienne",
        "12-31": "Saint Sylvestre",
    }

    return saints_secours.get(
        MD,
        "le saint correspondant à cette date",
    )


def normaliser_saint(nom_saint):
    """
    Évite d'ajouter deux fois le mot Saint.

    Exemple :
    Saint Ambroise reste Saint Ambroise.
    Ambroise devient Saint Ambroise.
    """

    nom_saint = nom_saint.strip()

    prefixes = (
        "saint ",
        "sainte ",
        "saints ",
        "saintes ",
        "tous les saints",
        "bienheureux ",
        "bienheureuse ",
    )

    if nom_saint.lower().startswith(prefixes):
        return nom_saint

    return f"Saint {nom_saint}"


# ============================================================
# ÉVÉNEMENT HISTORIQUE
# ============================================================

def history_event():
    """Récupère un événement historique depuis Wikipédia."""

    try:
        url = (
            "https://fr.wikipedia.org/api/rest_v1/"
            f"feed/onthisday/events/{MONTH:02d}/{DAY:02d}"
        )

        events = get_json(url).get("events", [])

        if events:
            selected_event = events[
                TODAY.year % len(events)
            ]

            event_year = selected_event.get(
                "year",
                "",
            )

            event_text = selected_event.get(
                "text",
                "",
            ).strip()

            if event_text:
                event_text = event_text.rstrip(".")

                text = (
                    f"En {event_year}, "
                    f"{event_text}."
                )

                pages = selected_event.get(
                    "pages"
                ) or [{}]

                page_url = (
                    pages[0]
                    .get("content_urls", {})
                    .get("desktop", {})
                    .get("page", "")
                )

                return text, page_url

    except Exception as exc:
        print(
            "Événement historique : "
            f"récupération impossible : {exc}"
        )

    return (
        "Aucun événement historique n’a pu être récupéré.",
        "",
    )


# ============================================================
# JOURNÉES INTERNATIONALES DES NATIONS UNIES
# ============================================================

def un_celebrations():
    """
    Récupère les célébrations correspondant à la date du jour
    depuis la liste officielle des Nations Unies.

    Retourne une liste vide lorsqu'aucune célébration officielle
    n'est recensée ou lorsque la source est indisponible.
    """

    url = "https://www.un.org/fr/observances/list-days-weeks"

    month_codes = {
        1: "Jan",
        2: "Feb",
        3: "Mar",
        4: "Apr",
        5: "May",
        6: "Jun",
        7: "Jul",
        8: "Aug",
        9: "Sep",
        10: "Oct",
        11: "Nov",
        12: "Dec",
    }

    expected_date = (
        f"{TODAY.day:02d} "
        f"{month_codes[TODAY.month]}"
    )

    try:
        response = requests.get(
            url,
            headers=HEADERS,
            timeout=30,
        )

        response.raise_for_status()

        soup = BeautifulSoup(
            response.text,
            "html.parser",
        )

        celebrations_found = []

        # La page de l'ONU affiche les dates sous la forme
        # 07 Dec, 24 Jan, etc.
        date_pattern = re.compile(
            rf"^\s*{re.escape(expected_date)}\s*$",
            re.IGNORECASE,
        )

        date_nodes = soup.find_all(
            string=date_pattern
        )

        for date_node in date_nodes:
            celebration_link = None
            current_element = date_node.previous_element

            # Recherche du premier lien pertinent avant la date.
            for _ in range(150):
                if current_element is None:
                    break

                if getattr(
                    current_element,
                    "name",
                    None,
                ) == "a":
                    label = " ".join(
                        current_element.get_text(
                            " ",
                            strip=True,
                        ).split()
                    )

                    href = current_element.get(
                        "href",
                        "",
                    )

                    label_upper = label.upper()

                    is_resolution = (
                        "A/RES/" in label_upper
                        or "RES/" in label_upper
                        or "UNDOCS" in href.upper()
                        or "DOCS.UN.ORG" in href.upper()
                    )

                    if (
                        label
                        and href
                        and not is_resolution
                        and not label.startswith("(")
                    ):
                        celebration_link = current_element
                        break

                current_element = (
                    current_element.previous_element
                )

            if celebration_link:
                celebration_title = " ".join(
                    celebration_link.get_text(
                        " ",
                        strip=True,
                    ).split()
                )

                if (
                    celebration_title
                    and celebration_title
                    not in celebrations_found
                ):
                    celebrations_found.append(
                        celebration_title
                    )

        print(
            "Célébrations ONU : "
            f"{len(celebrations_found)} trouvée(s)"
        )

        return celebrations_found

    except Exception as exc:
        print(
            "Célébrations ONU : "
            f"récupération impossible : {exc}"
        )

        return []


# ============================================================
# ASTROLOGIE
# ============================================================

def zodiac(day_date: date):
    """Retourne l'emoji, le signe et le décan."""

    signs = [
        ((1, 20), (2, 18), "♒", "Verseau"),
        ((2, 19), (3, 20), "♓", "Poissons"),
        ((3, 21), (4, 19), "♈", "Bélier"),
        ((4, 20), (5, 20), "♉", "Taureau"),
        ((5, 21), (6, 20), "♊", "Gémeaux"),
        ((6, 21), (7, 22), "♋", "Cancer"),
        ((7, 23), (8, 22), "♌", "Lion"),
        ((8, 23), (9, 22), "♍", "Vierge"),
        ((9, 23), (10, 22), "♎", "Balance"),
        ((10, 23), (11, 21), "♏", "Scorpion"),
        ((11, 22), (12, 21), "♐", "Sagittaire"),
        ((12, 22), (1, 19), "♑", "Capricorne"),
    ]

    reference_year = 2000

    for start, end, emoji, sign_name in signs:
        start_month, start_day = start
        end_month, end_day = end

        if start_month == 12 and end_month == 1:
            start_date = date(
                reference_year,
                start_month,
                start_day,
            )

            end_date = date(
                reference_year + 1,
                end_month,
                end_day,
            )

            if day_date.month == 12:
                current_date = date(
                    reference_year,
                    day_date.month,
                    day_date.day,
                )

            else:
                current_date = date(
                    reference_year + 1,
                    day_date.month,
                    day_date.day,
                )

        else:
            start_date = date(
                reference_year,
                start_month,
                start_day,
            )

            end_date = date(
                reference_year,
                end_month,
                end_day,
            )

            current_date = date(
                reference_year,
                day_date.month,
                day_date.day,
            )

        if start_date <= current_date <= end_date:
            days_in_sign = (
                end_date - start_date
            ).days + 1

            position = (
                current_date - start_date
            ).days

            decan = min(
                3,
                (position * 3) // days_in_sign + 1,
            )

            return emoji, sign_name, decan

    return "♑", "Capricorne", 1


def decan_label(decan):
    """Retourne le libellé français du décan."""

    if decan == 1:
        return "1er décan"

    return f"{decan}e décan"


# ============================================================
# CHARGEMENT DES DONNÉES LOCALES
# ============================================================

dictons = json.loads(
    (ROOT / "data" / "dictons.json").read_text(
        encoding="utf-8"
    )
)


# ============================================================
# RÉCUPÉRATION DES INFORMATIONS DU JOUR
# ============================================================

sunrise, sunset = sun_times()
event, event_url = history_event()
emoji, sign, decan = zodiac(TODAY)

saint_original = saint_du_jour()
saint_formatted = normaliser_saint(
    saint_original
)

# La liste reste vide si aucune célébration officielle
# des Nations Unies n'est recensée.
celebrations_today = un_celebrations()

day_of_year = TODAY.timetuple().tm_yday

remaining = (
    date(TODAY.year, 12, 31) - TODAY
).days

full_date = (
    f"{FR_DAYS[TODAY.weekday()]} "
    f"{TODAY.day} "
    f"{FR_MONTHS[TODAY.month - 1]} "
    f"{TODAY.year}"
)

dicton_today = dictons.get(
    MD,
    dictons.get(
        "default",
        "Chaque jour apporte son enseignement.",
    ),
)

decan_text = decan_label(decan)


# ============================================================
# CONTEXTE POUR LA PAGE HTML
# ============================================================

ctx = {
    "title": CFG["site_title"],
    "full_date": full_date.capitalize(),
    "week": TODAY.isocalendar().week,
    "day_of_year": day_of_year,
    "remaining": remaining,
    "saint": saint_formatted,
    "dicton": dicton_today,
    "sunrise": sunrise,
    "sunset": sunset,
    "event": event,
    "event_url": event_url,
    "celebrations": celebrations_today,
    "emoji": emoji,
    "sign": sign,
    "decan": decan,
    "decan_text": decan_text,
    "city": CFG["ville"],
    "generated": NOW.strftime(
        "%d/%m/%Y à %H:%M"
    ),
}


# ============================================================
# GÉNÉRATION DE LA PAGE HTML
# ============================================================

TEMPLATE = Template(
    r"""
<!doctype html>
<html lang="fr">
<head>
    <meta charset="utf-8">

    <meta
        name="viewport"
        content="width=device-width, initial-scale=1"
    >

    <title>{{ title }}</title>

    <style>
        :root {
            color-scheme: light dark;
            --card: #fffaf2;
            --text: #2c261f;
            --accent: #99723e;
            --muted: #6d6255;
        }

        * {
            box-sizing: border-box;
        }

        body {
            margin: 0;
            font: 17px/1.55 system-ui, sans-serif;
            background: linear-gradient(
                145deg,
                #eee4d3,
                #f8f4ec
            );
            color: var(--text);
        }

        main {
            max-width: 760px;
            margin: auto;
            padding: 20px;
        }

        .hero {
            text-align: center;
            padding: 24px 12px;
        }

        .hero h1 {
            font-family: Georgia, serif;
            margin: 0.2rem;
            font-size: clamp(2rem, 7vw, 3.8rem);
        }

        .date {
            color: var(--accent);
            font-weight: 700;
        }

        .grid {
            display: grid;
            grid-template-columns:
                repeat(auto-fit, minmax(280px, 1fr));
            gap: 18px;
        }

        .card {
            background: var(--card);
            border: 1px solid #d9c8ac;
            border-radius: 18px;
            padding: 20px;
            box-shadow: 0 6px 20px #5c452016;
        }

        .card h2 {
            margin: 0 0 12px;
            font-size: 1.13rem;
        }

        .big {
            font-size: 1.35rem;
            font-weight: 700;
        }

        footer {
            text-align: center;
            color: var(--muted);
            padding: 24px;
        }

        a {
            color: var(--accent);
        }

        @media (prefers-color-scheme: dark) {
            :root {
                --card: #241e18;
                --text: #f2e8d8;
                --accent: #e0b878;
                --muted: #b6a995;
            }

            body {
                background: #17130f;
            }

            .card {
                border-color: #554735;
            }
        }
    </style>
</head>

<body>
    <main>
        <header class="hero">
            <div>ÉPHÉMÉRIDE DU JOUR</div>

            <h1>{{ full_date }}</h1>

            <p class="date">
                Semaine {{ week }} ·
                {{ day_of_year }}ᵉ jour de l’année
            </p>
        </header>

        <section class="grid">
            <article class="card">
                <h2>⌛ Compte à rebours</h2>

                <div class="big">
                    {{ remaining }}
                    jour{% if remaining != 1 %}s{% endif %}
                </div>

                <p>avant la fin de l’année</p>
            </article>

            <article class="card">
                <h2>🎉 Saint du jour</h2>

                <p>
                    Nous fêtons {{ saint }}
                </p>
            </article>

            <article class="card">
                <h2>💬 Dicton du jour</h2>

                <p>
                    « {{ dicton }} »
                </p>
            </article>

            <article class="card">
                <h2>🌅 Soleil à {{ city }}</h2>

                <p>
                    Lever : <b>{{ sunrise }}</b>
                    <br>
                    Coucher : <b>{{ sunset }}</b>
                </p>
            </article>

            <article class="card">
                <h2>📜 Événement historique</h2>

                <p>{{ event }}</p>

                {% if event_url %}
                    <a href="{{ event_url }}">
                        En savoir plus
                    </a>
                {% endif %}
            </article>

            {% if celebrations %}
                <article class="card">
                    <h2>
                        🥳 Que célèbre-t-on aujourd’hui ?
                    </h2>

                    <ul>
                        {% for celebration in celebrations %}
                            <li>{{ celebration }}</li>
                        {% endfor %}
                    </ul>
                </article>
            {% endif %}

            <article class="card">
                <h2>
                    {{ emoji }} Signe astrologique
                </h2>

                <p>
                    Les personnes nées ce jour sont du signe
                    du <b>{{ sign }}</b>, {{ decan_text }}.
                </p>
            </article>
        </section>

        <footer>
            Généré le {{ generated }} · Sources :
            Nominis, Nations Unies, Sunrise-Sunset
            et Wikipédia
        </footer>
    </main>
</body>
</html>
"""
)


out = TEMPLATE.render(**ctx)

docs = ROOT / "docs"
archives = docs / "archives"

archives.mkdir(
    parents=True,
    exist_ok=True,
)

(docs / "index.html").write_text(
    out,
    encoding="utf-8",
)

(
    archives / f"{TODAY.isoformat()}.html"
).write_text(
    out,
    encoding="utf-8",
)


# ============================================================
# MESSAGE TELEGRAM, WHATSAPP ET E-MAIL
# ============================================================

celebration_section = ""

if celebrations_today:
    celebration_text = " ; ".join(
        celebrations_today
    )

    celebration_section = (
        "\n"
        "🥳 Que célèbre-t-on aujourd’hui ? "
        f"{celebration_text}\n"
    )

summary = (
    "🌞 L’ÉPHÉMÉRIDE DU JOUR\n"
    "\n"
    f"📅 {ctx['full_date']}\n"
    f"Semaine {ctx['week']} • "
    f"{day_of_year}ᵉ jour de l’année\n"
    "\n"
    f"⌛ {remaining} "
    f"jour{'s' if remaining != 1 else ''} "
    "avant la fin de l’année\n"
    "\n"
    f"🎉 Nous fêtons {saint_formatted}\n"
    "\n"
    f"💬 Dicton du jour : "
    f"« {dicton_today} »\n"
    "\n"
    f"🌅 Soleil à {CFG['ville']}\n"
    f"Lever : {sunrise}\n"
    f"Coucher : {sunset}\n"
    "\n"
    f"📜 Événement historique : {event}\n"
    f"{celebration_section}"
    "\n"
    f"{emoji} Les personnes nées ce jour sont "
    f"du signe du {sign}, {decan_text}."
)


# ============================================================
# NOTIFICATION TELEGRAM
# ============================================================

telegram_token = os.getenv(
    "TELEGRAM_BOT_TOKEN",
    "",
).strip()

telegram_chat_id = os.getenv(
    "TELEGRAM_CHAT_ID",
    "",
).strip()

if telegram_token and telegram_chat_id:
    try:
        response = requests.post(
            (
                "https://api.telegram.org/"
                f"bot{telegram_token}/sendMessage"
            ),
            data={
                "chat_id": telegram_chat_id,
                "text": summary,
                "disable_web_page_preview": True,
            },
            timeout=30,
        )

        response.raise_for_status()
        print("Telegram: sent")

    except Exception as exc:
        print(f"Telegram: failed: {exc}")

else:
    print("Telegram: secrets not configured")


# ============================================================
# NOTIFICATION WHATSAPP CALLMEBOT
# ============================================================

phone = os.getenv(
    "CALLMEBOT_PHONE",
    "",
).strip()

callmebot_key = os.getenv(
    "CALLMEBOT_APIKEY",
    "",
).strip()

if phone and callmebot_key:
    try:
        response = requests.get(
            "https://api.callmebot.com/whatsapp.php",
            params={
                "phone": phone,
                "text": summary,
                "apikey": callmebot_key,
            },
            timeout=30,
        )

        response.raise_for_status()
        print("WhatsApp: sent")

    except Exception as exc:
        print(f"WhatsApp: failed: {exc}")

else:
    print("WhatsApp: secrets not configured")


# ============================================================
# E-MAIL DE SECOURS
# ============================================================

smtp_host = os.getenv(
    "SMTP_HOST",
    "",
).strip()

smtp_user = os.getenv(
    "SMTP_USER",
    "",
).strip()

smtp_password = os.getenv(
    "SMTP_PASSWORD",
    "",
).strip()

email_to = os.getenv(
    "EMAIL_TO",
    "",
).strip()

smtp_port = int(
    os.getenv(
        "SMTP_PORT",
        "587",
    )
)

if smtp_host and smtp_user and smtp_password and email_to:
    try:
        message = MIMEText(
            summary,
            "plain",
            "utf-8",
        )

        message["Subject"] = (
            f"Éphéméride - {ctx['full_date']}"
        )

        message["From"] = smtp_user
        message["To"] = email_to

        with smtplib.SMTP(
            smtp_host,
            smtp_port,
            timeout=30,
        ) as smtp:
            smtp.starttls()

            smtp.login(
                smtp_user,
                smtp_password,
            )

            smtp.send_message(message)

        print("Email: sent")

    except Exception as exc:
        print(f"Email: failed: {exc}")

else:
    print("Email: secrets not configured")