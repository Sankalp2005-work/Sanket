"""India stack endpoints: Indian-language services, DPDP Act notice and rights, translation.

- ``GET  /india/status``                which Indian providers are live (Bhashini, Sarvam, DLT SMS)
- ``GET  /privacy/notice``              DPDP Act 2023 / Rules 2025 consent notice (Hindi + English)
- ``POST /track/{ticket}/erase-number`` the citizen deletes their number (needs the OTP token)
- ``POST /grievances/{id}/translate``   officer reads a complaint in Hindi or English (redacted text only)
"""

from typing import Literal, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.models import AuditLog, Grievance
from app.services import contact_vault, indic_stack, intake_callback, otp, sms

router = APIRouter(tags=["india"])

NOTICE_VERSION = "dpdp-notice-v1 (8 Dec 2026)"


@router.get("/india/status")
def india_status() -> dict:
    s = get_settings()
    return {
        **indic_stack.status(),
        "sms": {"provider": s.sms_provider if sms.sms_configured() else "demo_outbox", "dlt_templates": sms.TEMPLATES},
        "intake_callback_available": intake_callback.ready(),
        "helpline_number": s.helpline_number,
        "timezone": "Asia/Kolkata (IST)",
        "notice_version": NOTICE_VERSION,
    }


@router.get("/privacy/notice")
def privacy_notice() -> dict:
    """Itemised notice: what is collected, why, for how long, and the citizen's rights."""
    s = get_settings()
    days = s.contact_retention_days
    return {
        "version": NOTICE_VERSION,
        "data_fiduciary": s.data_fiduciary_name,
        "contact": s.grievance_officer_contact,
        "items": [
            {
                "data_hi": "मोबाइल नंबर (वैकल्पिक)",
                "data_en": "Mobile number (optional)",
                "purpose_hi": "मोबाइल सत्यापन, उससे जुड़ी शिकायतें, रसीद, स्थिति की सूचना और आपकी सहमति से शिकायत दर्ज होने पर एक कॉल",
                "purpose_en": "Mobile verification, linked complaints, receipts, status updates and one filing call with your consent",
                "kept_hi": f"शिकायत बंद होने के {days} दिन बाद अपने-आप मिटा दिया जाता है",
                "kept_en": f"Deleted automatically {days} days after the complaint is closed",
                "how_hi": "एन्क्रिप्ट करके रखा जाता है; अधिकारियों को केवल आख़िरी 4 अंक दिखते हैं",
                "how_en": "Stored encrypted; officers see only the last 4 digits; never written in logs",
            },
            {
                "data_hi": "इस डिवाइस पर सेव टिकट नंबर (वैकल्पिक)",
                "data_en": "Ticket numbers saved on this device (optional)",
                "purpose_hi": "‘मेरी शिकायतें’ से टिकट दोबारा खोलना",
                "purpose_en": "Reopening a ticket from My complaints",
                "kept_hi": "हटाने या ब्राउज़र का डेटा साफ़ करने तक",
                "kept_en": "Until removed or browser data is cleared",
                "how_hi": "टिकट नंबर केवल इस ब्राउज़र में सेव होता है। साझा फ़ोन पर उसे हटा दें।",
                "how_en": "The ticket number is saved in this browser. Remove it after use on a shared phone.",
            },
            {
                "data_hi": "शिकायत का विवरण (लिखा, बोला या फ़ोटो)",
                "data_en": "The complaint (typed, spoken or photo)",
                "purpose_hi": "सही विभाग तक पहुँचाना और समाधान पर नज़र रखना",
                "purpose_en": "Sending it to the right department and following it until fixed",
                "kept_hi": "सरकारी अभिलेख नियमों के अनुसार",
                "kept_en": "As government record-keeping rules require",
                "how_hi": "नाम, फ़ोन, आधार जैसे निजी विवरण सहेजने और किसी भी AI को भेजने से पहले हटा दिए जाते हैं; "
                          "फ़ोटो से स्थान (EXIF) हटाया जाता है; आवाज़ को लिखित में बदला जाता है, रिकॉर्डिंग रखी नहीं जाती",
                "how_en": "Names, phone numbers, Aadhaar and similar details are removed before storage and before any AI "
                          "sees the text; photo location data (EXIF) is stripped; speech is turned into text and the "
                          "recording is not kept",
            },
        ],
        "processors_en": (
            "Text AI (Groq or an Indian provider), the duplicate-matching model (BGE-M3, self-hosted) and "
            "translation (Bhashini / Sarvam) receive only the redacted text; "
            "speech-to-text receives the audio to transcribe it. Messages go through WhatsApp (Meta), a DLT-registered "
            "SMS gateway and a voice-call provider. Nothing is sold or used for advertising."
        ),
        "processors_hi": (
            "लिखित शिकायत का निजी जानकारी से मुक्त पाठ वर्गीकरण, मिलती-जुलती शिकायतों की पहचान "
            "और अनुवाद की सेवाओं को भेजा जाता है। आवाज़ को लिखित रूप देने वाली सेवा को ऑडियो मिलता है। "
            "संदेश भेजने के लिए व्हाट्सऐप, एसएमएस और फ़ोन सेवा का उपयोग होता है। "
            "जानकारी बेची नहीं जाती और विज्ञापन में उपयोग नहीं होती।"
        ),
        "rights_hi": [
            "सहमति कभी भी वापस लें: WhatsApp पर STOP भेजें",
            "अपना नंबर मिटवाएँ: WhatsApp पर DELETE भेजें, या ट्रैकिंग पेज पर 'मेरा नंबर हटाएँ'",
            "अपनी शिकायत की स्थिति देखें और विवरण जोड़ें: ट्रैकिंग पेज, सहायक या हेल्पलाइन",
            f"शिकायत: {s.grievance_officer_contact}; संतुष्ट न हों तो भारतीय डेटा संरक्षण बोर्ड से",
        ],
        "rights_en": [
            "Withdraw consent any time: send STOP on WhatsApp",
            "Delete your number: send DELETE on WhatsApp, or 'Delete my number' on the tracking page",
            "See your complaint's status and add details: tracking page, Sahayak or the helpline",
            f"Complaints: {s.grievance_officer_contact}; if unresolved, the Data Protection Board of India",
        ],
        "law": "Digital Personal Data Protection Act, 2023 and DPDP Rules, 2025",
    }


@router.post("/track/{ticket_id}/erase-number")
def erase_number(
    ticket_id: str,
    db: Session = Depends(get_db),
    x_citizen_token: Optional[str] = Header(default=None),
) -> dict:
    """Delete the verified number from every complaint it is linked to (DPDP right to erasure)."""
    from app.api.resolution import _get_by_ticket

    grievance = _get_by_ticket(db, ticket_id)
    prefix = otp.token_phone_prefix(x_citizen_token, grievance.id)
    if prefix is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Verify your mobile number with the one-time code first, so only you can delete it.",
        )
    erased = contact_vault.erase_contacts(
        db, contact_vault.contacts_by_hash_prefix(db, prefix), "the citizen asked to delete it"
    )
    return {"erased": erased}


class TranslateRequest(BaseModel):
    target: Literal["en", "hi"] = "en"


@router.post("/grievances/{grievance_id}/translate")
def translate_grievance(grievance_id: int, payload: TranslateRequest, db: Session = Depends(get_db)) -> dict:
    """Officer reads a complaint in English or Hindi. Only the redacted text is sent."""
    grievance = db.get(Grievance, grievance_id)
    if grievance is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Grievance not found")
    source = grievance.language if grievance.language in indic_stack.LANGS else "hi"
    source = "hi" if source in {"awadhi", "bhojpuri"} else source
    if source == payload.target:
        return {"text": grievance.raw_text_redacted, "provider": "none", "source": source, "target": payload.target}
    if indic_stack.provider() is None:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "No Indian translation service configured. Set BHASHINI_USER_ID + BHASHINI_ULCA_API_KEY "
            "(free at bhashini.gov.in) or SARVAM_API_KEY.",
        )
    try:
        result = indic_stack.translate(grievance.raw_text_redacted, source, payload.target)
    except indic_stack.IndicError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(exc)) from exc
    db.add(AuditLog(grievance_id=grievance.id, action="translated", actor=result.provider,
                    reason=f"Officer view translated {source} -> {payload.target} (redacted text only)."))
    db.commit()
    return {"text": result.text, "provider": result.provider, "source": source, "target": payload.target}
