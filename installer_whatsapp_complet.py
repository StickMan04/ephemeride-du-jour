"""Corrige le formatage et le découpage des messages WhatsApp CallMeBot.
À exécuter à la racine du dépôt ephemeride-du-jour.
"""
from pathlib import Path
import re
import shutil
import py_compile

root = Path(__file__).resolve().parent
script = root / "generate_ephemeride.py"
if not script.exists():
    raise SystemExit("Fichier generate_ephemeride.py introuvable dans ce dossier.")
source = script.read_text(encoding="utf-8")
if "def envoyer_whatsapp_complet(" in source:
    raise SystemExit("Correction déjà installée. Aucune modification.")

start = source.find("# Optional WhatsApp channel.")
if start < 0:
    start = source.find("# NOTIFICATION WHATSAPP")
if start < 0:
    raise SystemExit("Section WhatsApp non reconnue. Aucun fichier modifié.")

end = source.find("# Optional backup email.", start)
if end < 0:
    end = source.find("# E-MAIL DE SECOURS", start)
if end < 0:
    raise SystemExit("Fin de la section WhatsApp introuvable. Aucun fichier modifié.")

replacement = '# WhatsApp CallMeBot : mise en gras et messages courts.\ndef convertir_html_whatsapp(message):\n    import html\n    import re\n    message = re.sub(r"<\\s*(?:b|strong)\\s*>(.*?)<\\s*/\\s*(?:b|strong)\\s*>",\n                     lambda m: "*" + html.unescape(m.group(1)) + "*", message, flags=re.I | re.S)\n    message = re.sub(r"<[^>]+>", "", message)\n    return html.unescape(message)\n\n\ndef decouper_whatsapp(message, taille=650):\n    sections = [part.strip() for part in message.split("\\n\\n") if part.strip()]\n    blocs, courant = [], ""\n    for section in sections:\n        morceaux = [section[i:i + taille] for i in range(0, len(section), taille)]\n        for morceau in morceaux:\n            tentative = courant + ("\\n\\n" if courant else "") + morceau\n            if courant and len(tentative) > taille:\n                blocs.append(courant)\n                courant = morceau\n            else:\n                courant = tentative\n    if courant:\n        blocs.append(courant)\n    return blocs\n\n\ndef envoyer_whatsapp_complet(message, phone, api_key):\n    import time\n    morceaux = decouper_whatsapp(convertir_html_whatsapp(message))\n    for index, morceau in enumerate(morceaux, 1):\n        texte = f"ÉPHÉMÉRIDE ({index}/{len(morceaux)})\\n\\n{morceau}" if len(morceaux) > 1 else morceau\n        reponse = requests.get(\n            "https://api.callmebot.com/whatsapp.php",\n            params={"phone": phone, "text": texte, "apikey": api_key}, timeout=35,\n        )\n        reponse.raise_for_status()\n        print(f"WhatsApp: partie {index}/{len(morceaux)} acceptée")\n        if index < len(morceaux):\n            time.sleep(5)\n\n\nphone = os.getenv("CALLMEBOT_PHONE", "").strip()\ncallmebot_key = os.getenv("CALLMEBOT_APIKEY", "").strip()\nif phone and callmebot_key:\n    try:\n        envoyer_whatsapp_complet(summary, phone, callmebot_key)\n    except Exception as exc:\n        print(f"WhatsApp: failed: {type(exc).__name__}: {exc}")\nelse:\n    print("WhatsApp: secrets not configured")\n\n\n'
new_source = source[:start] + replacement + source[end:]
tmp = root / "generate_ephemeride.validation.py"
tmp.write_text(new_source, encoding="utf-8")
try:
    py_compile.compile(str(tmp), doraise=True)
except Exception:
    tmp.unlink(missing_ok=True)
    raise
backup = root / "generate_ephemeride.py.backup_whatsapp"
shutil.copy2(script, backup)
tmp.replace(script)
print("Correction WhatsApp installée. Sauvegarde :", backup.name)
