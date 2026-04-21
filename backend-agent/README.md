# Agent Vocal de Prise de Rendez-vous

[![Python 3.11](https://img.shields.io/badge/python-3.11-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.104-green.svg)](https://fastapi.tiangolo.com/)
[![Docker](https://img.shields.io/badge/Docker-24.0-blue.svg)](https://www.docker.com/)

## 📋 Description

Agent vocal intelligent pour l'automatisation de la prise de rendez-vous médicaux par téléphone. L'agent utilise la reconnaissance vocale (Speech-to-Text), la synthèse vocale (Text-to-Speech), un LLM pour la compréhension du langage naturel, et s'intègre avec Google Calendar pour la gestion des disponibilités.

## 🚀 Fonctionnalités

- **Reconnaissance vocale** : Conversion de la parole en texte (OpenAI Whisper / SpeechRecognition)
- **Synthèse vocale** : Génération de réponses vocales naturelles (pyttsx3)
- **Compréhension du langage naturel** : Reconnaissance d'intentions et extraction d'entités (GPT)
- **Gestion de calendrier** : Vérification des disponibilités et création de rendez-vous (Google Calendar API)
- **Dialogue multi-tours** : Gestion complète des conversations avec états
- **Déploiement Docker** : Conteneurisation complète avec docker-compose

## 📦 Installation

### Prérequis

- Python 3.11+
- Docker et Docker Compose (optionnel)
- Compte Google Cloud avec Calendar API activée
- Clé API OpenAI (optionnelle, pour le LLM)

### Installation locale

```bash
# Cloner le repository
git clone https://github.com/your-repo/voice-appointment-agent.git
cd voice-appointment-agent

# Créer un environnement virtuel
python -m venv venv
source venv/bin/activate  # Sur Windows: venv\Scripts\activate

# Installer les dépendances
pip install -r requirements.txt

# Configurer les variables d'environnement
cp .env.example .env
# Éditer .env avec vos clés API

# Lancer l'application
uvicorn app.main:app --reload