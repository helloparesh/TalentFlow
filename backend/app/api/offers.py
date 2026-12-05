"""Digital offer letter authoring, PDF export, and candidate e-signature portal."""

from __future__ import annotations

import hashlib
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.security import generate_portal_token
from app.models.entities import Application, ApplicationEvent, Offer, User
from app.schemas.dto import OfferCreate, OfferOut, OfferRespondRequest
from app.services.notifications import dispatch_notification
from app.services.offer_pdf import generate_offer_pdf
from app.services.onboarding_service import provision_onboarding_plan
from app.services.serializers import serialize_offer

router = APIRouter(tags=["Digital Offer Letters"])

DEFAULT_TERMS = """1. Employment is subject to completion of background verification and paperless KYC.
2. Compensation is payable monthly/annually per company payroll cycle.
3. Mutual Non-Disclosure and Intellectual Property Assignment apply from Day 1.
4. Electronically signing this offer triggers automated Paperless Onboarding provisioning."""


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _offer_query():
    return select(Offer).options(
        selectinload(Offer.application).selectinload(Application.candidate),
        selectinload(Offer.application).selectinload(Application.job),
        selectinload(Offer.application).selectinload(Application.onboarding_plan),
    )


@router.get("/offers", response_model=list[OfferOut])
def list_offers(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[OfferOut]:
    offers = db.scalars(_offer_query().order_by(Offer.created_at.desc())).all()
    return [serialize_offer(o) for o in offers]


@router.post("/offers", response_model=OfferOut, status_code=status.HTTP_201_CREATED)
def create_and_send_offer(
    payload: OfferCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> OfferOut:
    app = db.scalar(
        select(Application)
        .options(
            selectinload(Application.candidate),
            selectinload(Application.job),
            selectinload(Application.offer),
        )
        .where(Application.id == payload.application_id)
    )
    if app is None:
        raise HTTPException(status_code=404, detail="Application not found")

    if app.offer is not None and app.offer.status == "ACCEPTED":
        raise HTTPException(status_code=409, detail="Candidate has already accepted an offer for this application")

    terms = (payload.terms_markdown or DEFAULT_TERMS).strip()
    digest_source = (
        f"{app.id}|{payload.role_title}|{payload.department}|{payload.base_salary:.2f}|"
        f"{payload.bonus:.2f}|{payload.start_date.isoformat()}|{terms}"
    )
    doc_hash = hashlib.sha256(digest_source.encode("utf-8")).hexdigest()
    expires_at = _utcnow() + timedelta(days=payload.expires_in_days)

    if app.offer is not None:
        offer = app.offer
        offer.role_title = payload.role_title
        offer.department = payload.department
        offer.base_salary = Decimal(str(payload.base_salary))
        offer.bonus = Decimal(str(payload.bonus))
        offer.equity_or_stipend = payload.equity_or_stipend
        offer.currency = payload.currency.upper()
        offer.start_date = payload.start_date
        offer.expires_at = expires_at
        offer.terms_markdown = terms
        offer.status = "SENT"
        offer.document_hash = doc_hash
        offer.decline_reason = None
    else:
        offer = Offer(
            application_id=app.id,
            token=generate_portal_token("offer_"),
            role_title=payload.role_title,
            department=payload.department,
            base_salary=Decimal(str(payload.base_salary)),
            bonus=Decimal(str(payload.bonus)),
            equity_or_stipend=payload.equity_or_stipend,
            currency=payload.currency.upper(),
            start_date=payload.start_date,
            expires_at=expires_at,
            terms_markdown=terms,
            status="SENT",
            document_hash=doc_hash,
        )
        db.add(offer)

    app.stage = "OFFER"
    db.add(
        ApplicationEvent(
            application_id=app.id,
            event_type="OFFER_SENT",
            actor=current_user.full_name,
            details=f"Digital offer sent for {payload.role_title} ({payload.currency} {payload.base_salary:,.2f})",
        )
    )
    dispatch_notification(
        db=db,
        recipient_email=app.candidate.email,
        subject=f"Digital Offer Letter: {payload.role_title}",
        body=(
            f"Hi {app.candidate.full_name},\n\n"
            f"Congratulations! Review and digitally sign your offer letter using token {offer.token}."
        ),
        channel="EMAIL",
    )
    db.commit()
    db.expire_all()

    loaded = db.scalar(_offer_query().where(Offer.id == offer.id))
    return serialize_offer(loaded)


@router.get("/public/offers/{token}", response_model=OfferOut)
def get_public_offer(token: str, db: Session = Depends(get_db)) -> OfferOut:
    offer = db.scalar(_offer_query().where(Offer.token == token))
    if offer is None:
        raise HTTPException(status_code=404, detail="Offer token not found")
    return serialize_offer(offer)


@router.get("/public/offers/{token}/pdf")
def download_offer_pdf(token: str, db: Session = Depends(get_db)) -> Response:
    offer = db.scalar(_offer_query().where(Offer.token == token))
    if offer is None:
        raise HTTPException(status_code=404, detail="Offer token not found")

    pdf_bytes = generate_offer_pdf(offer, offer.application)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="Offer-{offer.token}.pdf"'},
    )


@router.post("/public/offers/{token}/respond", response_model=OfferOut)
def respond_to_offer(
    token: str,
    payload: OfferRespondRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> OfferOut:
    offer = db.scalar(_offer_query().where(Offer.token == token))
    if offer is None:
        raise HTTPException(status_code=404, detail="Offer token not found")

    if offer.status in ("ACCEPTED", "DECLINED"):
        raise HTTPException(status_code=409, detail=f"Offer has already been {offer.status.lower()}")

    now = _utcnow()
    if offer.expires_at < now:
        offer.status = "EXPIRED"
        db.commit()
        raise HTTPException(status_code=410, detail="This offer letter has expired")

    app = offer.application
    if payload.decision == "ACCEPTED":
        sig = (payload.signed_name or "").strip()
        if len(sig) < 2:
            raise HTTPException(status_code=400, detail="Full legal name is required for electronic signature")

        client_ip = request.client.host if request.client else "unknown"
        ua = (request.headers.get("user-agent") or "unknown")[:255]

        offer.status = "ACCEPTED"
        offer.signed_name = sig
        offer.signed_ip = client_ip
        offer.signed_user_agent = ua
        offer.signed_at = now
        app.stage = "HIRED"

        db.add(
            ApplicationEvent(
                application_id=app.id,
                event_type="OFFER_ACCEPTED",
                actor=sig,
                details=f"Offer signed digitally (SHA-256: {offer.document_hash[:12]}...)",
            )
        )
        provision_onboarding_plan(db, app, start_date=offer.start_date, actor=sig)
    else:
        offer.status = "DECLINED"
        offer.decline_reason = (payload.decline_reason or "Candidate declined").strip()
        db.add(
            ApplicationEvent(
                application_id=app.id,
                event_type="OFFER_DECLINED",
                actor=app.candidate.full_name,
                details=f"Offer declined: {offer.decline_reason}",
            )
        )

    db.commit()
    db.expire_all()
    loaded = db.scalar(_offer_query().where(Offer.id == offer.id))
    return serialize_offer(loaded)
