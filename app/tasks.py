from app.db import SessionLocal
from app.services.processor import process_source


def process_webhook_entity(company_id: int, entity_name: str, txn_id: str):
    db = SessionLocal()
    try:
        process_source(company_id, entity_name, txn_id, db)
    finally:
        db.close()
