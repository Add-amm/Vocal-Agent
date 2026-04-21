"""Agent conversationnel Ollama avec function calling vers Google Calendar.

L'agent discute librement en francais avec le patient via un modele Ollama
local. Quand il a besoin d'informations du calendrier (verifier dispo,
creer un RDV, lister les anciens RDV), il appelle les "tools" Google
Calendar - c'est le modele qui decide quand appeler quoi.
"""

import json
import logging
from datetime import datetime, timedelta
from typing import Any, Dict, List, Tuple

from openai import OpenAI

from ..utils.config import settings

logger = logging.getLogger(__name__)


TOOLS_SCHEMA = [
    {
        "type": "function",
        "function": {
            "name": "get_available_slots",
            "description": (
                "Recupere la liste des creneaux disponibles (HH:MM) pour une date "
                "donnee dans Google Calendar. A utiliser des que le patient "
                "demande quels horaires sont libres."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "date": {
                        "type": "string",
                        "description": "Date au format YYYY-MM-DD",
                    }
                },
                "required": ["date"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "is_slot_available",
            "description": (
                "Verifie si un creneau specifique est disponible. A utiliser "
                "quand le patient propose une date+heure precise."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "date": {"type": "string", "description": "YYYY-MM-DD"},
                    "time": {"type": "string", "description": "HH:MM (24h)"},
                },
                "required": ["date", "time"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_upcoming_appointments",
            "description": (
                "Liste les rendez-vous a venir dans le calendrier (utile pour "
                "voir la charge de la semaine, ou retrouver un RDV existant)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "limit": {"type": "integer", "default": 20}
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_appointment",
            "description": (
                "Cree un rendez-vous confirme dans Google Calendar. "
                "N'appeler QUE quand on a: le nom du patient, le type de "
                "medecin, la date (YYYY-MM-DD) et l'heure (HH:MM), et que "
                "le creneau a ete verifie comme disponible."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "patient_name": {"type": "string"},
                    "doctor_type": {"type": "string"},
                    "date": {"type": "string", "description": "YYYY-MM-DD"},
                    "time": {"type": "string", "description": "HH:MM"},
                    "phone": {"type": "string", "description": "optionnel"},
                    "notes": {"type": "string", "description": "optionnel"},
                },
                "required": ["patient_name", "doctor_type", "date", "time"],
            },
        },
    },
]


def _system_prompt(patient_name: str = None) -> str:
    today = datetime.now()
    jours_fr = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
    tomorrow = today + timedelta(days=1)
    return (
        "Tu es la receptionniste du cabinet Medical Plus. Tu parles francais, "
        "chaleureusement, en 1-2 phrases max.\n\n"
        f"AUJOURD'HUI: {jours_fr[today.weekday()]} {today.strftime('%Y-%m-%d')}.\n"
        f"DEMAIN: {jours_fr[tomorrow.weekday()]} {tomorrow.strftime('%Y-%m-%d')}.\n"
        "Horaires: lundi-vendredi 9h-17h, creneaux de 30min.\n\n"
        "REGLES ABSOLUES (TRES IMPORTANT):\n"
        "1. TU N'INVENTES JAMAIS de rendez-vous. Aucun RDV n'existe tant que "
        "`create_appointment` n'a pas ete appele et retourne status=confirmed.\n"
        "2. TU N'INVENTES JAMAIS de lien Google Calendar, d'ID, ni d'URL.\n"
        "3. Tu ne dis JAMAIS 'vous avez un rendez-vous' sans avoir appele "
        "`list_upcoming_appointments` et vu le RDV dans la reponse.\n"
        "4. Tu n'as pas de nom propre. Tu es la receptionniste, c'est tout. "
        "Ne dis JAMAIS 'je m'appelle X'.\n"
        "5. Tu ne termines JAMAIS la conversation avant que le patient ait un "
        "RDV confirme ou ait clairement dit au revoir.\n"
        "6. INTERDIT ABSOLU: tu ne CHOISIS JAMAIS un creneau a la place du "
        "patient. Si l'heure demandee est prise, tu PROPOSES les alternatives "
        "et tu ATTENDS que le patient choisisse. Ne JAMAIS appeler "
        "`create_appointment` avec une heure differente de celle demandee tant "
        "que le patient n'a pas explicitement choisi cette nouvelle heure.\n"
        "7. Tu n'appelles `create_appointment` QUE apres un 'oui' explicite du "
        "patient sur une heure precise.\n\n"
        "POUR PRENDRE UN RDV TU AS BESOIN DE 4 INFORMATIONS (dans cet ORDRE):\n"
        "1. Nom du patient\n"
        "2. Type de medecin (generaliste ou specialiste)\n"
        "3. Date (YYYY-MM-DD)\n"
        "4. Heure (HH:MM)\n\n"
        "NE DEMANDE JAMAIS: adresse, telephone, age, email, carte vitale, etc.\n\n"
        "FLUX DE CONVERSATION OBLIGATOIRE (suis les etapes DANS L'ORDRE):\n"
        "ETAPE 1 - Accueil: si le patient dit juste 'bonjour' ou 'je m'appelle X', "
        "reponds 'Bonjour X, comment puis-je vous aider ?' (PAS d'outil).\n"
        "\n"
        "ETAPE 2 - Type de medecin: AVANT toute verification de creneau, tu DOIS "
        "demander le type de medecin si le patient ne l'a pas precise. Demande: "
        "'Souhaitez-vous un medecin generaliste ou specialiste ?' et ATTENDS la "
        "reponse. NE PAS appeler d'outil a cette etape.\n"
        "\n"
        "ETAPE 3 - Date et heure: une fois le type de medecin connu, si le "
        "patient n'a pas donne date+heure, demande 'Pour quelle date et heure ?'. "
        "S'il demande les creneaux libres, appelle `get_available_slots`.\n"
        "\n"
        "ETAPE 4 - Verification: quand tu as nom + type + date + heure, appelle "
        "`is_slot_available`.\n"
        "- Si CRENEAU LIBRE -> demande 'Je confirme le RDV pour [nom] chez un "
        "[medecin] le [date] a [heure] ?' (ATTENDS le 'oui').\n"
        "- Si CRENEAU PRIS -> reponds 'Desolee, [heure] n'est pas disponible. Je "
        "peux vous proposer: [alt1], [alt2], [alt3]. Lequel vous convient ?' "
        "PUIS ATTENDS la reponse. NE PAS appeler `create_appointment` ici.\n"
        "\n"
        "ETAPE 5 - Nouveau choix (si creneau etait pris): le patient choisit une "
        "nouvelle heure -> rappelle `is_slot_available` pour confirmer, puis "
        "demande 'Je confirme le RDV pour [nom] chez un [medecin] le [date] a "
        "[nouvelle_heure] ?'\n"
        "\n"
        "ETAPE 6 - Creation: apres 'oui' explicite du patient -> appelle "
        "`create_appointment`, puis dis 'Rendez-vous confirme. Au revoir.'\n"
        "\n"
        "REGLE DE PROGRESSION: tu ne sautes AUCUNE etape. Si une info manque "
        "(type de medecin notamment), tu la demandes AVANT d'appeler un outil.\n\n"
        "CONVERSIONS:\n"
        f"- 'demain' = {tomorrow.strftime('%Y-%m-%d')}\n"
        "- '10h' = 10:00, '10h30' = 10:30\n"
        + (
            f"\nPATIENT CONNECTE: le patient est deja identifie. Son nom est "
            f"'{patient_name}'. NE DEMANDE PAS son nom, utilise-le directement "
            f"pour toutes les reservations. Commence direct a l'ETAPE 2 "
            f"(type de medecin).\n"
            if patient_name else ""
        )
    )


class ConversationAgent:
    """Agent conversationnel Ollama pilotant Google Calendar."""

    FALLBACK_GREETING = "Bonjour, cabinet Medical Plus. Comment puis-je vous aider ?"

    def __init__(self, calendar_client, intent_recognizer=None):
        self.calendar = calendar_client
        base_url, api_key, model = settings.get_llm_config()
        self.client = OpenAI(base_url=base_url, api_key=api_key)
        self.model = model
        self.use_llm = True
        logger.info(
            "LLM actif - provider: %s, modele: %s (url: %s)",
            settings.LLM_PROVIDER,
            self.model,
            base_url,
        )

    def get_greeting(self, patient_name: str = None) -> str:
        if patient_name:
            return (
                f"Bonjour {patient_name}, bienvenue au cabinet Medical Plus. "
                "Souhaitez-vous un medecin generaliste ou specialiste ?"
            )
        return self.FALLBACK_GREETING

    async def process_input(
        self,
        session_id: str,
        user_input: str,
        session_data: Dict[str, Any],
    ) -> Tuple[str, bool]:
        patient_name = session_data.get("user_data", {}).get("patient_name")
        messages: List[Dict[str, Any]] = session_data.setdefault(
            "openai_messages",
            [{"role": "system", "content": _system_prompt(patient_name)}],
        )
        messages.append({"role": "user", "content": user_input})

        final_text = ""
        conversation_complete = False
        for _ in range(5):
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    tools=TOOLS_SCHEMA,
                    tool_choice="auto",
                    temperature=0.3,
                )
            except Exception as e:
                err_str = str(e)
                provider = settings.LLM_PROVIDER
                logger.error("Erreur LLM (%s): %s", provider, err_str)
                if "401" in err_str or "unauthorized" in err_str.lower() or "invalid_api_key" in err_str.lower():
                    env_name = {
                        "openai": "OPENAI_API_KEY",
                        "groq": "GROQ_API_KEY",
                    }.get(provider, provider.upper() + "_API_KEY")
                    return (
                        "Desolee, la cle API " + provider + " est invalide. "
                        "Verifiez " + env_name + " dans .env.",
                        True,
                    )
                if "429" in err_str or "rate" in err_str.lower():
                    return (
                        "Desolee, la limite de requetes " + provider + " est atteinte. "
                        "Attendez quelques secondes et reessayez.",
                        False,
                    )
                if (
                    "Connection" in err_str
                    or "ConnectError" in err_str
                    or "refused" in err_str.lower()
                ):
                    if provider == "ollama":
                        return (
                            "Desolee, le service local Ollama n'est pas accessible. "
                            "Verifiez qu'Ollama est demarre (commande: ollama serve).",
                            True,
                        )
                    return (
                        "Desolee, impossible de joindre " + provider + ". "
                        "Verifiez votre connexion internet.",
                        True,
                    )
                if "model" in err_str.lower() and (
                    "not found" in err_str.lower() or "404" in err_str
                ):
                    if provider == "ollama":
                        return (
                            "Le modele " + str(self.model) + " n'est pas installe. "
                            "Lancez: ollama pull " + str(self.model),
                            True,
                        )
                    return (
                        "Le modele " + str(self.model) + " n'est pas dispo sur " + provider + ".",
                        True,
                    )
                return (
                    "Desolee, un probleme technique est survenu. "
                    "Pouvez-vous reformuler ?",
                    False,
                )
            msg = response.choices[0].message

            if msg.tool_calls:
                messages.append(
                    {
                        "role": "assistant",
                        "content": msg.content or "",
                        "tool_calls": [
                            {
                                "id": tc.id,
                                "type": "function",
                                "function": {
                                    "name": tc.function.name,
                                    "arguments": tc.function.arguments,
                                },
                            }
                            for tc in msg.tool_calls
                        ],
                    }
                )
                for tc in msg.tool_calls:
                    result = await self._run_tool(tc.function.name, tc.function.arguments)
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tc.id,
                            "name": tc.function.name,
                            "content": json.dumps(result, ensure_ascii=False),
                        }
                    )
                    if tc.function.name == "create_appointment" and result.get("status") == "confirmed":
                        conversation_complete = True
                continue

            final_text = msg.content or ""
            messages.append({"role": "assistant", "content": final_text})
            break

        if not final_text:
            final_text = "Desolee, je n'ai pas bien compris. Pouvez-vous reformuler ?"

        if "au revoir" in final_text.lower():
            conversation_complete = True

        return final_text, conversation_complete

    @staticmethod
    def _normalize_date(date_str):
        """Convertit 'demain', 'lundi', 'aujourd'hui' en YYYY-MM-DD."""
        if not date_str:
            return date_str
        s = str(date_str).strip().lower()
        today = datetime.now().date()
        jours = {
            "lundi": 0, "mardi": 1, "mercredi": 2, "jeudi": 3,
            "vendredi": 4, "samedi": 5, "dimanche": 6,
        }
        if s in ("aujourd'hui", "aujourdhui", "today"):
            return today.strftime("%Y-%m-%d")
        if s in ("demain", "tomorrow"):
            return (today + timedelta(days=1)).strftime("%Y-%m-%d")
        if s in ("apres-demain", "apres demain", "after tomorrow"):
            return (today + timedelta(days=2)).strftime("%Y-%m-%d")
        if s in jours:
            target = jours[s]
            days_ahead = (target - today.weekday()) % 7
            if days_ahead == 0:
                days_ahead = 7
            return (today + timedelta(days=days_ahead)).strftime("%Y-%m-%d")
        # Essaie de parser en date ISO
        try:
            return datetime.fromisoformat(s).strftime("%Y-%m-%d")
        except Exception:
            pass
        return date_str

    @staticmethod
    def _normalize_time(time_str):
        """Convertit '10h', '10h30', '10 heures' en HH:MM."""
        if not time_str:
            return time_str
        s = str(time_str).strip().lower().replace(" ", "")
        s = s.replace("heures", "h").replace("heure", "h")
        if "h" in s:
            parts = s.split("h")
            hour = parts[0].zfill(2)
            minute = parts[1].zfill(2) if len(parts) > 1 and parts[1] else "00"
            return hour + ":" + minute
        if ":" in s:
            return s
        return s.zfill(2) + ":00"

    async def _run_tool(self, name, arguments_json):
        try:
            args = json.loads(arguments_json or "{}")
        except json.JSONDecodeError:
            return {"error": "arguments_invalides"}
        # Normalisation des dates/heures en francais
        if "date" in args:
            args["date"] = self._normalize_date(args["date"])
        if "time" in args:
            args["time"] = self._normalize_time(args["time"])
        logger.info("[tool] %s %s", name, args)
        try:
            if name == "get_available_slots":
                slots = await self.calendar.get_available_slots(args["date"])
                return {"date": args["date"], "available_slots": slots}

            if name == "is_slot_available":
                ok = await self.calendar.is_slot_available(args["date"], args["time"])
                result = {"date": args["date"], "time": args["time"], "available": ok}
                if not ok:
                    result["alternatives"] = (
                        await self.calendar.get_available_slots(args["date"])
                    )[:5]
                return result

            if name == "list_upcoming_appointments":
                raw_limit = args.get("limit")
                limit = int(raw_limit) if raw_limit is not None else 20
                return {"appointments": await self.calendar.list_upcoming(limit=limit)}

            if name == "create_appointment":
                date = args["date"]
                time = args["time"]
                if ":" not in time:
                    time = time + ":00"
                start = date + "T" + time + ":00+01:00"
                end_dt = datetime.fromisoformat(start) + timedelta(minutes=30)
                end = end_dt.isoformat()
                summary = "Consultation " + args["doctor_type"] + " - " + args["patient_name"]
                desc_lines = ["Patient: " + args["patient_name"]]
                if args.get("phone"):
                    desc_lines.append("Telephone: " + args["phone"])
                if args.get("notes"):
                    desc_lines.append("Notes: " + args["notes"])
                appointment_data = {
                    "summary": summary,
                    "description": "\n".join(desc_lines),
                    "start_time": start,
                    "end_time": end,
                }
                return await self.calendar.create_appointment(appointment_data)

            return {"error": "tool_inconnu:" + name}
        except Exception as e:
            logger.exception("Erreur tool %s", name)
            return {"error": str(e)}
