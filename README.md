# Systeme de gestion de clinique

Application web de gestion de clinique developpee avec Django, Django REST Framework, PostgreSQL et React.

## Fonctionnalites principales

- Authentification par roles : administrateur, receptionniste, medecin
- Gestion des patients
- Gestion des medecins et comptes medecins
- Gestion des rendez-vous avec controle des conflits
- Gestion des salles et disponibilites
- Gestion des consultations
- Notifications e-mail lors de la creation d'un rendez-vous et rappel patient 24h

## Structure du projet

```text
accounts/        Gestion des utilisateurs et roles
patients/        Gestion des patients
medecins/        Gestion des medecins
rendezvous/      Gestion des rendez-vous
consultations/   Gestion des consultations
salles/          Gestion des salles
notifications/   Service e-mail des rendez-vous
clinique/        Configuration Django
frontend/        Interface React
```

## Installation backend

```powershell
cd C:\Users\mehdi\Desktop\clinique\clinique
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

## Configuration PostgreSQL

Le projet utilise PostgreSQL. Exemple de variables d'environnement :

```powershell
$env:POSTGRES_DB="clinique_db"
$env:POSTGRES_USER="postgres"
$env:POSTGRES_PASSWORD="votre_mot_de_passe"
$env:POSTGRES_HOST="localhost"
$env:POSTGRES_PORT="5432"
```

## Notifications Gmail SMTP

Pour envoyer les e-mails reels, utiliser un compte Gmail avec 2-Step Verification et un App Password :

```powershell
$env:EMAIL_HOST_USER="votre_email@gmail.com"
$env:EMAIL_HOST_PASSWORD="app_password_gmail"
$env:NOTIFICATIONS_DRY_RUN="0"
python manage.py runserver
```

Pour garder le mode test sans envoi reel :

```powershell
$env:NOTIFICATIONS_DRY_RUN="1"
```

## Installation frontend

```powershell
cd C:\Users\mehdi\Desktop\clinique\clinique\frontend
npm install
npm run dev
```

Interface React :

```text
http://localhost:5173/
```

Backend Django :

```text
http://127.0.0.1:8000/
```

Admin Django :

```text
http://127.0.0.1:8000/admin/
```

## Avant push GitHub

Ne pas pousser :

- `venv/`
- `frontend/node_modules/`
- `frontend/dist/`
- `_backup_*/`
- fichiers `.env`
- `__pycache__/`

Ces elements sont ignores par `.gitignore`.