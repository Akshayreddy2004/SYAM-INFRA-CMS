import json
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from .. import deps, models

router = APIRouter(prefix="/api/work", tags=["work categories"])


class WorkUpdate(BaseModel):
    completion: int = Field(ge=0, le=100, strict=True)
    notes: str = Field(default="", max_length=5000)


def project_or_404(db, project_id):
    project = db.query(models.Project).filter_by(id=project_id, is_deleted=False).first()
    if not project:
        raise HTTPException(404, "Project not found")
    return project


@router.get("/project/{project_id}")
def get_work(project_id: str, db: Session = Depends(deps.get_db), user=Depends(deps.get_current_user)):
    project_or_404(db, project_id)
    categories = db.query(models.WorkCategory).filter_by(project_id=project_id).order_by(models.WorkCategory.id).all()
    result = []
    for category in categories:
        history = db.query(models.WorkCategoryUpdate).filter_by(category_id=category.id).order_by(models.WorkCategoryUpdate.id.desc()).all()
        result.append({
            "id": category.id, "name": category.name, "quoted_amount": category.quoted_amount,
            "specifications": category.specifications, "payment_breakdown": json.loads(category.payment_breakdown),
            "completion": category.completion, "notes": category.notes, "updated_at": category.updated_at,
            "history": [{"id": h.id, "previous_completion": h.previous_completion, "completion": h.completion,
                         "notes": h.notes, "updated_by": h.updated_by, "update_date": h.update_date} for h in history],
        })
    return result


@router.put("/{category_id}")
def update_work(category_id: int, update: WorkUpdate, db: Session = Depends(deps.get_db), user=Depends(deps.get_current_user)):
    if not user.is_active or user.role not in ("Admin", "Manager"):
        raise HTTPException(403, "Only admins and managers can update work progress")
    # Serialize updates within a project so simultaneous category updates cannot
    # overwrite the overall percentage using a stale view of another category.
    category = db.query(models.WorkCategory).filter_by(id=category_id).first()
    if not category:
        raise HTTPException(404, "Work category not found")
    project = db.query(models.Project).filter_by(id=category.project_id, is_deleted=False).with_for_update().first()
    if not project:
        raise HTTPException(404, "Project not found")
    db.refresh(category)
    if category.completion == update.completion and category.notes == update.notes:
        return {"progress_percentage": project.progress_percentage, "status": project.status}
    db.add(models.WorkCategoryUpdate(
        category_id=category.id, previous_completion=category.completion, completion=update.completion,
        notes=update.notes, updated_by=user.username,
    ))
    category.completion, category.notes = update.completion, update.notes
    category.updated_at = datetime.utcnow()
    db.flush()
    categories = db.query(models.WorkCategory).filter_by(project_id=project.id).all()
    all_complete = all(c.completion == 100 for c in categories)
    weighted = sum(c.quoted_amount * c.completion for c in categories) / sum(c.quoted_amount for c in categories)
    project.progress_percentage = 100 if all_complete else min(99, round(weighted))
    if all_complete:
        project.status = "Completed"
    elif project.status == "Completed":
        project.status = "Ongoing"
    db.commit()
    return {"progress_percentage": project.progress_percentage, "status": project.status}
