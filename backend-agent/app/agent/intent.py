"""Intent recognition - stub (plus utilise, remplace par function calling Ollama).

Ce module est conserve pour compatibilite avec main.py mais ne fait plus
rien. Toute la logique d'intent est maintenant dans ConversationAgent via
les tools Ollama.
"""

import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)


class IntentRecognizer:
    """Stub conserve pour compatibilite - fait rien."""

    def __init__(self):
        logger.info("IntentRecognizer: stub (logique deplacee dans ConversationAgent)")

    async def recognize_intent(
        self, user_input: str, context: Dict[str, Any]
    ) -> Dict[str, Any]:
        return {"intent": "unknown", "entities": {}, "confidence": 0.0}
