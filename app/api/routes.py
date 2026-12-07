"""HTTP endpoints. Handlers are thin: all logic lives in app.core."""
import logging

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile

from ..core.ingest import IngestError
from ..core.llm import PROVIDERS, LLMError, LLMNotConfigured, build_llm
from ..core.testlab import generate_questions
from ..schemas import AskRequest, AskResponse, DocumentInfo, GeneratedQuestion

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api")


def resolve_llm(request: Request):
    """Build the LLM for THIS request from X-LLM-* headers (sent by the browser from sessionStorage).
    Groq with no key falls back to the default key/model in the server .env."""
    s = request.app.state
    if s.llm_override is not None:            # tests inject a fake here
        return s.llm_override
    h = request.headers
    try:
        return build_llm(h.get("x-llm-provider", "groq"), h.get("x-llm-model", ""), h.get("x-llm-key", ""),
                         h.get("x-llm-base-url", ""), default_key=s.settings.groq_api_key,
                         default_model=s.settings.groq_model)
    except LLMNotConfigured as exc:
        raise HTTPException(503, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("/health")
def health(request: Request):
    s = request.app.state
    return {"status": "ok", "groq_configured": bool(s.settings.groq_api_key), "model": s.settings.groq_model,
            "documents": len(s.store.docs), "default_top_k": s.settings.top_k}


@router.get("/providers")
def providers(request: Request):
    s = request.app.state.settings
    return {"providers": [{"id": k, "label": v["label"], "models": v["models"]} for k, v in PROVIDERS.items()],
            "default": {"provider": "groq", "model": s.groq_model, "key_configured": bool(s.groq_api_key)}}


@router.post("/llm/test")
def llm_test(llm=Depends(resolve_llm)):
    try:
        return {"ok": True, "reply": llm.chat([{"role": "user", "content": "Reply with the single word OK."}], max_tokens=10)}
    except LLMError as exc:
        raise HTTPException(502, str(exc)) from exc


@router.get("/documents", response_model=list[DocumentInfo])
def list_documents(request: Request):
    return request.app.state.store.summary()


@router.post("/documents", response_model=list[DocumentInfo])
def upload_documents(request: Request, files: list[UploadFile] = File(...)):
    s = request.app.state
    limit = s.settings.max_upload_mb * 1024 * 1024
    for f in files:
        data = f.file.read(limit + 1)
        if len(data) > limit:
            raise HTTPException(413, f"{f.filename} exceeds {s.settings.max_upload_mb} MB")
        try:
            s.store.add_file(f.filename or "upload.txt", data)
        except IngestError as exc:
            raise HTTPException(422, f"{f.filename}: {exc}") from exc
        log.info("Indexed %s", f.filename)
    return s.store.summary()


@router.post("/documents/sample", response_model=list[DocumentInfo])
def reload_samples(request: Request):
    request.app.state.store.load_samples()
    return request.app.state.store.summary()


@router.delete("/documents/{doc_id}", response_model=list[DocumentInfo])
def delete_document(doc_id: str, request: Request):
    if not request.app.state.store.remove(doc_id):
        raise HTTPException(404, "Document not found")
    return request.app.state.store.summary()


@router.post("/ask", response_model=AskResponse)
def ask(body: AskRequest, request: Request, llm=Depends(resolve_llm)):
    try:
        return request.app.state.rag.answer(body.question, body.top_k, llm).to_dict()
    except LLMError as exc:
        log.error("LLM failure: %s", exc)
        raise HTTPException(502, str(exc)) from exc


@router.post("/tests/generate", response_model=list[GeneratedQuestion])
def tests_generate(request: Request, llm=Depends(resolve_llm)):
    s = request.app.state
    if not s.store.docs:
        raise HTTPException(400, "Load documents first.")
    try:
        return generate_questions(llm, s.store.docs)
    except (LLMError, ValueError, KeyError) as exc:
        raise HTTPException(502, f"Question generation failed: {exc}") from exc