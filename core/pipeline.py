"""
Wdoc.ai - Pipeline Principal
Orchestre : Parser → Agent IA → Style Engine → Vérification intégrité
"""

import json
import os
import tempfile
from pathlib import Path
from typing import Optional

from parser import DocxParser, parse_docx, DocumentAST
from style_engine import StyleEngine, StyleInstruction
from agent import WdocAgent, MockWdocAgent, AgentResponse


class WdocPipeline:
    """
    Pipeline complet de traitement d'un document.
    Usage :
        pipeline = WdocPipeline(api_key="sk-ant-...")
        result = pipeline.run(
            source="contrat.docx",
            output="contrat_formatted.docx",
            prompt="Formate ce document comme un contrat juridique professionnel",
            context="contrat juridique commercial, droit français"
        )
    """

    def __init__(self, api_key: Optional[str] = None, mock: bool = False):
        self.engine = StyleEngine()
        if mock or not api_key:
            print("⚠️  Mode MOCK activé (pas d'appel API)")
            self.agent = MockWdocAgent()
        else:
            self.agent = WdocAgent(api_key=api_key)

    def run(
        self,
        source: str,
        output: str,
        prompt: str = "Analyse la structure sémantique et applique des styles professionnels cohérents.",
        context: str = "document professionnel",
        confidence_threshold: float = 0.7,
        dry_run: bool = False,
    ) -> dict:
        """
        Exécute le pipeline complet.
        
        Returns:
            dict avec les clés : success, integrity, stats, output_path
        """
        print(f"\n{'='*60}")
        print(f"🚀 WDOC.AI PIPELINE")
        print(f"{'='*60}")
        print(f"📄 Source : {source}")
        print(f"📁 Output : {output}")
        print(f"💬 Prompt : {prompt[:80]}...")

        # ÉTAPE 1 : Parser le document
        print(f"\n[1/4] Parsing du document...")
        parser = DocxParser(source)
        ast = parser.parse()
        print(f"  ✅ {ast.metadata['total_paragraphs']} paragraphes, "
              f"{ast.metadata['total_tables']} tables, "
              f"{ast.metadata['total_chars']} caractères")
        print(f"  🔑 Hash intégrité : {ast.integrity_hash[:16]}...")

        # ÉTAPE 2 : Analyse IA
        print(f"\n[2/4] Analyse IA (Agent Claude)...")
        agent_response = self.agent.analyze_layout(ast, prompt, context)
        print(f"  ✅ {len(agent_response.mappings)} mappings reçus")
        if agent_response.tokens_used > 0:
            print(f"  📊 Tokens utilisés : {agent_response.tokens_used}")

        # ÉTAPE 3 : Convertir en instructions
        print(f"\n[3/4] Conversion en StyleInstructions...")
        instructions = self.agent.mappings_to_instructions(
            agent_response.mappings,
            confidence_threshold=confidence_threshold
        )
        print(f"  ✅ {len(instructions)} instructions (seuil confidence: {confidence_threshold})")

        if dry_run:
            print(f"\n  [DRY RUN - aucun fichier écrit]")
            return {
                'success': True,
                'dry_run': True,
                'ast': ast,
                'mappings': agent_response.mappings,
                'instructions': [{'id': i.target_id, 'style': i.style} for i in instructions],
            }

        # ÉTAPE 4 : Appliquer les styles + vérification intégrité
        print(f"\n[4/4] Application des styles + vérification intégrité...")
        result = self.engine.apply(source, output, ast, instructions)

        if result['success']:
            print(f"  ✅ INTÉGRITÉ VALIDÉE — texte 100% identique")
            print(f"     Hash source : {result['integrity']['source_hash'][:16]}...")
            print(f"     Hash output : {result['integrity']['output_hash'][:16]}...")
        else:
            print(f"  ❌ VIOLATION D'INTÉGRITÉ DÉTECTÉE !")
            print(f"     Diff à la position : {result['integrity'].get('first_diff_at', 'N/A')}")
            print(f"     Source context : {result['integrity'].get('source_context', '')}")
            print(f"     Output context : {result['integrity'].get('output_context', '')}")

        # Rapport final
        applied = [r for r in result['instructions_applied'] if r['status'] == 'APPLIED']
        skipped = [r for r in result['instructions_applied'] if r['status'] == 'FROZEN_SKIPPED']
        not_found = [r for r in result['instructions_applied'] if r['status'] == 'NOT_FOUND']

        print(f"\n{'='*60}")
        print(f"📊 RAPPORT FINAL")
        print(f"{'='*60}")
        print(f"  Instructions appliquées : {len(applied)}")
        print(f"  Éléments gelés (ignorés) : {len(skipped)}")
        print(f"  IDs non trouvés         : {len(not_found)}")
        print(f"  Intégrité du texte      : {'✅ PASS' if result['success'] else '❌ FAIL'}")
        if result['success']:
            print(f"  Fichier de sortie       : {output}")
        print(f"{'='*60}\n")

        return {
            **result,
            'ast': ast,
            'agent_response': agent_response,
            'stats': {
                'paragraphs_total': ast.metadata['total_paragraphs'],
                'instructions_applied': len(applied),
                'instructions_skipped': len(skipped),
                'tokens_used': agent_response.tokens_used,
            }
        }

    def preview_analysis(self, source: str) -> str:
        """Retourne la représentation LLM-Friendly sans appeler l'API."""
        parser = DocxParser(source)
        ast = parser.parse()
        return parser.to_llm_representation(ast)


def run_lot1_test(docx_path: str, api_key: Optional[str] = None):
    """
    Test complet du Lot 1.
    Démontre que le pipeline fonctionne sans altérer le texte.
    """
    output_path = docx_path.replace('.docx', '_wdoc_formatted.docx')
    
    pipeline = WdocPipeline(api_key=api_key, mock=(api_key is None))
    
    result = pipeline.run(
        source=docx_path,
        output=output_path,
        prompt="Analyse la structure sémantique de ce document. Identifie les titres, sous-titres, corps de texte et citations.",
        context="document professionnel en français",
    )
    
    return result


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python pipeline.py <document.docx> [API_KEY]")
        print("       python pipeline.py <document.docx>        (mode mock)")
        sys.exit(1)
    
    docx_file = sys.argv[1]
    key = sys.argv[2] if len(sys.argv) > 2 else None
    
    result = run_lot1_test(docx_file, api_key=key)
    
    if result.get('success'):
        print("✅ LOT 1 VALIDÉ : zéro altération du texte prouvée mathématiquement.")
    else:
        print("❌ LOT 1 ÉCHEC : violation d'intégrité détectée.")
        sys.exit(1)
