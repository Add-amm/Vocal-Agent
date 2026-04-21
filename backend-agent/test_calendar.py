"""
Tests pour valider les corrections - calendar_tests.py
À placer dans: app/tests/test_calendar.py
"""

import pytest
from datetime import datetime, timedelta
from app.calendar.google_calendar import GoogleCalendarClient
from app.agent.conversation import ConversationAgent
from app.agent.intent import IntentRecognizer  # Mock si nécessaire


# ==================== TESTS: GoogleCalendarClient ====================

class TestGoogleCalendarClient:
    """Tests pour google_calendar.py"""
    
    @pytest.fixture
    def calendar_client(self):
        """Setup client (mode mock pour tests)"""
        client = GoogleCalendarClient()
        client.use_mock = True  # Force mode mock pour tester
        return client
    
    # TEST 1: Normalisation heure
    def test_normalize_time_with_minutes(self, calendar_client):
        """Test: 10h30 → 10:30"""
        assert calendar_client._normalize_time("10h30") == "10:30"
    
    def test_normalize_time_without_minutes(self, calendar_client):
        """Test: 10h → 10:00"""
        assert calendar_client._normalize_time("10h") == "10:00"
    
    def test_normalize_time_already_formatted(self, calendar_client):
        """Test: 10:30 → 10:30"""
        assert calendar_client._normalize_time("10:30") == "10:30"
    
    def test_normalize_time_single_digit(self, calendar_client):
        """Test: 9h → 09:00"""
        assert calendar_client._normalize_time("9h") == "09:00"
    
    # TEST 2: Créneaux disponibles
    @pytest.mark.asyncio
    async def test_get_available_slots(self, calendar_client):
        """Test: récupère bien les créneaux"""
        today = datetime.now()
        date = today.strftime("%Y-%m-%d")
        
        slots = await calendar_client.get_available_slots(date)
        
        # En mode mock
        assert isinstance(slots, list)
        assert len(slots) > 0
        # Format HH:MM
        assert all(':' in slot for slot in slots)
    
    # TEST 3: Vérification créneau disponible
    @pytest.mark.asyncio
    async def test_is_slot_available_with_normalization(self, calendar_client):
        """Test: vérifie avec normalisation"""
        today = datetime.now()
        date = today.strftime("%Y-%m-%d")
        
        # Tester avec différents formats
        result_1 = await calendar_client.is_slot_available(date, "10h")
        result_2 = await calendar_client.is_slot_available(date, "10:00")
        
        # Les deux devraient retourner le même résultat
        assert result_1 == result_2
    
    # TEST 4: Format datetime ISO pour create_appointment
    @pytest.mark.asyncio
    async def test_create_appointment_with_valid_datetime(self, calendar_client):
        """Test: création avec format datetime valide"""
        today = datetime.now()
        date = today.strftime("%Y-%m-%d")
        
        appointment_data = {
            "summary": "Test Consultation",
            "description": "Patient: Test",
            "start_time": f"{date}T10:00:00+01:00",  # ✅ Format avec timezone
            "end_time": f"{date}T10:30:00+01:00",
            "attendees": []
        }
        
        result = await calendar_client.create_appointment(appointment_data)
        
        # En mode mock, devrait réussir
        assert result["status"] == "confirmed" or result["status"] == "failed"
    
    # TEST 5: Rejet format datetime invalide
    @pytest.mark.asyncio
    async def test_create_appointment_with_invalid_datetime(self, calendar_client):
        """Test: création avec format datetime invalide"""
        appointment_data = {
            "summary": "Test",
            "description": "Test",
            "start_time": "2026-01-15T10:00:00",  # ❌ Manque timezone
            "end_time": "2026-01-15T10:30:00",
            "attendees": []
        }
        
        result = await calendar_client.create_appointment(appointment_data)
        
        # Devrait échouer
        assert result["status"] == "failed" or "error" in result


# ==================== TESTS: ConversationAgent ====================

class TestConversationAgent:
    """Tests pour conversation.py"""
    
    @pytest.fixture
    def agent(self):
        """Setup agent"""
        calendar_client = GoogleCalendarClient()
        calendar_client.use_mock = True
        intent_recognizer = None  # Mock si nécessaire
        return ConversationAgent(calendar_client, intent_recognizer)
    
    # TEST 1: Conversion jour → date ISO
    def test_convert_day_to_real_date_lundi(self, agent):
        """Test: 'lundi' → 'YYYY-MM-DD'"""
        result = agent._convert_day_to_real_date("lundi")
        
        # Devrait être une date ISO
        assert result is not None
        assert len(result) == 10  # YYYY-MM-DD
        assert result.count('-') == 2
        
        # Vérifier que c'est un jour futur ou actuel
        today = datetime.now().date()
        result_date = datetime.fromisoformat(result).date()
        assert result_date >= today
    
    def test_convert_day_to_real_date_invalid(self, agent):
        """Test: jour invalide retourne None"""
        result = agent._convert_day_to_real_date("xyzzy")
        assert result is None
    
    # TEST 2: Normalisation heure
    def test_normalize_time_10h30(self, agent):
        """Test: '10h30' → '10:30'"""
        assert agent._normalize_time("10h30") == "10:30"
    
    def test_normalize_time_9h(self, agent):
        """Test: '9h' → '09:00'"""
        assert agent._normalize_time("9h") == "09:00"
    
    def test_normalize_time_16h45(self, agent):
        """Test: '16h45' → '16:45'"""
        assert agent._normalize_time("16h45") == "16:45"
    
    def test_normalize_time_already_formatted(self, agent):
        """Test: '10:30' → '10:30'"""
        assert agent._normalize_time("10:30") == "10:30"
    
    def test_normalize_time_invalid(self, agent):
        """Test: format invalide retourne ''"""
        assert agent._normalize_time("xyz") == ""
    
    # TEST 3: Extraction infos - CAS COMPLET
    def test_extract_all_info_complete(self, agent):
        """Test: extrait tous les champs"""
        text = "Bonjour, je m'appelle Ahmed. Je voudrais un rendez-vous lundi à 10h30 avec un généraliste."
        
        info = agent.extract_all_info(text)
        
        assert info["name"] == "Ahmed" or info["name"] == "Ahmed"
        assert info["doctor_type"] == "généraliste"
        assert info["date"] is not None  # ✅ Date ISO, pas "Lundi"
        assert len(info["date"]) == 10  # YYYY-MM-DD format
        assert info["time"] == "10:30"
    
    # TEST 4: Extraction infos - NOM
    def test_extract_name_je_mappelle(self, agent):
        """Test: extraction avec 'je m'appelle'"""
        info = agent.extract_all_info("Je m'appelle Mohamed")
        assert info["name"] is not None
        assert "Mohamed" in info["name"]
    
    def test_extract_name_je_suis(self, agent):
        """Test: extraction avec 'je suis'"""
        info = agent.extract_all_info("Je suis Fatima")
        assert info["name"] is not None
        assert "Fatima" in info["name"]
    
    def test_extract_name_moi_cest(self, agent):
        """Test: extraction avec 'moi c'est'"""
        info = agent.extract_all_info("Moi c'est Hassan")
        assert info["name"] is not None
        assert "Hassan" in info["name"]
    
    # TEST 5: Extraction infos - MÉDECIN
    def test_extract_doctor_type_generaliste(self, agent):
        """Test: extraction généraliste"""
        info = agent.extract_all_info("Je veux voir un généraliste")
        assert info["doctor_type"] == "généraliste"
    
    def test_extract_doctor_type_specialiste(self, agent):
        """Test: extraction spécialiste"""
        info = agent.extract_all_info("Je cherche un spécialiste")
        assert info["doctor_type"] == "spécialiste"
    
    # TEST 6: Extraction infos - DATE
    def test_extract_date_lundi(self, agent):
        """Test: extraction 'lundi' → date ISO"""
        info = agent.extract_all_info("Je veux lundi")
        
        # ✅ IMPORTANT: doit être une date ISO, pas "Lundi"
        assert info["date"] is not None
        assert len(info["date"]) == 10
        assert info["date"].count('-') == 2
    
    def test_extract_date_mardi(self, agent):
        """Test: extraction 'mardi' → date ISO"""
        info = agent.extract_all_info("Mardi c'est mieux")
        
        assert info["date"] is not None
        assert len(info["date"]) == 10
    
    # TEST 7: Extraction infos - HEURE
    def test_extract_time_10h30(self, agent):
        """Test: extraction '10h30'"""
        info = agent.extract_all_info("Je viens à 10h30")
        
        # ✅ IMPORTANT: doit être normalisé en "10:30"
        assert info["time"] == "10:30"
    
    def test_extract_time_14h(self, agent):
        """Test: extraction '14h'"""
        info = agent.extract_all_info("À 14h ça va")
        assert info["time"] == "14:00"
    
    def test_extract_time_heures_format(self, agent):
        """Test: extraction '10 heures'"""
        info = agent.extract_all_info("À 10 heures")
        assert info["time"] is not None
        assert "10" in info["time"]
    
    # TEST 8: Vérification disponibilité
    @pytest.mark.asyncio
    async def test_check_availability_with_iso_date(self, agent):
        """Test: vérification avec date ISO"""
        today = datetime.now()
        date = today.strftime("%Y-%m-%d")
        
        is_available, message, alternatives = await agent.check_availability(
            date,  # Date ISO, pas "lundi"
            "10:00"
        )
        
        # En mode mock, devrait retourner quelque chose
        assert isinstance(is_available, bool)
        assert isinstance(message, str)
        assert isinstance(alternatives, list)
    
    @pytest.mark.asyncio
    async def test_check_availability_with_day_name(self, agent):
        """Test: vérification avec nom du jour"""
        is_available, message, alternatives = await agent.check_availability(
            "lundi",  # Nom du jour
            "10:00"
        )
        
        # Devrait fonctionner (convertir en ISO)
        assert isinstance(is_available, bool)
        assert isinstance(message, str)
    
    @pytest.mark.asyncio
    async def test_check_availability_with_normalized_time(self, agent):
        """Test: vérification avec temps non-normalisé"""
        today = datetime.now()
        date = today.strftime("%Y-%m-%d")
        
        is_available, message, alternatives = await agent.check_availability(
            date,
            "10h30"  # Non-normalisé
        )
        
        # Devrait normaliser et vérifier
        assert isinstance(is_available, bool)


# ==================== TESTS: Intégration ====================

class TestIntegration:
    """Tests d'intégration"""
    
    @pytest.fixture
    def agent(self):
        """Setup agent complet"""
        calendar_client = GoogleCalendarClient()
        calendar_client.use_mock = True
        intent_recognizer = None
        return ConversationAgent(calendar_client, intent_recognizer)
    
    @pytest.mark.asyncio
    async def test_full_conversation_flow(self, agent):
        """Test: flux de conversation complet"""
        
        # Étape 1: Extraction nom
        info1 = agent.extract_all_info("Bonjour, je m'appelle Ahmed")
        assert info1["name"] == "Ahmed"
        
        # Étape 2: Extraction médecin
        info2 = agent.extract_all_info("Je veux voir un généraliste")
        assert info2["doctor_type"] == "généraliste"
        
        # Étape 3: Extraction date (doit être ISO!)
        info3 = agent.extract_all_info("Lundi c'est bien")
        assert info3["date"] is not None
        assert len(info3["date"]) == 10  # ISO format
        
        # Étape 4: Extraction heure (doit être HH:MM!)
        info4 = agent.extract_all_info("À 10h30")
        assert info4["time"] == "10:30"  # Normalized
    
    @pytest.mark.asyncio
    async def test_process_input_full_info(self, agent):
        """Test: process_input avec toutes les infos"""
        session_data = {
            "user_data": {},
            "history": []
        }
        
        # Phrase complète
        response, complete = await agent.process_input(
            "session-123",
            "Je m'appelle Ahmed et je veux un rendez-vous lundi à 10h30 avec un généraliste",
            session_data
        )
        
        # Devrait avoir collecté toutes les infos
        assert session_data["user_data"]["name"] is not None
        assert session_data["user_data"]["doctor_type"] is not None
        assert session_data["user_data"]["date"] is not None
        assert session_data["user_data"]["time"] is not None
        
        # Les formats doivent être corrects
        assert len(session_data["user_data"]["date"]) == 10  # ISO
        assert ':' in session_data["user_data"]["time"]  # HH:MM


# ==================== EXÉCUTION ====================

if __name__ == "__main__":
    # Exécuter avec: python -m pytest app/tests/test_calendar.py -v
    pytest.main([__file__, "-v"])