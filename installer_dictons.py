"""Installation sûre : ne remplace pas tout le générateur, sauvegarde l'existant."""
from pathlib import Path
import shutil, re, sys, py_compile
root=Path(__file__).resolve().parent
script=root/'generate_ephemeride.py'
if not script.exists():
    raise SystemExit('Placez installer_dictons.py à la racine du dépôt, à côté de generate_ephemeride.py')
s=script.read_text(encoding='utf-8')
if 'def dicton_du_jour():' in s:
    print('Priorité locale déjà configurée, aucune modification du script.')
else:
    original='dicton = dicton_depuis_mon_poeme() or dictons.get(MD, dictons.get("default", "Chaque jour apporte son enseignement."))'
    if original not in s:
        raise SystemExit('Version du générateur différente : modification automatique annulée. Aucun fichier modifié.')
    helper='''def dicton_du_jour():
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


'''
    changed=s.replace(original,'dicton = dicton_du_jour()')
    pos=changed.index('dicton = dicton_du_jour()')
    # helper must appear before the execution section and after source functions
    changed=changed[:pos]+helper+changed[pos:]
    temp=script.with_suffix('.tmp.py')
    temp.write_text(changed,encoding='utf-8')
    try:py_compile.compile(str(temp),doraise=True)
    except Exception:
        temp.unlink(missing_ok=True);raise
    backup=script.with_suffix('.py.backup')
    shutil.copy2(script,backup)
    temp.replace(script)
    print('Générateur mis à jour. Sauvegarde :',backup)
source=root/'data/dictons.json'
if not source.exists():
    raise SystemExit('data/dictons.json absent. Copiez le fichier fourni dans data avant de lancer cet installateur.')
print('Prêt : data/dictons.json local prioritaire, Mon-Poème en secours.')
