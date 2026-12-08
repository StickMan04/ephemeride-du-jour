"""Nettoyage prudent du projet Éphéméride.

Par défaut : prévisualisation sans modification.
Pour déplacer les fichiers reconnus dans un dossier de quarantaine externe :
    py nettoyer_ephemeride.py --apply

Ne supprime jamais définitivement les fichiers.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import shutil
import subprocess
import os
from pathlib import Path

PROJECT = Path(__file__).resolve().parent

# Fichiers auxiliaires vus dans le projet, sans rôle dans l'exécution quotidienne.
CANDIDATES = {
    'reparer_proverbes.py',
    'installer_curiosites.py',
    'installer_dictons.py',
    'installer_whatsapp_complet.py',
    'test_whatsapp_un_seul_message.py',
    'restaurer_whatsapp_multimessages.py',
    'diagnostic_whatsapp.py',
    'restaurer_whatsapp_multimessages.py',
    'test_whatsapp_un_seul_message.py',
    'installer_whatsapp_complet.py',
    'nettoyer_ephemeride.py',
}
# Ce script n'est pas déplacé pendant son propre fonctionnement.
CANDIDATES.discard('nettoyer_ephemeride.py')

PROTECTED = {
    '.git', '.github', 'data', 'docs',
    'generate_ephemeride.py', 'config.json',
    'requirements.txt', 'README.md', '.gitattributes', '.gitignore',
}


def trouver_git():
    """Localise Git même si GitHub Desktop ne l'a pas ajouté au PATH."""
    from shutil import which
    found = which('git')
    if found:
        return found
    local = Path(os.environ.get('LOCALAPPDATA', ''))
    program = Path(os.environ.get('PROGRAMFILES', 'C:/Program Files'))
    possible = [
        program / 'Git/cmd/git.exe',
        program / 'Git/bin/git.exe',
        local / 'Programs/Git/cmd/git.exe',
    ]
    possible.extend(sorted(local.glob('GitHubDesktop/app-*/resources/app/git/cmd/git.exe'), reverse=True))
    possible.extend(sorted(local.glob('GitHubDesktop/app-*/resources/app/git/mingw64/bin/git.exe'), reverse=True))
    possible.extend(sorted(local.glob('GitHubDesktop/app-*/resources/app/git/bin/git.exe'), reverse=True))
    for candidate in possible:
        if candidate.is_file():
            return str(candidate)
    return None


GIT = trouver_git()


def git_output(*args):
    try:
        if not GIT:
            return None
        result = subprocess.run(
            [GIT, '-C', str(PROJECT), *args],
            capture_output=True, text=True, check=False,
        )
        if result.returncode == 0:
            return result.stdout
    except OSError:
        pass
    return None


def main():
    parser = argparse.ArgumentParser(description='Nettoyage prudent du dépôt Éphéméride')
    parser.add_argument('--apply', action='store_true', help='Déplacer les éléments identifiés dans une quarantaine hors du dépôt')
    args = parser.parse_args()

    if not (PROJECT / '.git').is_dir():
        raise SystemExit('ARRÊT : dossier .git introuvable. Place le script à la racine du dépôt GitHub Desktop.')

    required = ['generate_ephemeride.py', 'config.json', 'requirements.txt', '.github/workflows', 'data', 'docs']
    missing = [name for name in required if not (PROJECT / name).exists()]
    if missing:
        raise SystemExit('ARRÊT : éléments essentiels absents : ' + ', '.join(missing))

    status = git_output('status', '--porcelain', '--untracked-files=no')
    if status is None:
        raise SystemExit('ARRÊT : Git introuvable (même dans GitHub Desktop). Aucun fichier modifié.')
    if status.strip():
        print('ATTENTION : des fichiers suivis par Git ont des changements. Nettoyage annulé :')
        print(status[:2000])
        print('Fais Commit/Push ou mets tes changements de côté avant de recommencer.')
        return

    # Les éléments suivis par Git ne sont pas déplacés automatiquement.
    tracked = git_output('ls-files', '-z') or ''
    tracked_set = set(tracked.split('\0'))
    candidates = []
    skipped = []
    for child in PROJECT.iterdir():
        name = child.name
        if name in PROTECTED or name == Path(__file__).name:
            continue
        if child.is_symlink():
            skipped.append((name, 'lien symbolique : vérification manuelle'))
            continue
        is_backup = name.startswith('generate_ephemeride.py.backup') or name.endswith(('.py.backup', '.bak'))
        is_cache = name == '__pycache__'
        is_known = name in CANDIDATES
        if not (is_backup or is_cache or is_known):
            skipped.append((name, 'non reconnu : conservé'))
            continue
        if name in tracked_set or any(x.startswith(name + '/') for x in tracked_set):
            skipped.append((name, 'suivi par Git : conservé'))
            continue
        candidates.append(child)

    print('\n=== PRÉVISUALISATION DU NETTOYAGE ===')
    if candidates:
        for path in candidates:
            print('À déplacer :', path.name)
    else:
        print('Aucun fichier non suivi reconnu comme temporaire.')
    if skipped:
        print('\nConservés par précaution :')
        for name, reason in skipped:
            print(' -', name, '(' + reason + ')')

    if not args.apply:
        print('\nAucune modification effectuée. Pour appliquer : py nettoyer_ephemeride.py --apply')
        return
    if not candidates:
        print('\nRien à déplacer.')
        return

    stamp = dt.datetime.now().strftime('%Y%m%d_%H%M%S')
    quarantine = PROJECT.parent / f'ephemeride_quarantaine_{stamp}'
    quarantine.mkdir(exist_ok=False)
    moved = []
    try:
        for path in candidates:
            destination = quarantine / path.name
            shutil.move(str(path), str(destination))
            moved.append(path.name)
    except Exception as exc:
        print('ERREUR pendant le déplacement :', exc)
        print('Fichiers déjà déplacés :', moved)
        print('Quarantaine :', quarantine)
        raise

    manifest = {
        'source': str(PROJECT),
        'quarantaine': str(quarantine),
        'fichiers_deplaces': moved,
        'restauration': 'Recopier les fichiers depuis la quarantaine vers la racine du dépôt.',
    }
    (quarantine / 'MANIFESTE.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding='utf-8')
    print('\nNettoyage terminé. Aucun fichier supprimé définitivement.')
    print('Quarantaine :', quarantine)
    print('Éléments déplacés :', len(moved))
    print('Les dossiers data/, docs/, .git/ et .github/ sont intacts.')


if __name__ == '__main__':
    main()
