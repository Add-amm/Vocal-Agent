# Vocal Agent — Projet Unifié

Structure monorepo avec un seul `docker-compose.yml` qui orchestre tous les services.

```
vocal-agent/
├── docker-compose.yml          ← Point d'entrée unique
│
├── backend-agent/              ← Agent IA vocal (FastAPI / Python, port 8000)
│   ├── .env.example            ← ⚠️  Copier en .env et remplir
│   ├── credentials.json        ← ⚠️  À coller (Google Cloud Console)
│   ├── token.pickle            ← ⚠️  Généré par authorize_google.py
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── authorize_google.py
│   └── app/
│       ├── main.py
│       ├── agent/
│       ├── calendar/
│       ├── speech/
│       └── utils/
│
├── backend-services/           ← Services utilisateurs (Node.js)
│   ├── .env                    ← Variables MySQL / Redis / JWT
│   └── services/
│       ├── auth-service/       ← Auth + Users (port 3000)
│       └── notification-service/ ← Emails (port 4000)
│
└── frontend/                   ← React / Vite (port 5173 en dev)
    └── src/
        └── pages/
            └── BookAppointment.jsx  ← Connecté à l'agent (port 8000)
```

---

## 🚀 Démarrage rapide

### 1. Configurer l'agent IA

```bash
cd backend-agent
cp .env.example .env
# Éditer .env : renseigner GROQ_API_KEY (ou OPENAI_API_KEY)
```

### 2. Ajouter les credentials Google Calendar

```
backend-agent/credentials.json   ← télécharger depuis Google Cloud Console
```

Puis générer le token (une seule fois, hors Docker) :
```bash
cd backend-agent
pip install google-auth-oauthlib google-api-python-client
python authorize_google.py
# → génère token.pickle
```

> Sans `credentials.json` + `token.pickle`, l'agent tourne en mode **mock** (calendrier simulé).

### 3. Vérifier les variables backend-services

```bash
# backend-services/.env est déjà pré-rempli pour le dev local
# Changer JWT_SECRET en production !
```

### 4. Lancer tous les services

```bash
# À la racine du projet (là où se trouve docker-compose.yml)
docker-compose up --build
```

| Service              | URL                        |
|----------------------|----------------------------|
| Agent vocal (API)    | http://localhost:8000       |
| Agent docs (Swagger) | http://localhost:8000/docs  |
| Auth service         | http://localhost:3000       |
| Notification service | http://localhost:4000       |
| MySQL                | localhost:3306              |
| Redis                | localhost:6379              |

### 5. Lancer le frontend (développement)

```bash
cd frontend
npm install
npm run dev
# → http://localhost:5173
```

---

## 🔌 Connexions Front ↔ Back

| Page               | Backend cible          | Endpoints utilisés                        |
|--------------------|------------------------|-------------------------------------------|
| Login / SignUp     | auth-service :3000     | `POST /auth/login`, `POST /auth/register` |
| Take Appointment   | voice-agent :8000      | `POST /start-call`, `POST /process-voice` |
| Settings           | auth-service :3000     | (JWT token en localStorage)               |

---

## 📋 Endpoints agent vocal (port 8000)

| Méthode | Route                         | Description                       |
|---------|-------------------------------|-----------------------------------|
| POST    | `/start-call`                 | Démarre une session               |
| POST    | `/process-voice?session_id=…` | Envoie un audio (multipart)       |
| POST    | `/process-text`               | Envoie du texte (tests)           |
| GET     | `/session/{id}`               | Infos session                     |
| DELETE  | `/session/{id}`               | Termine la session                |
| GET     | `/calendar/slots/{date}`      | Créneaux disponibles              |
| POST    | `/calendar/create`            | Crée un RDV Google Calendar       |
| GET     | `/health`                     | Health check                      |
| GET     | `/docs`                       | Swagger UI                        |
