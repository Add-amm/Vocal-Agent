# API Agent Vocal - Documentation Frontend

Backend FastAPI tournant par defaut sur `http://localhost:8000`.

## Flux complet cote frontend

```
1. Utilisateur clique "Appeler"
   -> POST /start-call
   -> recupere session_id + message d'accueil audio

2. Utilisateur parle au micro
   -> frontend enregistre (MediaRecorder)
   -> envoie le blob audio a POST /process-voice
   -> recupere la reponse texte + audio

3. Frontend joue l'audio de la reponse
   -> <audio src="http://localhost:8000/audio/xxx.mp3" autoplay />

4. Boucle tant que conversation_complete = false
```

## Endpoints

### POST /start-call
Demarre une nouvelle session vocale. A appeler en premier.

**Body:** aucun

**Response:**
```json
{
  "session_id": "uuid-xxxx",
  "audio_url": "/audio/xxx_greeting.mp3",
  "text_response": "Bonjour, cabinet Medical Plus. Comment puis-je vous aider ?",
  "conversation_complete": false
}
```

### POST /process-voice
Envoie un enregistrement audio du patient. L'agent transcrit, comprend, repond.

**Query param:** `session_id` (obligatoire)

**Body:** form-data avec le champ `audio_file` (fichier audio: wav/mp3/m4a/webm/ogg - tous acceptes, conversion auto)

**Response:**
```json
{
  "session_id": "uuid-xxxx",
  "audio_url": "/audio/xxx_response.mp3",
  "text_response": "Bonjour Ahmed, comment puis-je vous aider ?",
  "conversation_complete": false
}
```

Si `conversation_complete: true` -> le RDV est confirme, tu peux raccrocher.

### POST /process-text
Version texte (pour tests sans voix). Meme logique que /process-voice mais en texte pur.

**Body JSON:**
```json
{
  "session_id": "uuid-xxxx",
  "user_input": "Je voudrais un RDV demain a 10h"
}
```

**Response:**
```json
{
  "session_id": "uuid-xxxx",
  "response": "...",
  "conversation_complete": false,
  "history": [...]
}
```

### GET /audio/{filename}
Sert les fichiers audio generes. Utilise dans `audio_url`.

### GET /calendar/slots/{date}
Liste les creneaux libres (YYYY-MM-DD). Utile si tu veux afficher un calendrier dans l'UI.

### GET /calendar/check-slot?date=X&time=Y
Verifie une dispo precise.

### GET /calendar/all-appointments
Historique des RDV a venir.

### GET /health
Healthcheck (pour Docker).

## Exemple JavaScript (frontend)

```javascript
const API = "http://localhost:8000";

// 1. Demarrer l'appel
async function startCall() {
  const r = await fetch(`${API}/start-call`, { method: "POST" });
  const data = await r.json();

  // Joue le message d'accueil
  new Audio(`${API}${data.audio_url}`).play();

  return data.session_id;
}

// 2. Envoyer l'audio du patient
async function sendVoice(sessionId, audioBlob) {
  const fd = new FormData();
  fd.append("audio_file", audioBlob, "patient.webm");

  const r = await fetch(
    `${API}/process-voice?session_id=${sessionId}`,
    { method: "POST", body: fd }
  );
  const data = await r.json();

  // Joue la reponse
  new Audio(`${API}${data.audio_url}`).play();

  return data;  // contient text_response + conversation_complete
}

// 3. Enregistrer depuis le micro
async function recordFromMic(seconds = 4) {
  const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
  const recorder = new MediaRecorder(stream);
  const chunks = [];
  recorder.ondataavailable = e => chunks.push(e.data);
  recorder.start();
  await new Promise(r => setTimeout(r, seconds * 1000));
  recorder.stop();
  return new Promise(resolve => {
    recorder.onstop = () => resolve(new Blob(chunks, { type: "audio/webm" }));
  });
}

// Usage
const sessionId = await startCall();
const audio = await recordFromMic();
const response = await sendVoice(sessionId, audio);
console.log("Agent:", response.text_response);
if (response.conversation_complete) {
  console.log("RDV confirme !");
}
```

## CORS

Le serveur accepte les requetes depuis n'importe quelle origine (`allow_origins=["*"]` dans main.py). En production, remplacer par l'URL exacte du front.

## Ordre d'integration

1. Ton binome lance son front (ex: `npm start` sur port 3000)
2. Tu lances le backend: `uvicorn app.main:app --port 8000`
3. Le front fait ses `fetch` vers `http://localhost:8000`
4. C'est tout.
