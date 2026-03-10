"""
Wdoc.ai - API Backend (FastAPI)
Endpoints pour le Studio Wdoc.
"""

import os
import uuid
import asyncio
from pathlib import Path
from typing import Optional, List
from contextlib import asynccontextmanager

from fastapi import FastAPI, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
import aiofiles

# Import du core
import sys
sys.path.insert(0, str(Path(__file__).parent.parent / 'core'))
from pipeline import WdocPipeline
from parser import DocxParser, ParagraphNode, TableNode
from style_engine import StyleInstruction


# ─── Configuration ───────────────────────────────────────────────────────────
UPLOAD_DIR = Path("/tmp/wdoc_uploads")
OUTPUT_DIR = Path("/tmp/wdoc_outputs")
UPLOAD_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

API_KEY = os.environ.get("ANTHROPIC_API_KEY")
MOCK_MODE = not bool(API_KEY)

# Sessions en mémoire (en prod → Redis)
sessions: dict = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    print(f"🚀 Wdoc.ai API démarrée — mode {'MOCK' if MOCK_MODE else 'PRODUCTION'}")
    yield
    print("Shutdown — nettoyage des fichiers temporaires")


app = FastAPI(
    title="Wdoc.ai API",
    description="SaaS de mise en page intelligente de documents Word",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # En prod : restreindre au domaine du frontend
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─── Modèles Pydantic ────────────────────────────────────────────────────────

class UploadResponse(BaseModel):
    session_id: str
    filename: str
    total_paragraphs: int
    total_tables: int
    total_chars: int
    integrity_hash: str
    preview_elements: list  # premiers éléments pour la preview UI


class FormatRequest(BaseModel):
    session_id: str
    prompt: str = "Formate ce document de manière professionnelle"
    context: str = "document professionnel"
    confidence_threshold: float = 0.7


class FormatResponse(BaseModel):
    session_id: str
    output_id: str
    success: bool
    integrity_verified: bool
    instructions_applied: int
    tokens_used: int
    download_url: str


class SelectionFormatRequest(BaseModel):
    session_id: str
    para_ids: List[str]
    instruction: str
    is_content_edit: bool = False  # opt-in explicite pour la modification de fond


class SelectionFormatResponse(BaseModel):
    session_id: str
    output_id: str
    success: bool
    changes: list


class DocumentElement(BaseModel):
    id: str
    type: str  # "paragraph" ou "table"
    style: Optional[str]
    text_preview: str  # 50 premiers caractères
    is_frozen: bool
    is_list: bool = False


# ─── Endpoints ───────────────────────────────────────────────────────────────

@app.get("/")
async def root():
    return {"service": "Wdoc.ai API", "version": "0.1.0", "mode": "mock" if MOCK_MODE else "production"}


@app.post("/upload", response_model=UploadResponse)
async def upload_document(file: UploadFile = File(...)):
    """
    Upload d'un document .docx.
    Crée une session avec l'AST du document.
    """
    if not file.filename.endswith('.docx'):
        raise HTTPException(400, "Seuls les fichiers .docx sont acceptés")

    session_id = uuid.uuid4().hex
    upload_path = UPLOAD_DIR / f"{session_id}_{file.filename}"

    # Sauvegarder le fichier
    async with aiofiles.open(upload_path, 'wb') as f:
        content = await file.read()
        await f.write(content)

    # Parser le document
    try:
        parser = DocxParser(str(upload_path))
        ast = parser.parse()
    except Exception as e:
        upload_path.unlink(missing_ok=True)
        raise HTTPException(422, f"Impossible de parser le document: {str(e)}")

    # Stocker la session
    sessions[session_id] = {
        'ast': ast,
        'upload_path': str(upload_path),
        'filename': file.filename,
    }

    # Préparer la preview (50 premiers éléments)
    preview = []
    for elem in ast.elements[:50]:
        if isinstance(elem, ParagraphNode):
            preview.append({
                'id': elem.para_id,
                'type': 'paragraph',
                'style': elem.style_id,
                'text_preview': elem.raw_text[:100],
                'is_frozen': elem.is_frozen,
                'is_list': elem.is_list,
            })
        elif isinstance(elem, TableNode):
            preview.append({
                'id': elem.table_id,
                'type': 'table',
                'style': None,
                'text_preview': f'Tableau ({len(elem.rows)} lignes)',
                'is_frozen': True,
                'is_list': False,
            })

    return UploadResponse(
        session_id=session_id,
        filename=file.filename,
        total_paragraphs=ast.metadata['total_paragraphs'],
        total_tables=ast.metadata['total_tables'],
        total_chars=ast.metadata['total_chars'],
        integrity_hash=ast.integrity_hash,
        preview_elements=preview,
    )


@app.post("/format", response_model=FormatResponse)
async def format_document(req: FormatRequest, background_tasks: BackgroundTasks):
    """
    Formate le document entier via l'agent Claude.
    Applique le mapping de styles et vérifie l'intégrité.
    """
    session = sessions.get(req.session_id)
    if not session:
        raise HTTPException(404, "Session introuvable")

    output_id = uuid.uuid4().hex
    output_path = OUTPUT_DIR / f"{output_id}_formatted.docx"

    pipeline = WdocPipeline(api_key=API_KEY, mock=MOCK_MODE)

    try:
        result = pipeline.run(
            source=session['upload_path'],
            output=str(output_path),
            prompt=req.prompt,
            context=req.context,
            confidence_threshold=req.confidence_threshold,
        )
    except Exception as e:
        raise HTTPException(500, f"Erreur pipeline: {str(e)}")

    if not result['success']:
        raise HTTPException(500, "Violation d'intégrité détectée — opération annulée")

    # Planifier la suppression après 1h (RGPD)
    background_tasks.add_task(_schedule_deletion, str(output_path), delay=3600)

    return FormatResponse(
        session_id=req.session_id,
        output_id=output_id,
        success=result['success'],
        integrity_verified=result['integrity']['match'],
        instructions_applied=result['stats']['instructions_applied'],
        tokens_used=result['stats']['tokens_used'],
        download_url=f"/download/{output_id}",
    )


@app.post("/format/selection", response_model=SelectionFormatResponse)
async def format_selection(req: SelectionFormatRequest):
    """
    Formate une sélection de paragraphes.
    Mode forme : aucune génération de texte.
    Mode fond (opt-in) : Claude peut réécrire le texte sélectionné.
    """
    session = sessions.get(req.session_id)
    if not session:
        raise HTTPException(404, "Session introuvable")

    ast = session['ast']
    pipeline = WdocPipeline(api_key=API_KEY, mock=MOCK_MODE)

    # Récupérer les textes des paragraphes sélectionnés
    para_map = {
        e.para_id: e for e in ast.elements if isinstance(e, ParagraphNode)
    }

    selected_nodes = []
    for pid in req.para_ids:
        node = para_map.get(pid)
        if not node:
            raise HTTPException(404, f"Paragraphe {pid} introuvable")
        if node.is_frozen and not req.is_content_edit:
            raise HTTPException(422, f"Paragraphe {pid} est gelé")
        selected_nodes.append(node)

    para_texts = [n.raw_text for n in selected_nodes]

    response = pipeline.agent.analyze_selection(
        para_ids=req.para_ids,
        para_texts=para_texts,
        instruction=req.instruction,
        is_content_edit=req.is_content_edit,
    )

    output_id = uuid.uuid4().hex
    output_path = OUTPUT_DIR / f"{output_id}_selection.docx"

    changes = []
    if 'mappings' in response:
        instructions = [
            StyleInstruction(target_id=m['id'], action='apply_style', style=m['detected_style'])
            for m in response['mappings']
        ]
        result = pipeline.engine.apply(
            session['upload_path'], str(output_path), ast, instructions
        )
        changes = result.get('instructions_applied', [])
    else:
        changes = response.get('edits', [])
        # En mode fond, traitement différent (non implémenté dans ce POC)

    return SelectionFormatResponse(
        session_id=req.session_id,
        output_id=output_id,
        success=True,
        changes=changes,
    )


@app.get("/document/{session_id}/elements")
async def get_document_elements(session_id: str, limit: int = 100, offset: int = 0):
    """Retourne les éléments du document pour affichage dans l'UI."""
    session = sessions.get(session_id)
    if not session:
        raise HTTPException(404, "Session introuvable")

    ast = session['ast']
    elements = ast.elements[offset:offset+limit]

    result = []
    for elem in elements:
        if isinstance(elem, ParagraphNode):
            result.append(DocumentElement(
                id=elem.para_id,
                type='paragraph',
                style=elem.style_id,
                text_preview=elem.raw_text[:200],
                is_frozen=elem.is_frozen,
                is_list=elem.is_list,
            ))
        elif isinstance(elem, TableNode):
            result.append(DocumentElement(
                id=elem.table_id,
                type='table',
                style=None,
                text_preview=f'Tableau ({len(elem.rows)} lignes × {len(elem.rows[0].cells) if elem.rows else 0} colonnes)',
                is_frozen=True,
            ))

    return {
        'elements': [e.model_dump() for e in result],
        'total': len(ast.elements),
        'offset': offset,
        'limit': limit,
    }


@app.get("/document/{session_id}/llm-preview")
async def get_llm_preview(session_id: str):
    """Debug : retourne la représentation LLM-Friendly envoyée à Claude."""
    session = sessions.get(session_id)
    if not session:
        raise HTTPException(404, "Session introuvable")

    parser = DocxParser(session['upload_path'])
    return {"representation": parser.to_llm_representation(session['ast'])}


@app.get("/download/{output_id}")
async def download_document(output_id: str):
    """Téléchargement du document formaté."""
    output_path = OUTPUT_DIR / f"{output_id}_formatted.docx"
    if not output_path.exists():
        # Essayer selection
        output_path = OUTPUT_DIR / f"{output_id}_selection.docx"
    if not output_path.exists():
        raise HTTPException(404, "Document non trouvé ou expiré")

    return FileResponse(
        path=str(output_path),
        filename="document_formatted.docx",
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )


@app.delete("/session/{session_id}")
async def delete_session(session_id: str):
    """Suppression manuelle d'une session (RGPD)."""
    session = sessions.pop(session_id, None)
    if session:
        Path(session['upload_path']).unlink(missing_ok=True)
    return {"deleted": bool(session)}


async def _schedule_deletion(path: str, delay: int = 3600):
    """Suppression automatique des fichiers après délai (RGPD)."""
    await asyncio.sleep(delay)
    Path(path).unlink(missing_ok=True)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
