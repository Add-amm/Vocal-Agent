# Comment lancer le projet complet

Trois services travaillent ensemble :

| # | Service | Dossier | Port | Langage |
|---|---------|---------|------|---------|
| 1 | Agent vocal (STT + LLM + TTS + Google Calendar) | `.` (racine) | **8000** | Python / FastAPI |
| 2 | Auth + Notifications (JWT, MySQL, Redis) | `Backend-Services-Vocal-Agent-main/` | **3000** + **4000** | Node.js |
| 3 | Interface React | `Frontend-Vocal-Agent-main/` | **5173** | Vite |

Il faut les trois pour que l'application complète fonctionne. Tu peux tester l'agent vocal seul (service 1) sans les autres.

---

## 1. Agent vocal Python (port 8000) — OBLIGATOIRE

### Prérequis système
- Python 3.10+
- **ffmpeg** installé (pour convertir les audios WebM/MP3/M4A en WAV). Sous Windows :
  ```powershell
  winget install ffmpeg
  ```
  puis redémarre le terminal.

### Installation
```powershell
cd C:\Users\bamoh\Downloads\machine.learning\voice-appointment-agent
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

### Configuration
Le fichier `.env` à la racine contient déjà la clé Groq :
```
LLM_PROVIDER=groq
GROQ_API_KEY=YOUR_KEY
GROQ_MODEL=llama-3.3-70b-versatile
TTS_VOICE=fr-FR-DeniseNeural
```

Pour Google Calendar, place ton fichier `credentials.json` (OAuth desktop app) à la racine. Au premier lancement, le backend ouvrira ton navigateur pour autoriser l'accès et stockera `token.json`.

### Lancer
```powershell
uvicorn app.main:app --port 8000 --reload
```

Tu verras :
```
Uvicorn running on http://0.0.0.0:8000
```

Teste avec : http://localhost:8000/health → doit renvoyer `{"status":"ok"}`.

---

## 2. Auth + Notifications Node.js (ports 3000 & 4000) — OPTIONNEL

Utile uniquement si tu veux la page **Login / SignUp** réelle. Sinon tu peux ignorer cette section (l'agent vocal fonctionne sans).

### Plus simple : Docker
```powershell
cd C:\Users\bamoh\Downloads\machine.learning\voice-appointment-agent\Backend-Services-Vocal-Agent-main
copy .env.example .env
# Edite .env pour mettre des vraies valeurs (MYSQL_*, JWT_SECRET, REDIS_URL=redis://medplus-redis:6379)
docker compose up -d
```

Vérifie que ça tourne :
```powershell
docker compose ps
curl http://localhost:3000
```

### Sans Docker (installation manuelle)
Tu dois avoir MySQL et Redis installés en local.
```powershell
cd Backend-Services-Vocal-Agent-main\services\auth-service
copy .env.example .env
# Edite .env avec DB_HOST=127.0.0.1, DB_PORT=3306, REDIS_URL=redis://127.0.0.1:6379
npm install
npm start
```

Le même dans un autre terminal pour `services/notification-service` si besoin.

---

## 3. Frontend React (port 5173)

```powershell
cd C:\Users\bamoh\Downloads\machine.learning\voice-appointment-agent\Frontend-Vocal-Agent-main
copy .env.example .env
npm install
npm run dev
```

Ouvre http://localhost:5173. Si l'auth-service ne tourne pas, utilise directement l'URL `http://localhost:5173/book` — tu arriveras sur la page de l'agent vocal sans être connecté (l'agent demandera ton nom).

---

## Flux complet

1. Utilisateur ouvre http://localhost:5173 → page Login
2. Login / SignUp appelle `http://localhost:3000/auth/login` → reçoit un JWT
3. Page `/book` → clic sur le micro
4. Le frontend appelle `POST http://localhost:8000/start-call` avec le nom du patient
5. L'agent joue le message d'accueil (edge-tts)
6. Le navigateur enregistre la voix de l'utilisateur (MediaRecorder WebM)
7. Envoi à `POST http://localhost:8000/process-voice?session_id=...`
8. Le backend : convertit en WAV (pydub+ffmpeg) → STT (Google Web Speech) → Groq LLM (function calling) → éventuellement crée un event dans Google Calendar → TTS edge-tts → renvoie l'URL audio + le texte
9. Le frontend joue la réponse et réouvre le micro
10. Quand `conversation_complete=true`, page `/appointments` affiche le RDV depuis Google Calendar

---

## Dépannage

| Problème | Solution |
|---|---|
| `ModuleNotFoundError: No module named 'pydub'` | `pip install pydub` |
| `Couldn't find ffmpeg or avconv` | Installer ffmpeg et relancer le terminal |
| `GROQ_API_KEY manquant` | Vérifier `.env` à la racine |
| Frontend : "Impossible de demarrer l appel" | Backend Python pas lancé sur 8000 |
| Login : "Failed to fetch" | auth-service pas lancé sur 3000, ou CORS (déjà activé côté Python) |
| Micro : "Permission denied" | Autoriser le micro dans le navigateur |
| Audio de l'agent muet | Chrome bloque l'autoplay — cliquer une fois sur la page |

---

## Tester sans frontend (debug rapide)

```powershell
# Terminal 1 : backend
uvicorn app.main:app --port 8000 --reload

# Terminal 2 : test Python
python test_calendar.py
```

Ou via curl :
```powershell
curl -X POST http://localhost:8000/start-call -H "Content-Type: application/json" -d "{\"patient_name\":\"Ahmed\"}"
```
