"""Google Calendar API client - version corrigee."""

import os
import json
import pickle
import logging
from datetime import datetime, timedelta, time as dtime
from typing import List, Dict, Any, Optional
from zoneinfo import ZoneInfo

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from ..utils.config import settings

logger = logging.getLogger(__name__)


class GoogleCalendarClient:
    SCOPES = ['https://www.googleapis.com/auth/calendar']
    TIMEZONE = 'Africa/Casablanca'
    SLOT_MINUTES = 30
    BUSINESS_START = dtime(9, 0)
    BUSINESS_END = dtime(17, 0)
    HISTORY_FILE = "appointments_history.json"

    def __init__(self):
        self.service = None
        self.calendar_id = settings.GOOGLE_CALENDAR_ID
        self.use_mock = False
        self.tz = ZoneInfo(self.TIMEZONE)
        self._authenticate()

    def _authenticate(self):
        if not os.path.exists(settings.GOOGLE_CREDENTIALS_PATH):
            logger.warning(
                "credentials.json introuvable (%s). Mode mock.",
                settings.GOOGLE_CREDENTIALS_PATH,
            )
            self.use_mock = True
            return

        creds = None
        if os.path.exists(settings.GOOGLE_TOKEN_PATH):
            try:
                with open(settings.GOOGLE_TOKEN_PATH, 'rb') as token:
                    creds = pickle.load(token)
            except Exception as e:
                logger.warning("Token illisible (%s). Reauthentification.", e)
                creds = None

        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                try:
                    creds.refresh(Request())
                    logger.info("Token Google rafraichi")
                except Exception as e:
                    logger.error(
                        "Refresh du token impossible: %s. "
                        "Relancez `python authorize_google.py`.",
                        e,
                    )
                    creds = None
            if not creds or not creds.valid:
                try:
                    flow = InstalledAppFlow.from_client_secrets_file(
                        settings.GOOGLE_CREDENTIALS_PATH, self.SCOPES
                    )
                    creds = flow.run_local_server(port=0)
                except Exception as e:
                    logger.error("OAuth flow impossible: %s", e)
                    self.use_mock = True
                    return

            try:
                with open(settings.GOOGLE_TOKEN_PATH, 'wb') as token:
                    pickle.dump(creds, token)
            except Exception as e:
                logger.warning("Token non sauvegarde: %s", e)

        try:
            self.service = build('calendar', 'v3', credentials=creds)
            logger.info("Connecte a Google Calendar (mode reel)")
            self.use_mock = False
        except Exception as e:
            logger.error("Erreur connexion Google Calendar: %s", e)
            self.use_mock = True

    def _normalize_time(self, time_str: str) -> str:
        time_str = str(time_str).replace('h', ':').strip()
        if ':' in time_str:
            parts = time_str.split(':')
            hour = parts[0].zfill(2)
            minute = parts[1][:2].zfill(2) if len(parts) > 1 and parts[1] else "00"
            return hour + ":" + minute
        return time_str.zfill(2) + ":00"

    def _day_bounds(self, date: str):
        start = datetime.fromisoformat(date + "T00:00:00").replace(tzinfo=self.tz)
        end = start + timedelta(days=1)
        return start, end

    def _all_slots_for_day(self, date: str) -> List[str]:
        d = datetime.fromisoformat(date).date()
        start = datetime.combine(d, self.BUSINESS_START)
        end = datetime.combine(d, self.BUSINESS_END)
        slots = []
        current = start
        while current < end:
            slots.append(current.strftime("%H:%M"))
            current += timedelta(minutes=self.SLOT_MINUTES)
        return slots

    def _parse_event_dt(self, slot_obj) -> Optional[datetime]:
        if not slot_obj:
            return None
        if 'dateTime' in slot_obj:
            dt = datetime.fromisoformat(slot_obj['dateTime'].replace('Z', '+00:00'))
            return dt.astimezone(self.tz).replace(tzinfo=None)
        if 'date' in slot_obj:
            return datetime.fromisoformat(slot_obj['date'])
        return None

    async def get_available_slots(self, date: str, duration_minutes: int = 30) -> List[str]:
        if self.use_mock:
            return self._get_mock_slots(date)
        try:
            day_start, day_end = self._day_bounds(date)
            events_result = self.service.events().list(
                calendarId=self.calendar_id,
                timeMin=day_start.isoformat(),
                timeMax=day_end.isoformat(),
                singleEvents=True,
                orderBy='startTime',
                timeZone=self.TIMEZONE,
            ).execute()
            events = events_result.get('items', [])
            busy = set()
            for ev in events:
                start_dt = self._parse_event_dt(ev.get('start'))
                end_dt = self._parse_event_dt(ev.get('end'))
                if not start_dt or not end_dt:
                    continue
                cur = start_dt
                while cur < end_dt:
                    busy.add(cur.strftime("%H:%M"))
                    cur += timedelta(minutes=self.SLOT_MINUTES)
            all_slots = self._all_slots_for_day(date)
            available = [s for s in all_slots if s not in busy]
            logger.info("Date %s: %d/%d creneaux dispo", date, len(available), len(all_slots))
            return available
        except HttpError as e:
            logger.error("HttpError Google Calendar: %s", e)
            return self._get_mock_slots(date)
        except Exception as e:
            logger.error("Erreur get_available_slots: %s", e)
            return self._get_mock_slots(date)

    async def is_slot_available(self, date: str, time: str) -> bool:
        time = self._normalize_time(time)
        available_slots = await self.get_available_slots(date)
        return time in available_slots

    async def create_appointment(self, appointment_data: Dict[str, Any]) -> Dict[str, Any]:
        if self.use_mock:
            mock_id = "mock_" + str(datetime.now().timestamp())
            record = {
                "id": mock_id,
                "status": "confirmed",
                "htmlLink": "https://calendar.google.com/calendar/mock",
            }
            record.update(appointment_data)
            self._append_history(record)
            return record

        try:
            start_time = appointment_data.get("start_time", "")
            end_time = appointment_data.get("end_time", "")
            try:
                datetime.fromisoformat(start_time.replace('Z', '+00:00'))
                datetime.fromisoformat(end_time.replace('Z', '+00:00'))
            except Exception:
                return {"error": "invalid_datetime_format", "status": "failed"}

            date = start_time.split("T")[0]
            time = start_time.split("T")[1][:5]
            if not await self.is_slot_available(date, time):
                return {
                    "error": "slot_not_available",
                    "available_slots": await self.get_available_slots(date),
                    "status": "failed",
                }

            event = {
                'summary': appointment_data.get('summary', 'Consultation'),
                'description': appointment_data.get('description', ''),
                'start': {'dateTime': start_time, 'timeZone': self.TIMEZONE},
                'end': {'dateTime': end_time, 'timeZone': self.TIMEZONE},
                'attendees': appointment_data.get('attendees', []),
                'reminders': {
                    'useDefault': False,
                    'overrides': [
                        {'method': 'email', 'minutes': 24 * 60},
                        {'method': 'popup', 'minutes': 30},
                    ],
                },
            }

            created = self.service.events().insert(
                calendarId=self.calendar_id, body=event
            ).execute()

            result = {
                "id": created.get('id'),
                "link": created.get('htmlLink'),
                "status": "confirmed",
                "summary": event['summary'],
                "start_time": start_time,
                "end_time": end_time,
            }
            self._append_history(result)
            logger.info("Rendez-vous cree: %s", created.get('htmlLink'))
            return result

        except Exception as e:
            logger.error("Erreur create_appointment: %s", e)
            return {"error": str(e), "status": "failed"}

    async def cancel_appointment(self, event_id: str) -> bool:
        if self.use_mock:
            self._mark_history_cancelled(event_id)
            return True
        try:
            self.service.events().delete(
                calendarId=self.calendar_id, eventId=event_id
            ).execute()
            self._mark_history_cancelled(event_id)
            return True
        except Exception as e:
            logger.error("Erreur cancel_appointment: %s", e)
            return False

    async def list_upcoming(self, limit: int = 50) -> List[Dict[str, Any]]:
        if self.use_mock:
            return self._read_history()
        try:
            now_iso = datetime.now(tz=self.tz).isoformat()
            result = self.service.events().list(
                calendarId=self.calendar_id,
                timeMin=now_iso,
                maxResults=limit,
                singleEvents=True,
                orderBy='startTime',
            ).execute()
            return [
                {
                    "id": e.get('id'),
                    "title": e.get('summary'),
                    "start": e.get('start', {}).get('dateTime') or e.get('start', {}).get('date'),
                    "end": e.get('end', {}).get('dateTime') or e.get('end', {}).get('date'),
                    "link": e.get('htmlLink'),
                }
                for e in result.get('items', [])
            ]
        except Exception as e:
            logger.error("Erreur list_upcoming: %s", e)
            return self._read_history()


    def _read_history(self):
        import os, json
        if not os.path.exists(self.HISTORY_FILE):
            return []
        try:
            with open(self.HISTORY_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            return []

    def _append_history(self, record):
        import json
        history = self._read_history()
        record = dict(record)
        record["created_at"] = datetime.now(tz=self.tz).isoformat()
        history.append(record)
        try:
            with open(self.HISTORY_FILE, 'w', encoding='utf-8') as f:
                json.dump(history, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.warning("Historique non ecrit: %s", e)

    def _mark_history_cancelled(self, event_id):
        import json
        history = self._read_history()
        for rec in history:
            if rec.get('id') == event_id:
                rec['status'] = 'cancelled'
                rec['cancelled_at'] = datetime.now(tz=self.tz).isoformat()
        try:
            with open(self.HISTORY_FILE, 'w', encoding='utf-8') as f:
                json.dump(history, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def _get_mock_slots(self, date):
        import random
        random.seed(hash(date))
        all_slots = ["09:00", "10:00", "11:00", "14:00", "15:00", "16:00"]
        num_available = random.randint(2, 4)
        available = random.sample(all_slots, num_available)
        logger.info("Mock creneaux %s: %s", date, available)
        return sorted(available)
