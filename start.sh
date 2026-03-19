#!/bin/bash
set -e

echo "═══════════════════════════════════════"
echo "  Agent Support N1 – Démarrage"
echo "═══════════════════════════════════════"

# Check API key
if [ -z "$ANTHROPIC_API_KEY" ] && [ ! -f .env ]; then
  echo "⚠️  ATTENTION: ANTHROPIC_API_KEY non définie"
  echo "   Copiez .env.example vers .env et ajoutez votre clé API"
  echo ""
fi

# Install deps if needed
if [ ! -d "venv" ]; then
  echo "📦 Création de l'environnement virtuel..."
  python3 -m venv venv
fi

source venv/bin/activate
echo "📦 Installation des dépendances..."
pip install -q -r requirements.txt

echo "🚀 Démarrage du serveur sur http://localhost:8000"
echo "📊 Dashboard: http://localhost:8000"
echo "📚 API Docs:  http://localhost:8000/docs"
echo ""

cd backend
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
