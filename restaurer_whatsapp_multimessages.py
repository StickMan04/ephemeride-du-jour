"""Rétablit l'envoi WhatsApp complet en plusieurs parties, sans toucher à Telegram.
Copier ce fichier à la racine du dépôt puis lancer : py restaurer_whatsapp_multimessages.py
"""
from pathlib import Path
import shutil
import py_compile

root = Path(__file__).resolve().parent
script = root / 'generate_ephemeride.py'
if not script.is_file():
    raise SystemExit('ERREUR : placer ce fichier à côté de generate_ephemeride.py')
text = script.read_text(encoding='utf-8')

# Le script joint contient "# Optional WhatsApp channel." et
# "# Optional backup email.". Des versions précédentes contiennent
# également la fonction envoyer_whatsapp_complet.
start = text.find('# Optional WhatsApp channel.')
if start < 0:
    start = text.find('def convertir_html_whatsapp(')
if start < 0:
    start = text.find('def envoyer_whatsapp_complet(')
end = text.find('# Optional backup email.', max(0, start))
if start < 0 or end <= start:
    raise SystemExit('Section WhatsApp non reconnue. AUCUN fichier modifié.')

replacement = '''# WhatsApp CallMeBot : formatage natif et découpage fiable.
def convertir_html_whatsapp(message):
    import html
    import re
    message = re.sub(
        r"<\\s*(?:b|strong)\\s*>(.*?)<\\s*/\\s*(?:b|strong)\\s*>",
        lambda match: "*" + html.unescape(match.group(1)) + "*",
        message,
        flags=re.I | re.S,
    )
    return html.unescape(re.sub(r"<[^>]+>", "", message))


def decouper_whatsapp(message, taille=600):
    """Découpe entre rubriques, puis à la ligne si une rubrique est trop longue."""
    rubriques = [x.strip() for x in message.split("\\n\\n") if x.strip()]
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
                    tentative = bloc + ("\\n" if bloc else "") + sous_ligne
                    if bloc and len(tentative) > taille:
                        morceaux.append(bloc)
                        bloc = sous_ligne
                    else:
                        bloc = tentative
            if bloc:
                morceaux.append(bloc)
        for morceau in morceaux:
            tentative = courant + ("\\n\\n" if courant else "") + morceau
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
        prefixe = f"ÉPHÉMÉRIDE ({numero}/{total})\\n\\n" if total > 1 else ""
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


'''
new_text = text[:start] + replacement + text[end:]
tmp = root / 'generate_ephemeride.whatsapp_validation.py'
tmp.write_text(new_text, encoding='utf-8')
try:
    py_compile.compile(str(tmp), doraise=True)
except Exception:
    tmp.unlink(missing_ok=True)
    raise
backup = root / 'generate_ephemeride.py.backup_avant_whatsapp'
shutil.copy2(script, backup)
tmp.replace(script)
print('OK : WhatsApp multi-messages restauré, sauvegarde :', backup.name)
