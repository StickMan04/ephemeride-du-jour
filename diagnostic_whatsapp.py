"""Diagnostic local sans envoyer de message ni afficher les secrets.
Exécuter depuis le dossier du dépôt: py diagnostic_whatsapp.py
"""
from pathlib import Path
import re
p=Path(__file__).resolve().parent/'generate_ephemeride.py'
if not p.exists():raise SystemExit('Fichier generate_ephemeride.py absent du dossier.')
s=p.read_text(encoding='utf-8')
checks={
 'Fonction découpage':bool(re.search(r'^def decouper_whatsapp\(',s,re.M)),
 'Fonction envoi multipartie':bool(re.search(r'^def envoyer_whatsapp_complet\(',s,re.M)),
 'Appel de la fonction multipartie':bool(re.search(r'^\s+envoyer_whatsapp_complet\(summary\s*,',s,re.M)),
 'Ancien envoi unique':bool(re.search(r'"text"\s*:\s*plain_summary',s)),
 'Diagnostic des parties': 'WhatsApp: partie' in s,
}
for k,v in checks.items():print(f'{k}: {"OUI" if v else "NON"}')
if checks['Ancien envoi unique'] or not checks['Appel de la fonction multipartie']:
 print('RESULTAT: Le code actif semble toujours utiliser un envoi unique ou une autre variante.')
else:
 print('RESULTAT: Le code multipartie est present. Consulter les logs GitHub pour le nombre de parties acceptees.')
