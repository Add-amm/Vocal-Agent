# Dockerfile pour l'agent vocal de prise de rendez-vous
FROM python:3.11-slim

WORKDIR /app

# Installer les dépendances système nécessaires
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    portaudio19-dev \
    ffmpeg \
    libportaudio2 \
    libportaudiocpp0 \
    libsndfile1 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copier les requirements et installer les dépendances Python
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copier tout le code de l'application
COPY app/ ./app/

# Créer les dossiers nécessaires
RUN mkdir -p audio_input audio_output data

# .env est injecté via docker-compose env_file — ne pas COPY ici

# Exposer le port
EXPOSE 8000

# Variable d'environnement
ENV PYTHONPATH=/app

# Commande de démarrage
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]