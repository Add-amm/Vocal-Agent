"""Text-to-Speech module - Edge TTS (gratuit, voix neuronales francaises).

Utilise le moteur TTS neural de Microsoft Edge (free, aucune cle API).
Voix par defaut: fr-FR-DeniseNeural (receptionniste francaise naturelle).
"""

import os
import uuid
import logging
import asyncio

import edge_tts

logger = logging.getLogger(__name__)


class TextToSpeech:
    """Convertit du texte en audio via Microsoft Edge TTS (neural, francais)."""

    # Voix francaises disponibles (neuronales):
    #   fr-FR-DeniseNeural    -> femme, ton chaleureux (defaut)
    #   fr-FR-HenriNeural     -> homme, ton pro
    #   fr-FR-EloiseNeural    -> femme jeune
    DEFAULT_VOICE = "fr-FR-DeniseNeural"

    def __init__(self, voice: str = None):
        self.voice = voice or os.getenv("TTS_VOICE", self.DEFAULT_VOICE)
        # edge-tts n'aime pas les IDs style 'fr-FR-Wavenet-A' (ceux-la sont Google Cloud)
        if "Neural" not in self.voice:
            logger.warning(
                "TTS_VOICE=%s n'est pas une voix edge-tts, fallback sur %s",
                self.voice, self.DEFAULT_VOICE,
            )
            self.voice = self.DEFAULT_VOICE
        self.audio_output_dir = "audio_output"
        os.makedirs(self.audio_output_dir, exist_ok=True)
        logger.info("TTS edge-tts initialise (voix=%s)", self.voice)

    async def synthesize(self, text: str, session_id: str, context: str = "response") -> str:
        """Genere un MP3 et retourne le nom du fichier (servi via /audio/...)."""
        if not text:
            return ""
        filename = f"{session_id}_{context}_{uuid.uuid4().hex[:8]}.mp3"
        filepath = os.path.join(self.audio_output_dir, filename)
        try:
            communicate = edge_tts.Communicate(text, self.voice)
            await communicate.save(filepath)
            logger.info("Audio genere: %s", filename)
            return filename
        except Exception as e:
            logger.error("Erreur synthese vocale edge-tts: %s", e)
            return ""

    def get_available_voices(self) -> list:
        """Retourne les voix francaises connues (sync, liste statique)."""
        return [
            {"id": "fr-FR-DeniseNeural", "name": "Denise (femme, chaleureuse)"},
            {"id": "fr-FR-HenriNeural", "name": "Henri (homme, professionnel)"},
            {"id": "fr-FR-EloiseNeural", "name": "Eloise (femme, jeune)"},
            {"id": "fr-FR-VivienneMultilingualNeural", "name": "Vivienne (multilingue)"},
        ]
