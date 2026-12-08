"""Restaure data/proverbes.json depuis la base enrichie de 366 proverbes.
À lancer depuis la racine du dépôt GitHub.
"""
from pathlib import Path
import json

root = Path(__file__).resolve().parent
source = root / 'data' / 'proverbes_366_corriges.json'
destination = root / 'data' / 'proverbes.json'
if not source.is_file():
    raise SystemExit(f'Fichier source introuvable : {source}')
try:
    enriched = json.loads(source.read_text(encoding='utf-8-sig'))
except (ValueError, OSError) as exc:
    raise SystemExit(f'Impossible de lire la base source : {exc}')
if not isinstance(enriched, dict):
    raise SystemExit('La base enrichie doit être un objet JSON.')
proverbs = {}
for md, item in enriched.items():
    text = item.get('texte', '') if isinstance(item, dict) else item
    if not isinstance(text, str) or not text.strip():
        raise SystemExit(f'Proverbe manquant ou invalide : {md}')
    proverbs[md] = text.strip()
if len(proverbs) != 366:
    raise SystemExit(f'366 entrées attendues, {len(proverbs)} trouvées. Aucune modification.')
backup = destination.with_suffix('.json.bak')
if destination.exists():
    backup.write_bytes(destination.read_bytes())
destination.write_text(json.dumps(proverbs, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
print(f'OK : {len(proverbs)} proverbes restaurés dans {destination}')
