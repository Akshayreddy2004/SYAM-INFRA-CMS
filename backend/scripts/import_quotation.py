"""Import an approved quotation plan without resetting existing work or payments.

Run from backend: python scripts/import_quotation.py --project PRJ-005 --plan /private/plan.json
Keep the plan and source documents outside version control.
"""
import argparse
import base64
import hashlib
import json
import mimetypes
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.database import SessionLocal, Base, local_engine
from app import models


def import_plan(db, project_id, plan):
    project = db.query(models.Project).filter_by(id=project_id, is_deleted=False).with_for_update().first()
    if not project:
        raise ValueError("Target project not found")
    categories, payments = plan['categories'], plan['payments']
    total = sum(c['quoted_amount'] for c in categories)
    if total != project.value or total != sum(p['expected_amount'] for p in payments):
        raise ValueError("Project, category and payment totals must match")
    for c in categories:
        if sum(c['payment_breakdown'].values()) != c['quoted_amount']:
            raise ValueError(f"Category payment breakdown does not match: {c['name']}")
    for p in payments:
        if sum(c['payment_breakdown'].get(p['stage_name'], 0) for c in categories) != p['expected_amount']:
            raise ValueError("Payment column does not match category breakdowns")
    existing = db.query(models.PaymentSchedule).filter_by(project_id=project_id, is_deleted=False).all()
    approved = {p['stage_name']: p['expected_amount'] for p in payments}
    if existing and (len(existing) != len(payments) or {p.stage_name: p.expected_amount for p in existing} != approved):
        raise ValueError("Existing payment stages differ; reconcile them before importing")
    if not existing:
        for payment in payments:
            db.add(models.PaymentSchedule(project_id=project_id, **payment))
    existing_categories = db.query(models.WorkCategory).filter_by(project_id=project_id).all()
    if existing_categories and {c.name: c.quoted_amount for c in existing_categories} != {c['name']: c['quoted_amount'] for c in categories}:
        raise ValueError("Existing work categories differ; reconcile them before importing")
    if not existing_categories:
        if project.progress_percentage:
            raise ValueError("Existing overall progress must be reconciled before enabling category tracking")
        for c in categories:
            db.add(models.WorkCategory(project_id=project_id, **{**c, 'payment_breakdown': json.dumps(c['payment_breakdown'])}))
    for source in plan['documents']:
        path = Path(source['path'])
        content = path.read_bytes()
        if not content or len(content) > 5 * 1024 * 1024:
            raise ValueError("Document must be non-empty and at most 5 MB")
        digest = hashlib.sha256(content).hexdigest()
        duplicate = db.query(models.DocumentFile).join(models.Document, models.Document.id == models.DocumentFile.document_id).filter(
            models.Document.project_id == project_id, models.Document.is_deleted == False,
            models.DocumentFile.sha256 == digest,
        ).first()
        if duplicate:
            continue
        doc = models.Document(project_id=project_id, name=source['name'], type='Quotation', file_path=f'database/{digest}{path.suffix.lower()}')
        db.add(doc)
        db.flush()
        db.add(models.DocumentFile(document_id=doc.id, filename=path.name,
            content_type=mimetypes.guess_type(path.name)[0] or 'application/octet-stream',
            content_base64=base64.b64encode(content).decode('ascii'), sha256=digest))
    db.commit()
    return {'categories': len(categories), 'payment_stages': len(payments), 'quoted_total': total}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--project', required=True)
    parser.add_argument('--plan', required=True)
    args = parser.parse_args()
    Base.metadata.create_all(bind=local_engine)
    with SessionLocal() as db:
        print(json.dumps(import_plan(db, args.project, json.loads(Path(args.plan).read_text(encoding='utf-8')))))
