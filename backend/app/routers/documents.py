from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from fastapi.responses import FileResponse, Response
from sqlalchemy.orm import Session
from typing import List
import os
import uuid
import base64
import hashlib
import mimetypes
from urllib.parse import quote
from .. import schemas, models, deps

router = APIRouter(prefix="/api/documents", tags=["documents"])
MAX_FILE_SIZE = 5 * 1024 * 1024

UPLOAD_DIR = "uploads/documents"
os.makedirs(UPLOAD_DIR, exist_ok=True)

@router.get("/project/{project_id}", response_model=List[schemas.Document])
def get_documents(project_id: str, db: Session = Depends(deps.get_db), current_user: models.User = Depends(deps.get_current_user)):
    return db.query(models.Document).filter(
        models.Document.project_id == project_id, 
        models.Document.is_deleted == False
    ).order_by(models.Document.upload_date.desc()).all()

@router.post("/project/{project_id}")
async def upload_document(
    project_id: str, 
    name: str = Form(...), 
    type: str = Form(...), 
    file: UploadFile = File(...), 
    db: Session = Depends(deps.get_db), 
    current_user: models.User = Depends(deps.get_current_user)
):
    if not current_user.is_active or current_user.role not in ("Admin", "Manager"):
        raise HTTPException(403, "Only admins and managers can upload documents")
    if not db.query(models.Project).filter_by(id=project_id, is_deleted=False).first():
        raise HTTPException(404, "Project not found")
    content = await file.read(MAX_FILE_SIZE + 1)
    if not content or len(content) > MAX_FILE_SIZE:
        raise HTTPException(400, "Choose a non-empty file up to 5 MB")
    filename = os.path.basename((file.filename or "document").replace("\\", "/"))
    ext = filename.rsplit(".", 1)[-1].lower()
    allowed = {"pdf", "doc", "docx", "xls", "xlsx", "png", "jpg", "jpeg"}
    if ext not in allowed:
        raise HTTPException(400, "Supported files: PDF, Word, Excel, PNG and JPG")
        
    db_doc = models.Document(
        project_id=project_id,
        name=name,
        type=type,
        file_path=f"database/{uuid.uuid4()}.{ext}"
    )
    db.add(db_doc)
    db.flush()
    db.add(models.DocumentFile(
        document_id=db_doc.id, filename=filename,
        content_type=mimetypes.guess_type(filename)[0] or "application/octet-stream",
        content_base64=base64.b64encode(content).decode("ascii"),
        sha256=hashlib.sha256(content).hexdigest(),
    ))
    db.commit()
    db.refresh(db_doc)
    return db_doc

@router.get("/download/{doc_id}")
def download_document(doc_id: int, inline: bool = False, db: Session = Depends(deps.get_db), current_user=Depends(deps.get_current_user)):
    doc = db.query(models.Document).filter_by(id=doc_id, is_deleted=False).first()
    if not doc or not db.query(models.Project).filter_by(id=doc.project_id, is_deleted=False).first():
        raise HTTPException(status_code=404, detail="Document not found")
    stored = db.get(models.DocumentFile, doc_id)
    if stored:
        disposition = "inline" if inline and stored.content_type == "application/pdf" else "attachment"
        return Response(
            content=base64.b64decode(stored.content_base64), media_type=stored.content_type,
            headers={"Content-Disposition": f"{disposition}; filename*=UTF-8''{quote(stored.filename, safe='')}",
                     "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
        )
    if not os.path.exists(doc.file_path):
        raise HTTPException(404, "Original file is unavailable; please upload a replacement")
    return FileResponse(path=doc.file_path, filename=f"{doc.name}.{doc.file_path.split('.')[-1]}")
