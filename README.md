# Wdoc.ai — Studio de mise en page intelligente

SaaS de mise en page documentaire propulsé par Claude Sonnet 4.6.
**Règle d'or : aucun mot n'est jamais modifié sans votre consentement explicite.**

---

## Architecture

```
wdoc-ai/
├── .github/workflows/
│   └── ci.yml               # CI/CD GitHub Actions (tests, lint, intégrité, Docker)
├── api/
│   └── main.py              # FastAPI backend (upload, format, download)
├── core/
│   ├── __init__.py
│   ├── parser.py            # Parsing .docx → DocumentAST (JSON structuré)
│   ├── style_engine.py      # Application des styles OpenXML (sans toucher au texte)
│   ├── agent.py             # Interface Claude API + agent mock pour les tests
│   └── pipeline.py          # Orchestrateur : Parser → Agent → Engine → Intégrité
├── docker/
│   ├── Dockerfile.api       # Image backend Python
│   └── Dockerfile.frontend  # Image frontend Node
├── docs/
│   └── Architecture-Features.docx
├── frontend/
│   ├── src/
│   │   ├── api/wdocApi.js       # Client HTTP vers l'API backend
│   │   ├── components/          # Composants React + CSS Modules
│   │   ├── store/useWdocStore.js # État global Zustand
│   │   ├── styles/              # Styles globaux
│   │   ├── App.jsx
│   │   └── main.jsx
│   ├── index.html
│   ├── package.json
│   ├── studio.html          # Interface standalone (no build)
│   └── vite.config.js
├── scripts/
│   └── start.sh             # Script de démarrage développeur
├── tests/
│   └── test_wdoc.py         # Suite de tests (Lots 1 & 2)
├── .env.example
├── .gitignore
├── docker-compose.yml
├── README.md
└── requirements.txt
```

---

## Démarrage rapide

### Option 1 : Docker (recommandé)

```bash
# Cloner le repo
git clone https://github.com/VOTRE_USER/wdoc-ai.git
cd wdoc-ai

# Lancer automatiquement
./scripts/start.sh

# → Studio : http://localhost:5173
# → API :    http://localhost:8000
# → Docs :   http://localhost:8000/docs
```

### Option 2 : Manuel

#### Backend Python
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...   # Sans clé → mode mock automatique
cd api && python main.py
```

#### Frontend React
```bash
cd frontend && npm install && npm run dev
```

### Tests

```bash
# Via Docker
docker compose --profile test up tests

# Ou manuellement
PYTHONPATH=core python -m pytest tests/ -v
```

---

## Preuve d'intégrité (Lot 1)

```python
from core.pipeline import WdocPipeline

pipeline = WdocPipeline(api_key="sk-ant-...")
result = pipeline.run(
    source="contrat.docx",
    output="contrat_formatted.docx",
    prompt="Formate comme un contrat juridique professionnel",
    context="droit des affaires français",
)

# Garantie mathématique :
assert result['integrity']['source_hash'] == result['integrity']['output_hash']
# SHA-256 identique → zéro altération du texte
```

---

## Endpoints API

| Méthode | Endpoint | Description |
|---------|----------|-------------|
| POST | `/upload` | Upload d'un .docx, retourne `session_id` |
| POST | `/format` | Mise en page globale via l'IA |
| POST | `/format/selection` | Mise en page d'une sélection de paragraphes |
| GET | `/document/{id}/elements` | Liste des éléments du document |
| GET | `/document/{id}/llm-preview` | Debug : représentation LLM-Friendly |
| GET | `/download/{output_id}` | Téléchargement du fichier formaté |
| DELETE | `/session/{id}` | Suppression manuelle (RGPD) |

---

## Flux de données

```
1. Upload .docx
       ↓
2. Parser → DocumentAST
   (JSON : para_id, style, texte brut, hash SHA-256)
       ↓
3. Agent Claude
   (reçoit les 8 premiers mots par paragraphe, JAMAIS le texte complet)
   (retourne uniquement un JSON de mapping de styles)
       ↓
4. Style Engine
   (modifie <w:pPr> dans le XML, ne touche JAMAIS à <w:t>)
       ↓
5. Vérification d'intégrité
   (SHA-256 source == SHA-256 output → PASS ou REJET)
       ↓
6. Download .docx formaté
   (suppression automatique après 1h - RGPD)
```

---

## Lots de développement

| Lot | Statut | Description |
|-----|--------|-------------|
| **Lot 1** | ✅ **VALIDÉ** | Parser + Agent + Engine + Test intégrité (14/14 tests) |
| **Lot 2** | ✅ **VALIDÉ** | API FastAPI + édition sélective par ID |
| **Lot 3** | ✅ **Prototype** | Studio HTML (WYSIWYG, sélection, prompts) |
| **Lot 4** | 🔧 À compléter | Stripe, Auth0/Supabase, suppression auto |

---

## Sécurité & RGPD

- **Zero data retention** : les fichiers sont supprimés automatiquement après 1h
- **API Claude** : utilisation en mode business (pas d'entraînement sur vos données)
- **Claude ne voit jamais le texte complet** : seulement les 8 premiers mots de chaque paragraphe
- **Vérification cryptographique** : SHA-256 garantit l'intégrité

---

## Variables d'environnement

```bash
ANTHROPIC_API_KEY=sk-ant-...     # Clé API Anthropic (requis en production)
PORT=8000                         # Port du serveur (défaut: 8000)
```

---

## Roadmap Lot 4

Pour finaliser le SaaS commercial :

- [ ] Intégration Stripe (crédits par document ou abonnement mensuel)
- [ ] Auth (Supabase ou Auth0) + dashboard utilisateur
- [ ] Suppression automatique des fichiers via job scheduler
- [ ] Rate limiting par utilisateur
- [ ] Déploiement (Railway, Render ou AWS Lambda)
- [ ] Monitoring (Sentry + métriques de tokenisation)
