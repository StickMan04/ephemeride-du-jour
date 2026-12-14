"""Corrige la sélection des fêtes sans remplacer les autres fonctionnalités.
Usage : py installer_fetes_francaises.py depuis la racine du dépôt.
"""
from pathlib import Path
import shutil
import py_compile
import json

root = Path(__file__).resolve().parent
script = root / 'generate_ephemeride.py'
calendar_file = root / 'data' / 'fetes_francaises.json'
if not script.is_file() or not calendar_file.is_file():
    raise SystemExit('Placez le script à la racine du dépôt et le JSON dans data/.')
calendar = json.loads(calendar_file.read_text(encoding='utf-8'))
assert calendar['12-14']['nom'] == 'Sainte Odile'
source = script.read_text(encoding='utf-8')
if 'def fete_francaise_du_jour(' in source:
    raise SystemExit('Correction déjà présente. Aucun changement.')

# Patch only the function retrieving saints and its formatting, leaving
# Telegram, WhatsApp, email, history, and website code unchanged.
start = source.find('def saint_du_jour():')
if start < 0:
    start = source.find('def saints():')
if start < 0:
    raise SystemExit('Fonction saint_du_jour/saints introuvable : aucune modification.')
end = source.find('\ndef ', start + 5)
if end < 0:
    raise SystemExit('Fin de fonction introuvable : aucune modification.')

replacement = '''def fete_francaise_du_jour():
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


'''
modified = source[:start] + replacement + source[end:]
# The existing normaliser_saint() may prepend Saint to fallback text.
# Make normalization idempotent and safe for an unavailable result.
for name in ('normaliser_saint', 'format_saint'):
    pos = modified.find(f'def {name}(')
    if pos < 0:
        continue
    finish = modified.find('\ndef ', pos + 5)
    if finish < 0:
        raise SystemExit(f'Fonction {name} sans fin reconnaissable : aucune modification.')
    new_fn = f'''def {name}(name):
    """Conserve le titre fourni et n'invente jamais un saint."""
    if not isinstance(name, str) or not name.strip():
        return "Fête du jour temporairement indisponible"
    name = name.strip()
    prefixes = ("saint ", "sainte ", "saints ", "saintes ", "tous les saints", "bienheureux ", "bienheureuse ")
    if name.lower().startswith(prefixes) or "indisponible" in name.lower():
        return name
    return "Saint " + name


'''
    modified = modified[:pos] + new_fn + modified[finish:]

validation = root / 'generate_ephemeride.fetes_validation.py'
validation.write_text(modified, encoding='utf-8')
try:
    py_compile.compile(str(validation), doraise=True)
except Exception:
    validation.unlink(missing_ok=True)
    raise
backup = root / 'generate_ephemeride.py.backup_fetes'
shutil.copy2(script, backup)
validation.replace(script)
print('Correction installée. Sauvegarde :', backup.name)
print('14 décembre : Sainte Odile. Autres dates : calendrier local si présent, Nominis en secours.')
