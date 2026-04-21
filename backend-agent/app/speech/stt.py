"""Speech-to-Text avec Google Web Speech API.

Convertit automatiquement les formats non-WAV (mp3, m4a, webm, ogg...)
en WAV via pydub/ffmpeg avant transcription.
"""

import os
import tempfile
import logging

import speech_recognition as sr

logger = logging.getLogger(__name__)

# Formats supportes nativement par speech_recognition
_NATIVE_FORMATS = {".wav", ".aiff", ".aif", ".flac"}


class SpeechToText:
    """Convert speech to text using Google Web Speech API."""

    def __init__(self):
        self.recognizer = sr.Recognizer()

    async def transcribe(self, audio_file_path: str) -> str:
        """Transcrit un fichier audio en texte (n'importe quel format)."""
        wav_path = None
        try:
            ext = os.path.splitext(audio_file_path)[1].lower()
            if ext in _NATIVE_FORMATS:
                return self._transcribe_wav(audio_file_path)
            wav_path = self._convert_to_wav(audio_file_path)
            return self._transcribe_wav(wav_path)
        except Exception as e:
            logger.error("Transcription error: %s", e)
            return "Je n'ai pas bien compris. Pouvez-vous repeter ?"
        finally:
            if wav_path and wav_path != audio_file_path and os.path.exists(wav_path):
                try:
                    os.remove(wav_path)
                except OSError:
                    pass

    def _convert_to_wav(self, audio_file_path: str) -> str:
        """Convertit n'importe quel audio en WAV 16kHz mono via pydub."""
        try:
            from pydub import AudioSegment
        except ImportError as e:
            raise RuntimeError(
                "pydub n'est pas installe. Lance: pip install pydub"
            ) from e

        logger.info("Conversion audio -> WAV: %s", audio_file_path)
        audio = AudioSegment.from_file(audio_file_path)
        audio = audio.set_channels(1).set_frame_rate(16000)

        fd, wav_path = tempfile.mkstemp(suffix=".wav")
        os.close(fd)
        audio.export(wav_path, format="wav")
        return wav_path

    def _transcribe_wav(self, wav_path: str) -> str:
        """Transcrit un fichier WAV avec Google Web Speech (francais)."""
        with sr.AudioFile(wav_path) as source:
            audio = self.recognizer.record(source)
        try:
            return self.recognizer.recognize_google(audio, language="fr-FR")
        except sr.UnknownValueError:
            return "Je n'ai pas compris. Pouvez-vous repeter s'il vous plait ?"
        except sr.RequestError as e:
            logger.error("Speech recognition service error: %s", e)
            return "Desolee, j'ai un probleme technique. Pouvez-vous rappeler ?"

    async def transcribe_microphone(self, duration: int = 5) -> str:
        """Transcrit directement depuis le micro (non utilise par l'API)."""
        with sr.Microphone() as source:
            logger.info("Recording for %d seconds...", duration)
            self.recognizer.adjust_for_ambient_noise(source)
            audio = self.recognizer.listen(
                source, timeout=duration, phrase_time_limit=duration
            )
        try:
            return self.recognizer.recognize_google(audio, language="fr-FR")
        except sr.UnknownValueError:
            return ""
        except sr.RequestError as e:
            logger.error("Speech recognition error: %s", e)
            return ""
