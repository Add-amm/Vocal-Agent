"""Main FastAPI application for Voice Appointment Agent - CORRIGÉE"""

import os
from fastapi import FastAPI, HTTPException, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import Optional, Dict, Any
from datetime import datetime, timedelta
import uuid
import logging

from .speech.stt import SpeechToText
from .speech.tts import TextToSpeech
from .agent.conversation import ConversationAgent
from .agent.intent import IntentRecognizer
from .calendar.google_calendar import GoogleCalendarClient
from .utils.config import settings

# Configure logging
logging.basicConfig(level=settings.LOG_LEVEL)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="Voice Appointment Agent API",
    description="Intelligent voice agent for appointment scheduling",
    version="1.0.0"
)

# CORS - autoriser le frontend (binome) a appeler l'API depuis un autre port/domaine
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # en prod: remplacer par l'URL du front (ex: "http://localhost:3000")
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ==================== MODELS ====================

class CalendarAppointmentRequest(BaseModel):
    """🔧 Défini une seule fois"""
    patient_name: str
    patient_phone: str
    doctor_type: str
    date: str  # Format YYYY-MM-DD
    time: str  # Format HH:MM


class AudioResponse(BaseModel):
    session_id: str
    audio_url: str
    text_response: str
    conversation_complete: bool = False


class TextRequest(BaseModel):
    session_id: str
    user_input: str


class StartCallRequest(BaseModel):
    """Donnees optionnelles pour initialiser une session avec un user connecte."""
    patient_name: Optional[str] = None
    patient_phone: Optional[str] = None


# ==================== UTILITY FUNCTIONS ====================

def _calculate_end_time(start_time: str) -> Optional[str]:
    """
    ✅ CORRIGÉ: Calcule l'heure de fin (30 min après)
    
    Args:
        start_time: Format ISO 8601 complet "2026-01-15T10:00:00+01:00"

    Returns:
        Format ISO 8601 complet "2026-01-15T10:30:00+01:00"
    """
    try:
        # Parser le datetime avec timezone
        dt = datetime.fromisoformat(start_time.replace('Z', '+00:00'))
        
        # Ajouter 30 minutes
        end_dt = dt + timedelta(minutes=30)
        
        # Retourner au format ISO
        return end_dt.isoformat()
    except Exception as e:
        logger.error(f"Erreur calcul heure fin: {e}")
        return None


# Initialize components
stt_engine = SpeechToText()
tts_engine = TextToSpeech()
calendar_client = GoogleCalendarClient()
intent_recognizer = IntentRecognizer()
conversation_agent = ConversationAgent(calendar_client, intent_recognizer)

# Store conversation sessions
sessions: Dict[str, Dict[str, Any]] = {}

# Serve static files for audio
os.makedirs("audio_output", exist_ok=True)
app.mount("/audio", StaticFiles(directory="audio_output"), name="audio")


# ==================== MAIN ENDPOINTS ====================

@app.post("/start-call")
async def start_call(request: Optional[StartCallRequest] = None):
    """Start a new call session.

    Si le frontend envoie {patient_name}, l'agent saute l'etape 'demande du nom'
    et utilise directement le nom du user connecte.
    """
    session_id = str(uuid.uuid4())

    patient_name = request.patient_name if request else None
    patient_phone = request.patient_phone if request else None

    sessions[session_id] = {
        "state": "initial",
        "user_data": {
            "patient_name": patient_name,
            "patient_phone": patient_phone,
        },
        "history": [],
        "openai_messages": [],
    }

    greeting = conversation_agent.get_greeting(patient_name=patient_name)

    audio_file = await tts_engine.synthesize(greeting, session_id, "greeting")

    sessions[session_id]["history"].append({
        "role": "agent",
        "content": greeting
    })
    
    return AudioResponse(
        session_id=session_id,
        audio_url=f"/audio/{audio_file}",
        text_response=greeting,
        conversation_complete=False
    )


@app.post("/process-voice")
async def process_voice(session_id: str, audio_file: UploadFile = File(...)):
    """Process voice input from user (accepte wav/mp3/m4a/webm/ogg...)."""

    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="Session not found")

    # Preserve l'extension d'origine pour que le STT sache convertir si besoin
    original_name = audio_file.filename or "audio.webm"
    ext = os.path.splitext(original_name)[1].lower() or ".webm"
    audio_path = f"audio_input/{session_id}_input{ext}"
    os.makedirs("audio_input", exist_ok=True)

    with open(audio_path, "wb") as f:
        content = await audio_file.read()
        f.write(content)
    logger.info(f"Audio recu: {audio_path} ({len(content)} bytes)")

    user_text = await stt_engine.transcribe(audio_path)
    logger.info(f"User said: {user_text}")
    
    response_text, conversation_complete = await conversation_agent.process_input(
        session_id,
        user_text,
        sessions[session_id]
    )
    
    audio_output = await tts_engine.synthesize(response_text, session_id, "response")
    
    sessions[session_id]["history"].append({
        "role": "user",
        "content": user_text
    })
    sessions[session_id]["history"].append({
        "role": "agent",
        "content": response_text
    })
    
    return AudioResponse(
        session_id=session_id,
        audio_url=f"/audio/{audio_output}",
        text_response=response_text,
        conversation_complete=conversation_complete
    )


@app.post("/process-text")
async def process_text(request: TextRequest):
    """Process text input (for testing without voice)"""
    
    if request.session_id not in sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    response_text, conversation_complete = await conversation_agent.process_input(
        request.session_id,
        request.user_input,
        sessions[request.session_id]
    )
    
    sessions[request.session_id]["history"].append({
        "role": "user",
        "content": request.user_input
    })
    sessions[request.session_id]["history"].append({
        "role": "agent",
        "content": response_text
    })
    
    return {
        "session_id": request.session_id,
        "response": response_text,
        "conversation_complete": conversation_complete,
        "history": sessions[request.session_id]["history"]
    }


@app.get("/session/{session_id}")
async def get_session(session_id: str):
    """Get session information"""
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    return sessions[session_id]


@app.delete("/session/{session_id}")
async def end_session(session_id: str):
    """End a conversation session"""
    if session_id in sessions:
        sessions.pop(session_id)
    
    return {"status": "session ended"}


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy"}


# ==================== GOOGLE CALENDAR ENDPOINTS ====================

@app.get("/calendar/auth-status")
async def get_calendar_auth_status():
    """Vérifie si Google Calendar est authentifié"""
    return {
        "authenticated": not calendar_client.use_mock,
        "mode": "real" if not calendar_client.use_mock else "mock",
        "calendar_id": calendar_client.calendar_id
    }


@app.get("/calendar/slots/{date}")
async def get_available_slots(date: str):
    """
    Récupère les créneaux disponibles pour une date donnée
    Format date: YYYY-MM-DD
    """
    try:
        slots = await calendar_client.get_available_slots(date)
        return {
            "date": date,
            "available_slots": slots,
            "count": len(slots)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/calendar/check-slot")
async def check_slot(date: str, time: str):
    """
    Vérifie si un créneau spécifique est disponible
    
    Params:
        date: YYYY-MM-DD
        time: HH:MM
    """
    try:
        is_available = await calendar_client.is_slot_available(date, time)
        
        if is_available:
            return {
                "available": True,
                "message": f"✅ Le créneau {time} le {date} est disponible"
            }
        else:
            available_slots = await calendar_client.get_available_slots(date)
            return {
                "available": False,
                "message": f"❌ Le créneau {time} n'est pas disponible",
                "suggested_slots": available_slots[:5]
            }
    except Exception as e:
        logger.error(f"Erreur vérification créneau: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/calendar/appointments/{date}")
async def get_appointments(date: str):
    """
    Récupère tous les rendez-vous d'une date spécifique
    Format date: YYYY-MM-DD
    """
    try:
        # Convertir la date en datetime
        start_time = datetime.fromisoformat(f"{date}T00:00:00")
        end_time = datetime.fromisoformat(f"{date}T23:59:59")
        
        # Ajouter Z pour UTC
        start_iso = start_time.isoformat() + 'Z'
        end_iso = end_time.isoformat() + 'Z'
        
        # Récupérer les événements du calendrier
        events_result = calendar_client.service.events().list(
            calendarId=calendar_client.calendar_id,
            timeMin=start_iso,
            timeMax=end_iso,
            singleEvents=True,
            orderBy='startTime'
        ).execute()
        
        events = events_result.get('items', [])
        
        # Formater les rendez-vous
        appointments = []
        for event in events:
            appointments.append({
                "id": event.get('id'),
                "title": event.get('summary'),
                "start": event['start'].get('dateTime'),
                "end": event['end'].get('dateTime'),
                "link": event.get('htmlLink')
            })
        
        return {
            "date": date,
            "count": len(appointments),
            "appointments": appointments
        }
        
    except Exception as e:
        logger.error(f"Erreur récupération rendez-vous: {e}")
        return {
            "date": date,
            "count": 0,
            "appointments": [],
            "error": str(e)
        }


@app.get("/calendar/all-appointments")
async def get_all_appointments(limit: int = 50):
    """Récupère tous les rendez-vous à venir (Google Calendar + fallback historique local)"""
    try:
        appointments = await calendar_client.list_upcoming(limit=limit)
        return {"count": len(appointments), "appointments": appointments}
    except Exception as e:
        logger.error(f"Erreur récupération tous rendez-vous: {e}")
        return {"error": str(e), "appointments": []}


@app.get("/calendar/history")
async def get_local_history():
    """Historique local complet des rendez-vous créés par cet agent"""
    return {"appointments": calendar_client._read_history()}


@app.post("/calendar/create")
async def create_calendar_appointment(request: CalendarAppointmentRequest):
    """
    ✅ CORRIGÉ: Crée un rendez-vous dans Google Calendar
    
    Format date: YYYY-MM-DD
    Format time: HH:MM
    """
    try:
        logger.info(f"📅 Création rendez-vous: {request.patient_name} - {request.date}T{request.time}")
        
        # ✅ CORRECTION 1: Format datetime avec timezone
        start_time = f"{request.date}T{request.time}:00+01:00"
        end_time = _calculate_end_time(start_time)
        
        if not end_time:
            return {
                "success": False,
                "message": "❌ Format date/heure invalide"
            }
        
        # Vérifier la disponibilité
        is_available = await calendar_client.is_slot_available(request.date, request.time)
        
        if not is_available:
            available_slots = await calendar_client.get_available_slots(request.date)
            return {
                "success": False,
                "message": f"❌ Le créneau {request.time} n'est pas disponible",
                "available_slots": available_slots[:5]
            }
        
        # Créer le rendez-vous
        appointment_data = {
            "summary": f"Consultation {request.doctor_type} - {request.patient_name}",
            "description": f"Patient: {request.patient_name}\nTéléphone: {request.patient_phone}",
            "start_time": start_time,  # ✅ Format complet avec timezone
            "end_time": end_time,      # ✅ Format complet avec timezone
            "attendees": []
        }
        
        result = await calendar_client.create_appointment(appointment_data)
        
        if result and result.get("status") == "confirmed":
            return {
                "success": True,
                "message": f"✅ Rendez-vous confirmé pour {request.date} à {request.time}",
                "appointment_id": result.get("id"),
                "link": result.get("link")
            }
        else:
            return {
                "success": False,
                "message": "❌ Erreur lors de la création du rendez-vous",
                "error": result.get("error") if result else "Unknown error"
            }
    
    except Exception as e:
        logger.error(f"❌ Exception création rendez-vous: {e}")
        return {
            "success": False,
            "message": "❌ Erreur serveur",
            "error": str(e)
        }


@app.delete("/appointment/{appointment_id}")
async def cancel_appointment(appointment_id: str):
    """✅ CORRIGÉ: Annule un rendez-vous"""
    try:
        success = await calendar_client.cancel_appointment(appointment_id)
        
        if success:
            return {
                "success": True,
                "message": f"✅ Rendez-vous {appointment_id} annulé"
            }
        else:
            return {
                "success": False,
                "message": "❌ Impossible d'annuler le rendez-vous"
            }
    except Exception as e:
        logger.error(f"Erreur annulation: {e}")
        return {
            "success": False,
            "message": "❌ Erreur serveur",
            "error": str(e)
        }


@app.put("/appointment/{appointment_id}")
async def modify_appointment(appointment_id: str, new_date: str, new_time: str):
    """✅ CORRIGÉ: Modifie un rendez-vous"""
    try:
        # Vérifier nouveau créneau
        is_available = await calendar_client.is_slot_available(new_date, new_time)
        
        if not is_available:
            available_slots = await calendar_client.get_available_slots(new_date)
            return {
                "success": False,
                "message": f"❌ Le créneau {new_time} n'est pas disponible",
                "suggested_slots": available_slots[:5]
            }
        
        # Annuler ancien + créer nouveau
        await calendar_client.cancel_appointment(appointment_id)
        
        start_time = f"{new_date}T{new_time}:00+01:00"
        end_time = _calculate_end_time(start_time)
        
        appointment_data = {
            "summary": "Consultation médicale",
            "description": "Rendez-vous modifié",
            "start_time": start_time,
            "end_time": end_time,
            "attendees": []
        }
        
        result = await calendar_client.create_appointment(appointment_data)
        
        if result and result.get("status") == "confirmed":
            return {
                "success": True,
                "message": f"✅ Rendez-vous modifié pour {new_date} à {new_time}",
                "new_appointment_id": result.get("id")
            }
        else:
            return {
                "success": False,
                "message": "❌ Erreur modification rendez-vous"
            }
    
    except Exception as e:
        logger.error(f"Erreur modification: {e}")
        return {
            "success": False,
            "message": "❌ Erreur serveur",
            "error": str(e)
        }


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown"""
    logger.info("Shutting down application...")