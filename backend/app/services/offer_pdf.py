"""Generate RFC-5545 .ics calendar invites and PDF digital offer letters."""

from __future__ import annotations

from datetime import datetime, timezone

from fpdf import FPDF
from fpdf.enums import XPos, YPos

from app.models.entities import Application, Interview, Offer


def _fmt_ics_dt(dt: datetime) -> str:
    return dt.strftime("%Y%m%dT%H%M%S")


def build_interview_ics(interview: Interview, app: Application) -> str:
    """Create a valid iCalendar (.ics) invite payload."""
    now_utc = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    cand = app.candidate
    job = app.job
    interviewer = interview.interviewer
    summary = f"Interview: {cand.full_name} - {job.title} ({interview.round_name})"
    description = (
        f"Candidate: {cand.full_name} ({cand.email})\\n"
        f"Role: {job.title}\\n"
        f"Round: {interview.round_name} [{interview.interview_type}]\\n"
        f"Interviewer: {interviewer.full_name}\\n"
        f"Join Link: {interview.meeting_link}"
    )
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//TalentFlow ATS//Ravionics//EN",
        "METHOD:REQUEST",
        "BEGIN:VEVENT",
        f"UID:{interview.ics_uid}",
        f"DTSTAMP:{now_utc}",
        f"DTSTART:{_fmt_ics_dt(interview.scheduled_start)}",
        f"DTEND:{_fmt_ics_dt(interview.scheduled_end)}",
        f"SUMMARY:{summary}",
        f"DESCRIPTION:{description}",
        f"LOCATION:{interview.meeting_link}",
        "ORGANIZER;CN=TalentFlow Recruiting:mailto:talent@ravionics.dev",
        f"ATTENDEE;CN={cand.full_name};RSVP=TRUE:mailto:{cand.email}",
        f"ATTENDEE;CN={interviewer.full_name};RSVP=TRUE:mailto:{interviewer.email}",
        "STATUS:CONFIRMED",
        "END:VEVENT",
        "END:VCALENDAR",
    ]
    return "\r\n".join(lines) + "\r\n"


def _latin_safe(text: str) -> str:
    """Replace non-Latin-1 Unicode punctuation for built-in FPDF core fonts."""
    replacements = {
        "₹": "INR ",
        "—": "-",
        "–": "-",
        "’": "'",
        "‘": "'",
        "“": '"',
        "”": '"',
        "•": "*",
    }
    for src, dst in replacements.items():
        text = text.replace(src, dst)
    return text.encode("latin-1", errors="replace").decode("latin-1")


def generate_offer_pdf(offer: Offer, app: Application) -> bytes:
    """Render a structured PDF offer letter including compensation & e-signature verification stamp."""
    cand = app.candidate
    pdf = FPDF()
    pdf.set_margins(15, 15, 15)
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.add_page()

    # Header band
    pdf.set_fill_color(15, 23, 42)
    pdf.rect(0, 0, 210, 34, "F")
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 18)
    pdf.set_xy(15, 9)
    pdf.cell(pdf.epw, 8, "TALENTFLOW | DIGITAL OFFER LETTER", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_x(15)
    pdf.cell(pdf.epw, 6, f"Offer Token: {offer.token}   |   Status: {offer.status}")

    pdf.set_text_color(30, 41, 59)
    pdf.set_xy(pdf.l_margin, 44)
    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(
        pdf.epw,
        8,
        _latin_safe(f"Dear {cand.full_name},"),
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )
    pdf.ln(2)

    pdf.set_font("Helvetica", "", 10.5)
    intro = (
        f"We are delighted to extend a formal offer of employment for the position of "
        f"{offer.role_title} in our {offer.department} department. Your target start date "
        f"(Day 1) is {offer.start_date.strftime('%B %d, %Y')}."
    )
    pdf.set_x(pdf.l_margin)
    pdf.multi_cell(pdf.epw, 6, _latin_safe(intro))
    pdf.ln(4)

    # Compensation Summary Box
    pdf.set_fill_color(241, 245, 249)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(
        pdf.epw,
        8,
        " Compensation & Terms Summary",
        fill=True,
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )
    pdf.set_font("Helvetica", "", 10)
    rows = [
        ("Role Title", offer.role_title),
        ("Department", offer.department),
        ("Base Compensation", f"{offer.currency} {float(offer.base_salary):,.2f} / year"),
        ("Performance Bonus", f"{offer.currency} {float(offer.bonus):,.2f}"),
        ("Equity / Stipend", offer.equity_or_stipend or "Standard company benefits"),
        ("Target Start Date", offer.start_date.isoformat()),
        ("Offer Valid Until", offer.expires_at.strftime("%Y-%m-%d %H:%M UTC")),
    ]
    label_w = 52
    val_w = pdf.epw - label_w
    for label, val in rows:
        pdf.set_font("Helvetica", "B", 9.5)
        pdf.cell(label_w, 7, _latin_safe(f"  {label}"), border="B")
        pdf.set_font("Helvetica", "", 9.5)
        pdf.cell(val_w, 7, _latin_safe(val), border="B", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.ln(5)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(pdf.epw, 7, "Employment Terms & Conditions", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 9.5)
    for line in offer.terms_markdown.splitlines():
        clean = line.lstrip("#*- ").strip()
        pdf.set_x(pdf.l_margin)
        if clean:
            pdf.multi_cell(pdf.epw, 5.5, _latin_safe(f"- {clean}"))
        else:
            pdf.ln(2)

    pdf.ln(6)
    pdf.set_fill_color(236, 253, 245)
    pdf.set_font("Helvetica", "B", 10)
    pdf.set_x(pdf.l_margin)
    pdf.cell(
        pdf.epw,
        7,
        " Digital Signature & Audit Verification",
        fill=True,
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )
    pdf.set_font("Helvetica", "", 9)
    pdf.set_x(pdf.l_margin)
    pdf.multi_cell(pdf.epw, 5, _latin_safe(f"SHA-256 Document Digest: {offer.document_hash}"))
    pdf.set_x(pdf.l_margin)
    if offer.status == "ACCEPTED" and offer.signed_name:
        signed_str = offer.signed_at.strftime("%Y-%m-%d %H:%M:%S UTC") if offer.signed_at else ""
        pdf.multi_cell(
            pdf.epw,
            5,
            _latin_safe(
                f"Electronically Signed By: {offer.signed_name} | Timestamp: {signed_str} | IP: {offer.signed_ip or 'N/A'}"
            ),
        )
    elif offer.status == "DECLINED":
        pdf.multi_cell(pdf.epw, 5, _latin_safe(f"Declined Reason: {offer.decline_reason or 'Not provided'}"))
    else:
        pdf.multi_cell(pdf.epw, 5, "Awaiting candidate electronic signature via TalentFlow Offer Portal.")

    output = pdf.output()
    return bytes(output) if isinstance(output, (bytearray, bytes)) else output.encode("latin-1")
