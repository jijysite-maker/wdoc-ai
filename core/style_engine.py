"""
Wdoc.ai - Style Engine (Moteur de réécriture OpenXML)
Applique des styles sur un .docx sans modifier UNE SEULE lettre du texte.
Travaille directement sur le XML via lxml.
"""

import copy
import hashlib
import json
import zipfile
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Optional
from lxml import etree

from parser import DocumentAST, ParagraphNode, TableNode

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
W_NS = f'{{{W}}}'


@dataclass
class StyleInstruction:
    """Instruction de style à appliquer sur un paragraphe."""
    target_id: str           # para_id ou table_id
    action: str              # "apply_style", "set_alignment", "set_spacing", "set_bold_runs"
    style: Optional[str] = None          # ex: "Heading1"
    alignment: Optional[str] = None      # LEFT, CENTER, RIGHT, BOTH
    spacing_before: Optional[int] = None
    spacing_after: Optional[int] = None
    bold_pattern: Optional[str] = None   # regex pour cibler des mots à mettre en gras
    page_break_before: bool = False


class StyleEngine:
    """
    Applique des StyleInstructions sur un .docx.
    Garantie : le texte brut ne change jamais.
    """

    # Mapping style_id → propriétés XML à injecter dans <w:pPr>
    STYLE_DEFINITIONS = {
        'Heading1': {
            'pStyle': 'Heading1',
            'spacing_before': 480,
            'spacing_after': 240,
            'pageBreakBefore': False,
        },
        'Heading2': {
            'pStyle': 'Heading2',
            'spacing_before': 360,
            'spacing_after': 180,
        },
        'Heading3': {
            'pStyle': 'Heading3',
            'spacing_before': 240,
            'spacing_after': 120,
        },
        'Title': {
            'pStyle': 'Title',
            'spacing_before': 0,
            'spacing_after': 360,
        },
        'Subtitle': {
            'pStyle': 'Subtitle',
            'spacing_before': 0,
            'spacing_after': 240,
        },
        'Normal': {
            'pStyle': 'Normal',
            'spacing_before': 0,
            'spacing_after': 160,
        },
        'Quote': {
            'pStyle': 'Quote',
            'spacing_before': 120,
            'spacing_after': 120,
        },
        'IntenseQuote': {
            'pStyle': 'IntenseQuote',
            'spacing_before': 120,
            'spacing_after': 120,
        },
        'Caption': {
            'pStyle': 'Caption',
        },
        'ListParagraph': {
            'pStyle': 'ListParagraph',
        },
    }

    def apply(
        self,
        source_docx: str,
        output_docx: str,
        ast: DocumentAST,
        instructions: list[StyleInstruction],
    ) -> dict:
        """
        Applique les instructions et produit un nouveau .docx.
        Retourne un rapport avec le résultat du test d'intégrité.
        """
        # 1. Charger le XML du document source
        with zipfile.ZipFile(source_docx, 'r') as z:
            all_files = {name: z.read(name) for name in z.namelist()}

        xml_content = all_files['word/document.xml']
        tree = etree.fromstring(xml_content)
        body = tree.find(f'.//{W_NS}body')

        # 2. Construire un index para_id → élément XML
        # On doit retrouver dans le XML les paragraphes correspondant aux IDs
        # Stratégie : on re-parse dans l'ordre et on associe par position
        para_elements = body.findall(f'.//{W_NS}p')
        para_nodes = [e for e in ast.elements if isinstance(e, ParagraphNode)]

        id_to_xml = {}
        for i, (node, xml_p) in enumerate(zip(para_nodes, para_elements)):
            id_to_xml[node.para_id] = xml_p

        # 3. Appliquer chaque instruction
        results = []
        for instr in instructions:
            if instr.target_id not in id_to_xml:
                results.append({'id': instr.target_id, 'status': 'NOT_FOUND'})
                continue

            xml_p = id_to_xml[instr.target_id]
            node = next((n for n in para_nodes if n.para_id == instr.target_id), None)

            if node and node.is_frozen:
                results.append({'id': instr.target_id, 'status': 'FROZEN_SKIPPED'})
                continue

            if instr.action == 'apply_style' and instr.style:
                self._apply_paragraph_style(xml_p, instr.style, instr.page_break_before)
                results.append({'id': instr.target_id, 'status': 'APPLIED', 'style': instr.style})

            elif instr.action == 'set_alignment' and instr.alignment:
                self._set_alignment(xml_p, instr.alignment)
                results.append({'id': instr.target_id, 'status': 'APPLIED', 'alignment': instr.alignment})

        # 4. Sérialiser le XML modifié
        modified_xml = etree.tostring(tree, xml_declaration=True, encoding='UTF-8', standalone=True)
        all_files['word/document.xml'] = modified_xml

        # 5. Écrire le nouveau .docx
        with zipfile.ZipFile(output_docx, 'w', zipfile.ZIP_DEFLATED) as zout:
            for name, data in all_files.items():
                zout.writestr(name, data)

        # 6. TEST D'INTÉGRITÉ : vérification du texte brut
        integrity = self._verify_integrity(source_docx, output_docx, ast.integrity_hash)

        return {
            'success': integrity['match'],
            'integrity': integrity,
            'instructions_applied': results,
            'output': output_docx,
        }

    def _apply_paragraph_style(self, xml_p, style_id: str, page_break_before: bool = False):
        """
        Modifie UNIQUEMENT le <w:pPr> du paragraphe.
        Ne touche JAMAIS aux <w:r> (runs de texte).
        """
        style_def = self.STYLE_DEFINITIONS.get(style_id, {})

        # Récupérer ou créer <w:pPr>
        pPr = xml_p.find(f'{W_NS}pPr')
        if pPr is None:
            pPr = etree.SubElement(xml_p, f'{W_NS}pPr')
            xml_p.insert(0, pPr)

        # Appliquer le style
        pStyle = pPr.find(f'{W_NS}pStyle')
        if pStyle is None:
            pStyle = etree.SubElement(pPr, f'{W_NS}pStyle')
            pPr.insert(0, pStyle)
        pStyle.set(f'{W_NS}val', style_def.get('pStyle', style_id))

        # Espacement
        sb = style_def.get('spacing_before')
        sa = style_def.get('spacing_after')
        if sb is not None or sa is not None:
            spacing = pPr.find(f'{W_NS}spacing')
            if spacing is None:
                spacing = etree.SubElement(pPr, f'{W_NS}spacing')
            if sb is not None:
                spacing.set(f'{W_NS}before', str(sb))
            if sa is not None:
                spacing.set(f'{W_NS}after', str(sa))

        # Saut de page avant
        if page_break_before:
            pb = pPr.find(f'{W_NS}pageBreakBefore')
            if pb is None:
                pb = etree.SubElement(pPr, f'{W_NS}pageBreakBefore')
            pb.set(f'{W_NS}val', '1')

    def _set_alignment(self, xml_p, alignment: str):
        """Modifie l'alignement du paragraphe."""
        alignment_map = {
            'LEFT': 'left', 'CENTER': 'center',
            'RIGHT': 'right', 'BOTH': 'both', 'JUSTIFY': 'both',
        }
        val = alignment_map.get(alignment.upper(), 'left')

        pPr = xml_p.find(f'{W_NS}pPr')
        if pPr is None:
            pPr = etree.SubElement(xml_p, f'{W_NS}pPr')
            xml_p.insert(0, pPr)

        jc = pPr.find(f'{W_NS}jc')
        if jc is None:
            jc = etree.SubElement(pPr, f'{W_NS}jc')
        jc.set(f'{W_NS}val', val)

    def _verify_integrity(self, source_path: str, output_path: str, original_hash: str) -> dict:
        """
        BOUCLIER D'INTÉGRITÉ : compare le texte brut du source et de l'output.
        Si un seul caractère diffère → REJET.
        """
        source_text = self._extract_raw_text(source_path)
        output_text = self._extract_raw_text(output_path)

        source_hash = hashlib.sha256(source_text.encode('utf-8')).hexdigest()
        output_hash = hashlib.sha256(output_text.encode('utf-8')).hexdigest()

        match = (source_hash == output_hash)

        result = {
            'match': match,
            'source_hash': source_hash,
            'output_hash': output_hash,
            'original_hash': original_hash,
            'source_chars': len(source_text),
            'output_chars': len(output_text),
        }

        if not match:
            # Chercher la première différence
            for i, (a, b) in enumerate(zip(source_text, output_text)):
                if a != b:
                    result['first_diff_at'] = i
                    result['source_context'] = source_text[max(0,i-20):i+20]
                    result['output_context'] = output_text[max(0,i-20):i+20]
                    break

        return result

    def _extract_raw_text(self, docx_path: str) -> str:
        """Extrait le texte brut d'un .docx pour comparaison."""
        W_NS_PLAIN = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
        with zipfile.ZipFile(docx_path, 'r') as z:
            xml = z.read('word/document.xml')
        tree = etree.fromstring(xml)
        texts = []
        for t in tree.findall(f'.//{W_NS_PLAIN}t'):
            if t.text:
                texts.append(t.text)
        return ''.join(texts)
