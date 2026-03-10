#!/bin/bash
# ─────────────────────────────────────────────────────────────────────────────
# Wdoc.ai — Script de démarrage pour les développeurs
# Usage : ./scripts/start.sh
# ─────────────────────────────────────────────────────────────────────────────

set -e

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
BLUE='\033[0;34m'
NC='\033[0m'

echo ""
echo -e "${BLUE}╔═══════════════════════════════════════╗${NC}"
echo -e "${BLUE}║        Wdoc.ai — Démarrage            ║${NC}"
echo -e "${BLUE}╚═══════════════════════════════════════╝${NC}"
echo ""

# 1. Vérifier Docker
if ! command -v docker &> /dev/null; then
    echo -e "${RED}❌ Docker non trouvé. Installe Docker Desktop : https://www.docker.com/products/docker-desktop${NC}"
    exit 1
fi

if ! docker info &> /dev/null; then
    echo -e "${RED}❌ Docker ne tourne pas. Lance Docker Desktop puis réessaie.${NC}"
    exit 1
fi

echo -e "${GREEN}✅ Docker détecté${NC}"

# 2. Créer .env.local si absent
if [ ! -f .env.local ]; then
    cp .env.example .env.local
    echo -e "${YELLOW}⚠️  Fichier .env.local créé depuis .env.example${NC}"
    echo -e "${YELLOW}   → Ajoute ta clé ANTHROPIC_API_KEY dans .env.local pour activer l'IA${NC}"
    echo -e "${YELLOW}   → Sans clé, le mode mock sera utilisé (aucun appel API)${NC}"
    echo ""
fi

# 3. Lire la clé API
if grep -q "sk-ant-api03-" .env.local; then
    echo -e "${GREEN}✅ Clé Anthropic détectée — mode production${NC}"
else
    echo -e "${YELLOW}⚠️  Pas de clé Anthropic — mode mock activé${NC}"
fi

# 4. Lancer docker compose
echo ""
echo -e "${BLUE}🚀 Lancement de l'environnement Docker...${NC}"
echo ""

docker compose up --build -d

# 5. Attendre que les services soient prêts
echo ""
echo -e "${BLUE}⏳ Attente des services...${NC}"

TIMEOUT=30
ELAPSED=0
while ! curl -sf http://localhost:8000/ > /dev/null 2>&1; do
    sleep 2
    ELAPSED=$((ELAPSED + 2))
    if [ $ELAPSED -ge $TIMEOUT ]; then
        echo -e "${RED}❌ L'API ne répond pas après ${TIMEOUT}s${NC}"
        echo "   Logs : docker compose logs api"
        exit 1
    fi
    echo -n "."
done

echo ""
echo ""
echo -e "${GREEN}╔═══════════════════════════════════════╗${NC}"
echo -e "${GREEN}║  ✅ Wdoc.ai est prêt !                ║${NC}"
echo -e "${GREEN}╚═══════════════════════════════════════╝${NC}"
echo ""
echo -e "  🖥️  Studio :   ${BLUE}http://localhost:5173${NC}"
echo -e "  🔧  API :      ${BLUE}http://localhost:8000${NC}"
echo -e "  📖  Docs API : ${BLUE}http://localhost:8000/docs${NC}"
echo ""
echo -e "  Pour arrêter : ${YELLOW}docker compose down${NC}"
echo -e "  Pour les logs : ${YELLOW}docker compose logs -f${NC}"
echo -e "  Pour les tests : ${YELLOW}docker compose --profile test up tests${NC}"
echo ""
