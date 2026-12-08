from pathlib import Path
import shutil, py_compile, json
root=Path(__file__).resolve().parent
script=root/'generate_ephemeride.py'
base=root/'data/curiosites_documentees.json'
if not script.exists() or not base.exists():
    raise SystemExit('Fichiers requis absents : generate_ephemeride.py et data/curiosites_documentees.json')
records=json.loads(base.read_text(encoding='utf-8'))
if len(records)!=366 or not all(v.get('texte') and v.get('url') for v in records.values()):
    raise SystemExit('La base doit contenir 366 entrées non vides avec référence.')
s=script.read_text(encoding='utf-8')
if 'def curiosite_documentee_du_jour():' in s:
    print('Générateur déjà adapté.')
else:
    target='curiosite = curiosite_du_jour()'
    if target not in s:
        raise SystemExit('Structure du générateur non reconnue : aucune modification. Transmettre le script actuel pour adaptation.')
    helper='''def curiosite_documentee_du_jour():
    """Base documentée locale, ancienne base en secours."""
    try:
        path = ROOT / "data" / "curiosites_documentees.json"
        records = json.loads(path.read_text(encoding="utf-8"))
        entry = records.get(MD, {})
        if entry.get("texte") and entry.get("url"):
            print("Curiosité: base documentée locale")
            return entry["texte"], entry["url"]
    except (OSError, ValueError, TypeError) as exc:
        print(f"Curiosité documentée indisponible: {exc}")
    print("Curiosité: ancienne base de secours")
    return curiosite_du_jour(), ""


'''
    # Inject before the original assignment, not inside another function.
    s=s.replace(target,'curiosite, curiosite_source = curiosite_documentee_du_jour()')
    pos=s.index('curiosite, curiosite_source = curiosite_documentee_du_jour()')
    s=s[:pos]+helper+s[pos:]
    # Insert URL into Jinja context and source link in website card only.
    marker='"curiosite": curiosite,'
    if marker not in s:raise SystemExit('Contexte HTML non reconnu : aucune modification.')
    s=s.replace(marker,marker+'\n    "curiosite_source": curiosite_source,')
    marker2='{{ curiosite }}</p></article>'
    if marker2 not in s:raise SystemExit('Carte HTML non reconnue : aucune modification.')
    s=s.replace(marker2,'{{ curiosite }}</p>{% if curiosite_source %}<p><a href="{{ curiosite_source }}" target="_blank" rel="noopener noreferrer">📚 Voir la source</a></p>{% endif %}</article>')
    temp=root/'generate_ephemeride.validation.py'
    temp.write_text(s,encoding='utf-8')
    try:py_compile.compile(str(temp),doraise=True)
    except Exception:
        temp.unlink(missing_ok=True);raise
    shutil.copy2(script,root/'generate_ephemeride.py.backup')
    temp.replace(script)
    print('Générateur adapté et sauvegardé.')
print('Base locale prioritaire, ancienne base de secours.')
