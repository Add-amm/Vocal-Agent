"""Script à lancer UNE FOIS pour autoriser l'accès à Google Calendar.

Usage:
    python authorize_google.py

Il ouvre votre navigateur, vous demande de vous connecter à votre compte
Google et génère le fichier token.pickle que l'application utilisera
ensuite automatiquement.
"""

import os
import pickle
import sys

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ['https://www.googleapis.com/auth/calendar']
CREDENTIALS = os.environ.get('GOOGLE_CREDENTIALS_PATH', 'credentials.json')
TOKEN = os.environ.get('GOOGLE_TOKEN_PATH', 'token.pickle')


def main():
    if not os.path.exists(CREDENTIALS):
        print(f"[ERREUR] {CREDENTIALS} introuvable.")
        print("Téléchargez les credentials OAuth depuis la Google Cloud Console:")
        print("  https://console.cloud.google.com/apis/credentials")
        sys.exit(1)

    creds = None
    if os.path.exists(TOKEN):
        try:
            with open(TOKEN, 'rb') as f:
                creds = pickle.load(f)
        except Exception:
            creds = None

    if creds and creds.valid:
        print("[OK] Token déjà valide, rien à faire.")
        return

    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
            print("[OK] Token rafraîchi.")
        except Exception as e:
            print(f"[INFO] Refresh impossible ({e}), nouvelle autorisation requise.")
            creds = None

    if not creds or not creds.valid:
        flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS, SCOPES)
        # port=0 choisit un port libre automatiquement
        creds = flow.run_local_server(port=0, prompt='consent', access_type='offline')
        print("[OK] Autorisation reçue.")

    with open(TOKEN, 'wb') as f:
        pickle.dump(creds, f)
    print(f"[OK] Token sauvegardé dans {TOKEN}")
    print("Vous pouvez maintenant lancer: uvicorn app.main:app --reload")


if __name__ == "__main__":
    main()
