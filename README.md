# Éphéméride quotidienne

Projet Python généré chaque jour à 05:00, heure de Cannes, avec publication GitHub Pages, notification WhatsApp CallMeBot et e-mail de secours.

## Mise en route

1. Créer un dépôt GitHub nommé `ephemeride-du-jour` et y déposer tous ces fichiers.
2. Dans `config.json`, remplacer `VOTRE-UTILISATEUR` dans `site_url`.
3. GitHub > Settings > Pages > Source : `Deploy from a branch`, branche `main`, dossier `/docs`.
4. Activer CallMeBot selon son guide et récupérer la clé API.
5. GitHub > Settings > Secrets and variables > Actions > New repository secret.

### Secrets WhatsApp
- `CALLMEBOT_PHONE` : téléphone international, par exemple `+33612345678`
- `CALLMEBOT_APIKEY` : clé CallMeBot

### Secrets e-mail
Le script accepte tout serveur SMTP avec STARTTLS.
- `SMTP_HOST` : par exemple `smtp.gmail.com`
- `SMTP_PORT` : `587`
- `SMTP_USER` : adresse d'envoi
- `SMTP_PASSWORD` : mot de passe d'application (pas le mot de passe normal)
- `EMAIL_TO` : adresse destinataire

Pour Gmail, activer la validation en deux étapes puis créer un mot de passe d'application. Pour Microsoft 365 professionnel, SMTP AUTH peut être désactivé par l'administrateur; dans ce cas utiliser Gmail ou Brevo SMTP.

## Test
GitHub > Actions > Ephemeride quotidienne > Run workflow.

## Important
- Les secrets ne doivent jamais être écrits dans `config.json` ni dans le code.
- GitHub Actions peut démarrer quelques minutes après 05:00. Un second passage à 05:15 sert de secours.
- Compléter progressivement `data/dictons.json` et `data/celebrations.json` pour couvrir 366 jours.
