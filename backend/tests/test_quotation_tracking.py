import asyncio
import base64
import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from fastapi import HTTPException, UploadFile
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import models
from app.database import Base
from app.routers import documents, work, progress
from app.schemas import ProjectProgressCreate
from scripts.import_quotation import import_plan


class QuotationTrackingTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine('sqlite:///:memory:')
        Base.metadata.create_all(self.engine)
        self.db = sessionmaker(bind=self.engine)()
        self.user = SimpleNamespace(username='manager', role='Manager', is_active=True)
        self.db.add(models.Project(id='TEST', name='Test', client_name='Client', value=400))
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def seed(self):
        self.db.add_all([models.WorkCategory(project_id='TEST', name='Small', quoted_amount=100),
                         models.WorkCategory(project_id='TEST', name='Large', quoted_amount=300)])
        self.db.commit()
        return self.db.query(models.WorkCategory).order_by(models.WorkCategory.id).all()

    def test_weighted_progress_is_absolute_and_audited(self):
        small, large = self.seed()
        result = work.update_work(small.id, work.WorkUpdate(completion=100, notes='Done'), self.db, self.user)
        self.assertEqual(result['progress_percentage'], 25)
        work.update_work(small.id, work.WorkUpdate(completion=100, notes='Done'), self.db, self.user)
        self.assertEqual(self.db.query(models.WorkCategoryUpdate).count(), 1)
        self.assertEqual(work.update_work(large.id, work.WorkUpdate(completion=100), self.db, self.user)['status'], 'Completed')
        result = work.update_work(small.id, work.WorkUpdate(completion=50, notes='Correction'), self.db, self.user)
        self.assertEqual(result, {'progress_percentage': 88, 'status': 'Ongoing'})
        self.assertEqual(self.db.query(models.WorkCategoryUpdate).count(), 3)

    def test_permissions_and_validation(self):
        category = self.seed()[0]
        viewer = SimpleNamespace(role='Viewer', is_active=True)
        with self.assertRaises(HTTPException) as error:
            work.update_work(category.id, work.WorkUpdate(completion=10), self.db, viewer)
        self.assertEqual(error.exception.status_code, 403)
        for invalid in (-1, 101, 1.5):
            with self.assertRaises(ValidationError):
                work.WorkUpdate(completion=invalid)
        with self.assertRaises(HTTPException) as error:
            progress.add_progress_stage(ProjectProgressCreate(project_id='TEST', stage_name='Legacy', percentage_update=5), self.db, self.user)
        self.assertEqual(error.exception.status_code, 409)

    def test_document_round_trip_and_size_limit(self):
        data = b'%PDF-1.4 test contents'
        uploaded = asyncio.run(documents.upload_document('TEST', 'Quote', 'Quotation', UploadFile(io.BytesIO(data), filename='quote.pdf'), self.db, self.user))
        stored = self.db.get(models.DocumentFile, uploaded.id)
        self.assertEqual(base64.b64decode(stored.content_base64), data)
        response = documents.download_document(uploaded.id, True, self.db, self.user)
        self.assertEqual(response.body, data)
        self.assertTrue(response.headers['content-disposition'].startswith('inline'))
        with self.assertRaises(HTTPException) as error:
            asyncio.run(documents.upload_document('TEST', 'Large', 'Other', UploadFile(io.BytesIO(b'x' * (documents.MAX_FILE_SIZE+1)), filename='big.pdf'), self.db, self.user))
        self.assertEqual(error.exception.status_code, 400)

    def test_import_is_idempotent_and_preserves_collections(self):
        with tempfile.TemporaryDirectory() as folder:
            pdf = Path(folder) / 'quote.pdf'
            pdf.write_bytes(b'%PDF-1.4 test')
            plan = {'categories': [{'name':'Small','quoted_amount':100,'payment_breakdown':{'Initial':100}},
                                   {'name':'Large','quoted_amount':300,'payment_breakdown':{'Final':300}}],
                    'payments':[{'stage_name':'Initial','expected_amount':100},{'stage_name':'Final','expected_amount':300}],
                    'documents':[{'path':str(pdf),'name':'Test quotation'}]}
            import_plan(self.db, 'TEST', plan)
            stage = self.db.query(models.PaymentSchedule).first()
            stage.amount_received, stage.status = 25, 'Partial'
            self.db.commit()
            import_plan(self.db, 'TEST', plan)
            self.assertEqual(self.db.query(models.PaymentSchedule).count(), 2)
            self.assertEqual(self.db.query(models.WorkCategory).count(), 2)
            self.assertEqual(self.db.query(models.DocumentFile).count(), 1)
            self.assertEqual(stage.amount_received, 25)


if __name__ == '__main__':
    unittest.main()
