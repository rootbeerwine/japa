from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import httpx
from authlib.integrations.starlette_client import OAuth
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.models import AccrualEntry, AccrualJob, Company
from app.queue import queue
from app.security import encrypt_value
from app.services.webhooks import verify_webhook_signature

app = FastAPI(title="QBO Accrual App")
templates = Jinja2Templates(directory="app/templates")

oauth = OAuth()
oauth.register(
    name="intuit",
    client_id=settings.intuit_client_id,
    client_secret=settings.intuit_client_secret,
    access_token_url="https://oauth.platform.intuit.com/oauth2/v1/tokens/bearer",
    authorize_url="https://appcenter.intuit.com/connect/oauth2",
    client_kwargs={"scope": settings.intuit_scope},
)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/auth/start")
async def auth_start(request: Request):
    return await oauth.intuit.authorize_redirect(request, settings.intuit_redirect_uri)


@app.get("/auth/callback")
async def auth_callback(request: Request, db: Session = Depends(get_db)):
    token = await oauth.intuit.authorize_access_token(request)
    realm_id = request.query_params.get("realmId")
    if not realm_id:
        raise HTTPException(status_code=400, detail="Missing realmId")
    company = db.execute(select(Company).where(Company.realm_id == realm_id)).scalar_one_or_none()
    if not company:
        company = Company(
            realm_id=realm_id,
            access_token_encrypted=encrypt_value(token["access_token"]),
            refresh_token_encrypted=encrypt_value(token["refresh_token"]),
            token_expires_at=datetime.now(timezone.utc) + timedelta(seconds=token.get("expires_in", 3600)),
            token_updated_at=datetime.utcnow(),
        )
    else:
        company.access_token_encrypted = encrypt_value(token["access_token"])
        company.refresh_token_encrypted = encrypt_value(token["refresh_token"])
        company.token_expires_at = datetime.now(timezone.utc) + timedelta(seconds=token.get("expires_in", 3600))
        company.token_updated_at = datetime.utcnow()
    db.add(company)
    db.commit()
    return RedirectResponse(url="/dashboard")


@app.post("/webhooks")
async def webhooks(request: Request, db: Session = Depends(get_db)):
    raw = await request.body()
    signature = request.headers.get("intuit-signature")
    if not verify_webhook_signature(raw, signature):
        raise HTTPException(status_code=401, detail="Invalid signature")
    body = json.loads(raw.decode())
    for event in body.get("eventNotifications", []):
        realm_id = event.get("realmId")
        company = db.execute(select(Company).where(Company.realm_id == realm_id)).scalar_one_or_none()
        if not company:
            continue
        for change in event.get("dataChangeEvent", {}).get("entities", []):
            name = change.get("name")
            if name not in {"Bill", "Purchase"}:
                continue
            queue.enqueue("app.tasks.process_webhook_entity", company.id, name, change.get("id"), retry=None)
    return JSONResponse({"ok": True})


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request, status: str | None = None, db: Session = Depends(get_db)):
    query = select(AccrualJob).order_by(desc(AccrualJob.id)).limit(100)
    if status:
        query = query.where(AccrualJob.status == status)
    jobs = db.execute(query).scalars().all()
    entries = db.execute(select(AccrualEntry).where(AccrualEntry.job_id.in_([j.id for j in jobs]))).scalars().all() if jobs else []
    by_job: dict[int, list[AccrualEntry]] = {}
    for e in entries:
        by_job.setdefault(e.job_id, []).append(e)
    return templates.TemplateResponse("dashboard.html", {"request": request, "jobs": jobs, "entries": by_job})


@app.get("/settings", response_class=HTMLResponse)
def settings_page(request: Request, db: Session = Depends(get_db)):
    company = db.execute(select(Company).order_by(desc(Company.id))).scalar_one_or_none()
    return templates.TemplateResponse("settings.html", {"request": request, "company": company})


@app.post("/settings")
async def update_settings(request: Request, db: Session = Depends(get_db)):
    form = await request.form()
    company = db.execute(select(Company).order_by(desc(Company.id))).scalar_one_or_none()
    if not company:
        raise HTTPException(status_code=404, detail="No connected company")
    company.prepaid_account_name = form.get("prepaid_account_name", "Prepaid Expenses")
    company.autocreate_prepaid_account = form.get("autocreate_prepaid_account") == "on"
    db.add(company)
    db.commit()
    return RedirectResponse(url="/settings", status_code=303)
