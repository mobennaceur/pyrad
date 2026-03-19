# Agent de Support N1 – Dashboard IA

Application qui remplace l'agent de support N1 en analysant automatiquement un dashboard de supervision, détectant les anomalies, et prenant des actions correctives autonomes grâce à Claude Opus 4.6.

## Fonctionnalités

- **Dashboard temps réel** : Métriques de performance pour 8 services (CPU, mémoire, latence, taux d'erreur)
- **Détection d'anomalies** : Génération automatique d'alertes avec seuils configurables
- **Agent IA N1** : Claude Opus 4.6 avec adaptive thinking analyse la situation et agit
- **Actions autonomes** :
  - Acquittement des alertes
  - Création de tickets d'incident (P1–P4)
  - Escalade vers N2
  - Consultation de runbooks
  - Analyse de tendances
  - Corrélation d'alertes
- **Visualisations** : Graphiques de tendance en temps réel
- **Interface moderne** : Dark mode, responsive

## Démarrage rapide

```bash
# 1. Configurer la clé API
cp .env.example .env
# Éditer .env et ajouter ANTHROPIC_API_KEY=sk-ant-...

# 2. Lancer l'application
chmod +x start.sh
./start.sh
```

Ou manuellement :

```bash
cd backend
pip install -r ../requirements.txt
uvicorn main:app --reload --port 8000
```

## Accès

- **Dashboard** : http://localhost:8000
- **API REST** : http://localhost:8000/docs

## Architecture

```
pyrad/
├── backend/
│   ├── main.py      # FastAPI – routes REST + SSE
│   ├── agent.py     # Agent Claude N1 avec tool use
│   ├── data.py      # Simulation métriques + état alertes/tickets
│   └── models.py    # Modèles Pydantic
├── frontend/
│   ├── index.html   # Dashboard SPA
│   ├── style.css    # UI dark mode
│   └── app.js       # Logique frontend + Chart.js
├── requirements.txt
└── start.sh
```

## API

| Endpoint | Méthode | Description |
|---|---|---|
| `GET /api/dashboard` | GET | État complet du dashboard |
| `POST /api/analyze` | POST | Déclencher l'analyse IA N1 |
| `GET /api/alerts` | GET | Liste des alertes |
| `POST /api/alerts/{id}/acknowledge` | POST | Acquitter une alerte |
| `POST /api/alerts/{id}/resolve` | POST | Résoudre une alerte |
| `POST /api/alerts/{id}/escalate` | POST | Escalader en N2 |
| `GET /api/tickets` | GET | Liste des tickets |
| `POST /api/tickets` | POST | Créer un ticket manuellement |

## Modèle IA

- **Modèle** : Claude Opus 4.6 (`claude-opus-4-6`)
- **Mode de réflexion** : Adaptive thinking
- **Outils** : 8 outils N1 (analyse, acquittement, tickets, escalade, runbooks)