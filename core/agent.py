"""
Wdoc.ai - Agent Claude (Metteur en page IA)
Interface avec l'API Anthropic Claude Sonnet 4-6.
Claude ne voit jamais le texte complet → seulement les previews de 8 mots.
Il retourne UNIQUEMENT un JSON de mapping de styles.
"""

import json
import re
import time
from dataclasses import dataclass
from typing import Optional
import anthropic

from parser import DocumentAST, DocxParser
from style_engine import StyleInstruction


# Le prompt système est ULTRA-strict pour éviter toute hallucination
SYSTEM_PROMPT = """Tu es un expert en mise en page de documents professionnels.
Tu analyses la structure sémantique d'un document Word et tu identifies le style approprié pour chaque paragraphe.

RÈGLES ABSOLUES :
1. Tu NE GÉNÈRES AUCUN TEXTE. Tu ne réécris, n'améliores, ni ne corriges quoi que ce soit.
2. Tu retournes UNIQUEMENT un objet JSON valide. Rien d'autre. Pas d'introduction, pas d'explication.
3. Tu travailles UNIQUEMENT sur la forme (le style), jamais sur le fond (le contenu).
4. Un élément marqué [GELÉ] ne doit JAMAIS apparaître dans ton mapping.
5. Si tu n'es pas certain du style, utilise "Normal" avec une confidence faible.

STYLES DISPONIBLES (use EXACTLY ces valeurs) :
- "Heading1" : titre principal de section
- "Heading2" : sous-titre de section  
- "Heading3" : sous-sous-titre
- "Title" : titre du document (généralement le 1er paragraphe)
- "Subtitle" : sous-titre du document
- "Normal" : corps de texte standard
- "Quote" : citation courte
- "IntenseQuote" : citation mise en valeur, bloc de définition
- "Caption" : légende d'image ou de tableau
- "ListParagraph" : élément de liste

FORMAT DE RÉPONSE (JSON uniquement, pas de markdown) :
{
  "mappings": [
    {
      "id": "para_XXXXXXXX",
      "detected_style": "Heading1",
      "confidence": 0.95,
      "reason": "Texte court, début de section"
    }
  ]
}"""


@dataclass
class AgentResponse:
    """Réponse parsée de l'agent Claude."""
    mappings: list[dict]
    raw_response: str
    tokens_used: int
    model: str


class WdocAgent:
    """
    Agent IA de mise en page.
    Communique avec Claude via l'API Anthropic.
    """

    MODEL = "claude-sonnet-4-6"
    MAX_TOKENS = 4096

    def __init__(self, api_key: Optional[str] = None):
        self.client = anthropic.Anthropic(api_key=api_key)

    def analyze_layout(
        self,
        ast: DocumentAST,
        user_prompt: str = "Analyse la structure sémantique de ce document et retourne le mapping de styles optimal.",
        context: str = "document professionnel générique",
    ) -> AgentResponse:
        """
        Envoie la représentation LLM-Friendly à Claude.
        Retourne les mappings de styles à appliquer.
        """
        parser = DocxParser(ast.source_path)
        llm_repr = parser.to_llm_representation(ast)

        user_message = f"""CONTEXTE : {context}
CONSIGNE : {user_prompt}

{llm_repr}"""

        response = self.client.messages.create(
            model=self.MODEL,
            max_tokens=self.MAX_TOKENS,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_message}],
        )

        raw = response.content[0].text
        mappings = self._parse_mappings(raw)

        return AgentResponse(
            mappings=mappings,
            raw_response=raw,
            tokens_used=response.usage.input_tokens + response.usage.output_tokens,
            model=response.model,
        )

    def analyze_selection(
        self,
        para_ids: list[str],
        para_texts: list[str],
        instruction: str,
        is_content_edit: bool = False,
    ) -> dict:
        """
        Agent sélectif : travaille sur une sélection de paragraphes.
        Si is_content_edit=False → retourne uniquement des instructions de style.
        Si is_content_edit=True → peut retourner du texte de remplacement (opt-in explicite).
        """
        if is_content_edit:
            # Mode fond : génération de texte autorisée
            system = """Tu es un rédacteur expert. L'utilisateur t'a explicitement demandé de modifier le contenu d'un texte.
Retourne un JSON avec le texte de remplacement pour chaque paragraphe sélectionné.
Format : {"edits": [{"id": "para_XXXX", "new_text": "texte modifié"}]}"""
        else:
            # Mode forme : aucune génération de texte
            system = SYSTEM_PROMPT

        blocks = []
        for pid, text in zip(para_ids, para_texts):
            preview = ' '.join(text.split()[:12])
            blocks.append(f"[{pid}]: \"{preview}\"")

        user_message = f"""SÉLECTION ({len(para_ids)} paragraphes) :
{chr(10).join(blocks)}

INSTRUCTION : {instruction}"""

        response = self.client.messages.create(
            model=self.MODEL,
            max_tokens=2048,
            system=system,
            messages=[{"role": "user", "content": user_message}],
        )

        raw = response.content[0].text
        return self._parse_response(raw)

    def _parse_mappings(self, raw: str) -> list[dict]:
        """Parse la réponse JSON de Claude avec robustesse."""
        # Nettoyer les backticks markdown si présents
        clean = re.sub(r'```json\s*', '', raw)
        clean = re.sub(r'```\s*', '', clean)
        clean = clean.strip()

        try:
            data = json.loads(clean)
            mappings = data.get('mappings', [])
            # Validation légère
            valid = []
            for m in mappings:
                if 'id' in m and 'detected_style' in m:
                    valid.append(m)
            return valid
        except json.JSONDecodeError as e:
            # Tentative d'extraction partielle
            match = re.search(r'\{.*\}', clean, re.DOTALL)
            if match:
                try:
                    data = json.loads(match.group())
                    return data.get('mappings', [])
                except:
                    pass
            return []

    def _parse_response(self, raw: str) -> dict:
        clean = re.sub(r'```json\s*', '', raw)
        clean = re.sub(r'```\s*', '', clean).strip()
        try:
            return json.loads(clean)
        except:
            return {}

    def mappings_to_instructions(self, mappings: list[dict], confidence_threshold: float = 0.7) -> list[StyleInstruction]:
        """Convertit les mappings Claude en StyleInstructions pour le moteur."""
        instructions = []
        for m in mappings:
            confidence = m.get('confidence', 1.0)
            if confidence < confidence_threshold:
                continue  # Ignorer les suggestions peu fiables

            instructions.append(StyleInstruction(
                target_id=m['id'],
                action='apply_style',
                style=m['detected_style'],
            ))
        return instructions


class MockWdocAgent:
    """
    Agent de test sans appel API.
    Simule des réponses pour le développement local.
    """

    def analyze_layout(self, ast, user_prompt="", context="") -> AgentResponse:
        from parser import ParagraphNode
        mappings = []
        for i, elem in enumerate(ast.elements):
            if not isinstance(elem, ParagraphNode):
                continue
            if elem.is_frozen:
                continue

            text = elem.raw_text.strip()
            if not text:
                continue

            # Heuristiques simples pour les tests
            words = text.split()
            word_count = len(words)
            is_short = word_count <= 8
            is_upper = text == text.upper() and len(text) > 3
            has_number = words[0][0].isdigit() if words else False

            if i == 0 and is_short:
                style = "Title"
                confidence = 0.9
            elif is_short and (is_upper or has_number):
                style = "Heading1"
                confidence = 0.85
            elif is_short and word_count <= 6:
                style = "Heading2"
                confidence = 0.75
            else:
                style = "Normal"
                confidence = 0.95

            mappings.append({
                'id': elem.para_id,
                'detected_style': style,
                'confidence': confidence,
                'reason': 'mock analysis',
            })

        return AgentResponse(
            mappings=mappings,
            raw_response='{"mappings": [...]}',
            tokens_used=0,
            model='mock',
        )

    def analyze_selection(
        self,
        para_ids: list,
        para_texts: list,
        instruction: str,
        is_content_edit: bool = False,
    ) -> dict:
        if is_content_edit:
            return {'edits': [{'id': pid, 'new_text': text} for pid, text in zip(para_ids, para_texts)]}

        mappings = []
        for pid, text in zip(para_ids, para_texts):
            words = text.split()
            is_short = len(words) <= 6
            style = 'Heading2' if is_short else 'Normal'
            mappings.append({'id': pid, 'detected_style': style, 'confidence': 0.8, 'reason': 'mock'})
        return {'mappings': mappings}

    def mappings_to_instructions(self, mappings, confidence_threshold=0.7):
        agent = WdocAgent.__new__(WdocAgent)
        return WdocAgent.mappings_to_instructions(agent, mappings, confidence_threshold)
