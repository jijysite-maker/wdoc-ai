"""
Wdoc.ai - Core Document Parser
Extrait l'AST d'un .docx : chaque paragraphe/run obtient un ID unique.
Le texte brut est verrouillé. Seuls les styles sont modifiables.
"""

import hashlib
import json
import uuid
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Optional
from lxml import etree
import zipfile
import shutil
import copy


# Namespaces Word Open XML
NS = {
    'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main',
    'r': 'http://schemas.openxmlformats.org/officeDocument/2006/relationships',
    'mc': 'http://schemas.openxmlformats.org/markup-compatibility/2006',
}

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'


@dataclass
class RunNode:
    """Unité atomique de texte avec son formatage inline."""
    run_id: str
    para_id: str
    text: str
    bold: bool = False
    italic: bool = False
    underline: bool = False
    font_size: Optional[int] = None  # en demi-points (24 = 12pt)
    font_name: Optional[str] = None
    color: Optional[str] = None
    is_field: bool = False      # champ Word (PAGE, TOC, etc.) - GELÉ
    is_hyperlink: bool = False  # lien hypertexte


@dataclass
class ParagraphNode:
    """Paragraphe avec son style et ses runs."""
    para_id: str
    style_id: Optional[str]          # style Word actuel (ex: "Heading1", "Normal")
    style_label: Optional[str]       # label human-readable
    alignment: Optional[str]         # LEFT, CENTER, RIGHT, BOTH
    spacing_before: Optional[int]    # en twips
    spacing_after: Optional[int]
    indent_left: Optional[int]
    is_list: bool = False
    list_level: Optional[int] = None
    list_format: Optional[str] = None   # BULLET ou DECIMAL
    runs: list = field(default_factory=list)
    raw_text: str = ""               # concaténation de tous les runs (pour le diff)
    is_frozen: bool = False          # True si contient des fields/bookmarks complexes


@dataclass  
class TableCellNode:
    para_ids: list = field(default_factory=list)

@dataclass
class TableRowNode:
    cells: list = field(default_factory=list)

@dataclass
class TableNode:
    table_id: str
    rows: list = field(default_factory=list)
    is_frozen: bool = True  # les tableaux sont gelés par défaut


@dataclass
class DocumentAST:
    """Représentation complète du document."""
    source_path: str
    integrity_hash: str      # SHA-256 du texte brut complet
    elements: list = field(default_factory=list)   # mix de ParagraphNode et TableNode
    metadata: dict = field(default_factory=dict)


class DocxParser:
    """Parse un .docx en DocumentAST sans modifier le fichier original."""

    STYLE_MAP = {
        'Heading1': 'Titre 1', 'Heading2': 'Titre 2', 'Heading3': 'Titre 3',
        'Heading4': 'Titre 4', 'Heading5': 'Titre 5', 'Heading6': 'Titre 6',
        'Title': 'Titre du document', 'Subtitle': 'Sous-titre',
        'Normal': 'Normal', 'BodyText': 'Corps de texte',
        'Quote': 'Citation', 'IntenseQuote': 'Citation forte',
        'ListParagraph': 'Élément de liste',
        'Caption': 'Légende', 'FootnoteText': 'Note de bas de page',
    }

    def __init__(self, docx_path: str):
        self.docx_path = Path(docx_path)
        self._tree = None
        self._body = None

    def parse(self) -> DocumentAST:
        """Point d'entrée principal. Retourne le DocumentAST."""
        # Charger le XML directement
        with zipfile.ZipFile(self.docx_path, 'r') as z:
            with z.open('word/document.xml') as f:
                xml_content = f.read()

        self._tree = etree.fromstring(xml_content)
        self._body = self._tree.find(f'.//{{{W}}}body')

        if self._body is None:
            raise ValueError("Document XML invalide : pas de <w:body>")

        elements = []
        for child in self._body:
            tag = etree.QName(child.tag).localname
            if tag == 'p':
                para = self._parse_paragraph(child)
                elements.append(para)
            elif tag == 'tbl':
                table = self._parse_table(child)
                elements.append(table)
            # sdt (content controls), sectPr etc. sont ignorés silencieusement

        # Calcul du hash d'intégrité sur le texte brut concaténé
        all_text = self._extract_all_text(elements)
        integrity_hash = hashlib.sha256(all_text.encode('utf-8')).hexdigest()

        return DocumentAST(
            source_path=str(self.docx_path),
            integrity_hash=integrity_hash,
            elements=elements,
            metadata={
                'total_paragraphs': sum(1 for e in elements if isinstance(e, ParagraphNode)),
                'total_tables': sum(1 for e in elements if isinstance(e, TableNode)),
                'total_chars': len(all_text),
            }
        )

    def _parse_paragraph(self, p_elem) -> ParagraphNode:
        para_id = f"para_{uuid.uuid4().hex[:8]}"
        pPr = p_elem.find(f'{{{W}}}pPr')

        # Style
        style_id = None
        style_label = None
        if pPr is not None:
            pStyle = pPr.find(f'{{{W}}}pStyle')
            if pStyle is not None:
                style_id = pStyle.get(f'{{{W}}}val')
                style_label = self.STYLE_MAP.get(style_id, style_id)

        # Alignement
        alignment = None
        if pPr is not None:
            jc = pPr.find(f'{{{W}}}jc')
            if jc is not None:
                alignment = jc.get(f'{{{W}}}val', '').upper()

        # Espacement
        spacing_before = spacing_after = None
        if pPr is not None:
            spacing = pPr.find(f'{{{W}}}spacing')
            if spacing is not None:
                sb = spacing.get(f'{{{W}}}before')
                sa = spacing.get(f'{{{W}}}after')
                spacing_before = int(sb) if sb else None
                spacing_after = int(sa) if sa else None

        # Indentation
        indent_left = None
        if pPr is not None:
            ind = pPr.find(f'{{{W}}}ind')
            if ind is not None:
                il = ind.get(f'{{{W}}}left')
                indent_left = int(il) if il else None

        # Liste
        is_list = False
        list_level = None
        list_format = None
        if pPr is not None:
            numPr = pPr.find(f'{{{W}}}numPr')
            if numPr is not None:
                is_list = True
                ilvl = numPr.find(f'{{{W}}}ilvl')
                if ilvl is not None:
                    list_level = int(ilvl.get(f'{{{W}}}val', 0))

        # Runs
        runs = []
        is_frozen = False
        for child in p_elem:
            tag = etree.QName(child.tag).localname
            if tag == 'r':
                run = self._parse_run(child, para_id)
                if run.is_field:
                    is_frozen = True
                runs.append(run)
            elif tag == 'hyperlink':
                # Traiter les runs dans le lien
                for r in child.findall(f'{{{W}}}r'):
                    run = self._parse_run(r, para_id)
                    run.is_hyperlink = True
                    runs.append(run)
            elif tag in ('bookmarkStart', 'bookmarkEnd', 'proofErr', 'ins', 'del'):
                # Éléments complexes → paragraphe gelé
                # On extrait quand même le texte des insertions
                for r in child.findall(f'.//{{{W}}}r'):
                    run = self._parse_run(r, para_id)
                    runs.append(run)

        raw_text = ''.join(r.text for r in runs)

        return ParagraphNode(
            para_id=para_id,
            style_id=style_id,
            style_label=style_label,
            alignment=alignment,
            spacing_before=spacing_before,
            spacing_after=spacing_after,
            indent_left=indent_left,
            is_list=is_list,
            list_level=list_level,
            list_format=list_format,
            runs=runs,
            raw_text=raw_text,
            is_frozen=is_frozen,
        )

    def _parse_run(self, r_elem, para_id: str) -> RunNode:
        run_id = f"run_{uuid.uuid4().hex[:8]}"
        rPr = r_elem.find(f'{{{W}}}rPr')

        # Texte
        t_elem = r_elem.find(f'{{{W}}}t')
        text = t_elem.text if t_elem is not None else ''
        if text is None:
            text = ''

        # Field (fldChar ou instrText) → gelé
        is_field = (
            r_elem.find(f'{{{W}}}fldChar') is not None or
            r_elem.find(f'{{{W}}}instrText') is not None
        )

        # Formatage
        bold = italic = underline = False
        font_size = font_name = color = None

        if rPr is not None:
            bold = rPr.find(f'{{{W}}}b') is not None
            italic = rPr.find(f'{{{W}}}i') is not None
            underline = rPr.find(f'{{{W}}}u') is not None

            sz = rPr.find(f'{{{W}}}sz')
            if sz is not None:
                font_size = int(sz.get(f'{{{W}}}val', 0))

            rFonts = rPr.find(f'{{{W}}}rFonts')
            if rFonts is not None:
                font_name = rFonts.get(f'{{{W}}}ascii') or rFonts.get(f'{{{W}}}hAnsi')

            clr = rPr.find(f'{{{W}}}color')
            if clr is not None:
                color = clr.get(f'{{{W}}}val')

        return RunNode(
            run_id=run_id,
            para_id=para_id,
            text=text,
            bold=bold,
            italic=italic,
            underline=underline,
            font_size=font_size,
            font_name=font_name,
            color=color,
            is_field=is_field,
        )

    def _parse_table(self, tbl_elem) -> TableNode:
        table_id = f"table_{uuid.uuid4().hex[:8]}"
        rows = []
        for tr in tbl_elem.findall(f'{{{W}}}tr'):
            cells = []
            for tc in tr.findall(f'{{{W}}}tc'):
                para_ids = []
                for p in tc.findall(f'{{{W}}}p'):
                    # On parse chaque paragraphe dans la cellule normalement
                    # mais on retourne juste l'ID (le paragraphe sera aussi dans elements)
                    # Note: dans cette version simplifiée, les paras de tableaux sont gelés
                    para_ids.append(f"table_para_{uuid.uuid4().hex[:6]}")
                cells.append(TableCellNode(para_ids=para_ids))
            rows.append(TableRowNode(cells=cells))
        return TableNode(table_id=table_id, rows=rows, is_frozen=True)

    def _extract_all_text(self, elements: list) -> str:
        """Extrait tout le texte brut pour le hash d'intégrité."""
        parts = []
        for elem in elements:
            if isinstance(elem, ParagraphNode):
                parts.append(elem.raw_text)
            elif isinstance(elem, TableNode):
                parts.append(f"[TABLE:{elem.table_id}]")
        return '\n'.join(parts)

    def to_llm_representation(self, ast: DocumentAST) -> str:
        """
        Génère une représentation compacte et LLM-Friendly du document.
        N'inclut QUE les 8 premiers mots de chaque paragraphe + son style actuel.
        Claude ne voit jamais le texte complet → zéro risque de réécriture.
        """
        lines = [
            "# ANALYSE SÉMANTIQUE WDOC",
            f"Document: {Path(ast.source_path).name}",
            f"Paragraphes: {ast.metadata['total_paragraphs']}",
            f"Tables: {ast.metadata['total_tables']}",
            "",
            "## ÉLÉMENTS DU DOCUMENT",
            "Format: [ID] | Style_actuel | Début_du_texte (8 mots max)",
            "",
        ]
        for elem in ast.elements:
            if isinstance(elem, ParagraphNode):
                preview = ' '.join(elem.raw_text.split()[:8])
                if len(elem.raw_text.split()) > 8:
                    preview += '...'
                style = elem.style_id or 'Normal'
                frozen_tag = ' [GELÉ]' if elem.is_frozen else ''
                list_tag = f' [LISTE niv.{elem.list_level}]' if elem.is_list else ''
                lines.append(f"[{elem.para_id}] | {style}{frozen_tag}{list_tag} | \"{preview}\"")
            elif isinstance(elem, TableNode):
                lines.append(f"[{elem.table_id}] | TABLE [{len(elem.rows)} lignes] [GELÉ]")

        lines += [
            "",
            "## INSTRUCTIONS POUR TON ANALYSE",
            "Tu dois retourner UNIQUEMENT un JSON valide.",
            "Pour chaque élément non-gelé, indique le style sémantique détecté.",
            "Styles disponibles: Heading1, Heading2, Heading3, Normal, Quote,",
            "IntenseQuote, Caption, ListParagraph, Title, Subtitle",
            "Ne génère AUCUN texte. Ne modifie AUCUN contenu.",
            "Format de retour attendu:",
            '{"mappings": [{"id": "para_XXXX", "detected_style": "Heading1", "confidence": 0.95, "reason": "court"}]}',
        ]
        return '\n'.join(lines)


def parse_docx(path: str) -> DocumentAST:
    """Fonction utilitaire principale."""
    parser = DocxParser(path)
    return parser.parse()
