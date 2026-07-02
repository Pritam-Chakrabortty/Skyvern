"""
/api/v1/uploads
Handles resume + supporting document uploads to Supabase Storage.
"""
import uuid
import os
from datetime import datetime, timezone
from fastapi import APIRouter, UploadFile, File, HTTPException, Form

from app.config import settings
from app.models.schemas import FileUploadResponse, DocumentType
from app.services.store import file_store
from app.services.skyvern_service import skyvern_service

router = APIRouter()

ALLOWED_MIME = {
    "application/pdf",
    "application/msword",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "text/plain",
}


async def _upload_to_supabase(
    content: bytes,
    filename: str,
    mime_type: str,
    folder: str
) -> str | None:
    """Upload to Supabase and return public URL. Returns None if Supabase not configured."""
    if not (settings.SUPABASE_URL and settings.SUPABASE_KEY):
        return None
    try:
        from app.services.supabase_service import supabase_service
        return supabase_service.upload_file(content, filename, mime_type, folder)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Supabase upload failed: {e}")


@router.post("/resume", response_model=FileUploadResponse, summary="Upload a resume (PDF or DOCX)")
async def upload_resume(
    file: UploadFile = File(..., description="Resume file — PDF or DOCX"),
    upload_to_skyvern: bool = Form(default=True),
):
    if file.content_type not in ALLOWED_MIME:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported file type '{file.content_type}'. Allowed: PDF, DOCX, DOC, TXT",
        )

    content = await file.read()
    max_bytes = settings.MAX_FILE_SIZE_MB * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(status_code=413, detail=f"File exceeds {settings.MAX_FILE_SIZE_MB} MB limit")

    # Generate unique filename
    file_id = str(uuid.uuid4())
    ext = os.path.splitext(file.filename or "resume")[1] or ".pdf"
    saved_name = f"{file_id}{ext}"

    # ✅ Save locally as backup
    dest = os.path.join(settings.UPLOAD_DIR_RESUMES, saved_name)
    os.makedirs(settings.UPLOAD_DIR_RESUMES, exist_ok=True)
    with open(dest, "wb") as f:
        f.write(content)

    # ✅ Upload to Supabase → get public URL
    public_url = await _upload_to_supabase(
        content, saved_name, file.content_type or "application/pdf", "resumes"
    )

    if public_url:
        file_path = public_url  # Use Supabase public URL
    else:
        file_path = dest  # Fallback to local path

    # Upload to Skyvern credentials (optional)
    skyvern_credential_id = None
    if upload_to_skyvern and settings.SKYVERN_API_KEY:
        skyvern_credential_id = await skyvern_service.upload_credential_file(
            content, file.filename or saved_name, file.content_type or "application/pdf"
        )

    meta = FileUploadResponse(
        file_id=file_id,
        filename=file.filename or saved_name,
        file_type=DocumentType.RESUME,
        file_path=file_path,  # ✅ This is now a public Supabase URL
        size_bytes=len(content),
        uploaded_at=datetime.now(timezone.utc),
        skyvern_credential_id=skyvern_credential_id,
    )
    file_store.save(meta)
    return meta


@router.post("/document", response_model=FileUploadResponse, summary="Upload a supporting document")
async def upload_document(
    file: UploadFile = File(...),
    doc_type: DocumentType = Form(default=DocumentType.OTHER),
    upload_to_skyvern: bool = Form(default=True),
):
    if file.content_type not in ALLOWED_MIME:
        raise HTTPException(status_code=415, detail="Unsupported file type")

    content = await file.read()
    max_bytes = settings.MAX_FILE_SIZE_MB * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(status_code=413, detail=f"File exceeds {settings.MAX_FILE_SIZE_MB} MB")

    file_id = str(uuid.uuid4())
    ext = os.path.splitext(file.filename or "doc")[1] or ".pdf"
    saved_name = f"{file_id}{ext}"

    # ✅ Save locally as backup
    dest = os.path.join(settings.UPLOAD_DIR_DOCUMENTS, saved_name)
    os.makedirs(settings.UPLOAD_DIR_DOCUMENTS, exist_ok=True)
    with open(dest, "wb") as f:
        f.write(content)

    # ✅ Upload to Supabase → get public URL
    public_url = await _upload_to_supabase(
        content, saved_name, file.content_type or "application/pdf", "documents"
    )

    if public_url:
        file_path = public_url
    else:
        file_path = dest

    skyvern_credential_id = None
    if upload_to_skyvern and settings.SKYVERN_API_KEY:
        skyvern_credential_id = await skyvern_service.upload_credential_file(
            content, file.filename or saved_name, file.content_type or "application/pdf"
        )

    meta = FileUploadResponse(
        file_id=file_id,
        filename=file.filename or saved_name,
        file_type=doc_type,
        file_path=file_path,
        size_bytes=len(content),
        uploaded_at=datetime.now(timezone.utc),
        skyvern_credential_id=skyvern_credential_id,
    )
    file_store.save(meta)
    return meta


@router.get("/{file_id}", response_model=FileUploadResponse, summary="Get file metadata")
async def get_file(file_id: str):
    meta = file_store.get(file_id)
    if not meta:
        raise HTTPException(status_code=404, detail="File not found")
    return meta


@router.get("/", response_model=list[FileUploadResponse], summary="List all uploaded files")
async def list_files():
    return file_store.list_all()