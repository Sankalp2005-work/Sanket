"""SMS for citizens without WhatsApp, the TRAI way: DLT-registered sender and templates.

In India every commercial or government SMS must come from a header (sender ID) and a
template approved on a DLT platform (TRAI TCCCPR 2018); free text is blocked by operators.
So SANKET sends only three fixed templates, whose exact wording is below and is what gets
registered on DLT, and fills in their variables:

- ``receipt``   right after a complaint is filed by phone call or at a CSC/web form
- ``status``    escalated / resolved (please confirm) / reopened / closed
- ``reminder``  the department says it is fixed and the citizen has not answered
- ``otp``       the one-time code that unlocks confirm/reopen on /track (when WhatsApp is not
                available, or the citizen asks for SMS)

Provider: MSG91 (``POST /api/v5/flow/`` with an ``authkey`` header and the template ID);
any other DLT-compliant gateway can replace ``_send_msg91``. With ``SMS_PROVIDER=off`` the
messages only go to the developer outbox (demo mode), so the flow can be shown for free.

``SMS_PROVIDER=httpsms`` sends the same texts from a linked Android phone (the open-source
httpSMS app on an ordinary SIM): person-to-person SMS, so no DLT header is needed, and the
phone also receives citizens' SMS and missed calls (``app/services/linked_phone.py``). It is
meant for pilots and demos; a statewide service needs the DLT route above.
"""

import logging
import threading
from typing import Optional

import httpx

from app.core.config import get_settings, is_configured_key
from app.services.messaging import SendResult, force_demo, record

logger = logging.getLogger(__name__)

# Text to register on DLT. {#var#} is DLT's placeholder; MSG91 maps var1, var2, ... in order.
TEMPLATES: dict[str, str] = {
    "receipt": (
        "SANKET: आपकी शिकायत {#var#} दर्ज हुई। फ़ोन कोड {#var#}। स्थिति जानने के लिए {#var#} पर कॉल करें। "
        "समस्या हल होने पर आपकी पुष्टि के बिना शिकायत बंद नहीं होगी।"
    ),
    "status": "SANKET: शिकायत {#var#}: {#var#}। जानकारी के लिए {#var#} पर कॉल करें।",
    "reminder": (
        "SANKET: विभाग के अनुसार शिकायत {#var#} हल हो गई है। क्या यह सच है? {#var#} पर कॉल करें, "
        "1 = हाँ, 2 = नहीं। आपके जवाब तक शिकायत खुली रहेगी।"
    ),
    "otp": "SANKET: शिकायत {#var#} के लिए आपका सत्यापन कोड {#var#} है। 5 मिनट तक मान्य। यह कोड किसी को न बताएँ।",
}
# Short Hindi phrases for the ``status`` template's second variable.
STATUS_PHRASES = {
    "escalated": "समय-सीमा निकलने पर वरिष्ठ अधिकारी को भेजी गई",
    "resolved": "विभाग ने समाधान बताया, कृपया पुष्टि करें",
    "reopened": "आपकी प्रतिक्रिया पर फिर से खोली गई",
    "closed": "आपकी पुष्टि पर बंद की गई",
    "overridden": "अधिकारी ने सही विभाग को भेजी",
}
_TEMPLATE_SETTING = {
    "receipt": "sms_template_receipt",
    "status": "sms_template_status",
    "reminder": "sms_template_reminder",
    "otp": "sms_template_otp",
}


def render(kind: str, values: list[str]) -> str:
    text = TEMPLATES[kind]
    for v in values:
        text = text.replace("{#var#}", v, 1)
    return text


def provider() -> str:
    return get_settings().sms_provider.strip().lower()


def linked_phone_configured() -> bool:
    """An Android phone running httpSMS is SANKET's SMS number (no DLT: person-to-person SMS)."""
    s = get_settings()
    return provider() == "httpsms" and is_configured_key(s.httpsms_api_key) and bool(s.httpsms_from.strip())


def sms_configured() -> bool:
    s = get_settings()
    if provider() == "httpsms":
        return linked_phone_configured()
    return (
        provider() == "msg91"
        and is_configured_key(s.msg91_auth_key)
        and bool(s.sms_sender_id.strip())
    )


def sms_otp_ready() -> bool:
    """A real SMS can carry the one-time code (gateway and, for MSG91, the OTP template are set)."""
    if provider() == "httpsms":
        return linked_phone_configured()
    return sms_configured() and bool(get_settings().sms_template_otp.strip())


# Outgoing SMS per number per day from the linked phone (the SIM's allowance is shared).
_daily: dict[str, tuple[str, int]] = {}
_daily_lock = threading.Lock()


def _within_daily_cap(phone: str) -> bool:
    from datetime import date

    today = date.today().isoformat()
    cap = get_settings().sms_daily_cap_per_number
    with _daily_lock:
        day, count = _daily.get(phone, (today, 0))
        if day != today:
            count = 0
        if cap > 0 and count >= cap:
            return False
        _daily[phone] = (today, count + 1)
        return True


def reset_daily_caps() -> None:
    with _daily_lock:
        _daily.clear()


def _send_httpsms(phone: str, text: str) -> SendResult:
    s = get_settings()
    if not _within_daily_cap(phone):
        return SendResult(False, "sms_linked_phone", error="Daily SMS cap for this number reached")
    try:
        resp = httpx.post(
            s.httpsms_base_url.rstrip("/") + "/v1/messages/send",
            json={"from": s.httpsms_from.strip(), "to": f"+{phone}", "content": text},
            headers={"x-api-key": s.httpsms_api_key.strip(), "accept": "application/json"},
            timeout=10.0,
        )
    except httpx.HTTPError as exc:
        return SendResult(False, "sms_linked_phone", error=f"httpSMS unreachable: {type(exc).__name__}")
    if resp.status_code >= 400:
        return SendResult(False, "sms_linked_phone", error=f"httpSMS refused ({resp.status_code}): {resp.text[:160]}")
    try:
        message_id = (resp.json().get("data") or {}).get("id")
    except (ValueError, AttributeError):
        message_id = None
    return SendResult(True, "sms_linked_phone", message_id=message_id)


def _send_msg91(phone: str, template_id: str, values: list[str]) -> SendResult:
    s = get_settings()
    recipient = {"mobiles": phone, **{f"var{i + 1}": v for i, v in enumerate(values)}}
    try:
        resp = httpx.post(
            s.msg91_base_url,
            json={"template_id": template_id, "sender": s.sms_sender_id.strip(), "short_url": "0",
                  "recipients": [recipient]},
            headers={"authkey": s.msg91_auth_key.strip(), "accept": "application/json"},
            timeout=10.0,
        )
    except httpx.HTTPError as exc:
        return SendResult(False, "sms_msg91", error=f"SMS gateway unreachable: {type(exc).__name__}")
    if resp.status_code >= 400:
        return SendResult(False, "sms_msg91", error=f"SMS gateway refused ({resp.status_code}): {resp.text[:160]}")
    try:
        body = resp.json()
    except ValueError:
        body = {}
    if str(body.get("type", "success")).lower() == "error":
        return SendResult(False, "sms_msg91", error=str(body.get("message"))[:160])
    return SendResult(True, "sms_msg91", message_id=str(body.get("message") or "") or None)


def send_sms(phone: str, kind: str, values: list[str]) -> SendResult:
    """Send one DLT template to a normalised number (91XXXXXXXXXX). Never raises."""
    from app.services.contact_vault import mask, phone_hash

    s = get_settings()
    text = render(kind, values)
    template_id = getattr(s, _TEMPLATE_SETTING[kind], "").strip()
    if force_demo.get():
        result = SendResult(True, "sms_demo")
    elif linked_phone_configured():
        result = _send_httpsms(phone, text)
    elif sms_configured() and template_id:
        result = _send_msg91(phone, template_id, values)
    else:
        result = SendResult(True, "sms_demo")
    record("out", phone_hash(phone)[:16], mask(phone), f"[SMS] {text}", result.transport,
           "failed" if not result.ok else ("demo" if result.transport == "sms_demo" else "sent"),
           result.message_id, result.error)
    if not result.ok:
        logger.warning("SMS %s failed: %s", kind, result.error)
    return result


def send_receipt(phone: str, ticket_id: str, code: Optional[str]) -> SendResult:
    return send_sms(phone, "receipt", [ticket_id, code or "-", get_settings().helpline_number])


def send_status(phone: str, ticket_id: str, event: str) -> Optional[SendResult]:
    phrase = STATUS_PHRASES.get(event)
    if phrase is None:
        return None
    return send_sms(phone, "status", [ticket_id, phrase, get_settings().helpline_number])


def send_reminder(phone: str, ticket_id: str) -> SendResult:
    return send_sms(phone, "reminder", [ticket_id, get_settings().helpline_number])


def send_otp(phone: str, ticket_id: str, code: str) -> SendResult:
    return send_sms(phone, "otp", [ticket_id, code])


def send_plain(phone: str, text: str) -> SendResult:
    """A free-text SMS reply (two-way SMS on the linked phone). Never raises.

    Only the linked phone can send free text: DLT gateways accept registered templates only.
    Anything else goes to the developer outbox.
    """
    from app.services.contact_vault import mask, phone_hash

    limit = max(70, get_settings().sms_reply_max_chars)
    text = text.strip()
    if len(text) > limit:
        text = text[: limit - 1].rstrip() + "…"
    if linked_phone_configured() and not force_demo.get():
        result = _send_httpsms(phone, text)
    else:
        result = SendResult(True, "sms_demo")
    record("out", phone_hash(phone)[:16], mask(phone), f"[SMS] {text}", result.transport,
           "failed" if not result.ok else ("demo" if result.transport == "sms_demo" else "sent"),
           result.message_id, result.error)
    if not result.ok:
        logger.warning("SMS reply failed: %s", result.error)
    return result


def wants_sms(channel: str) -> bool:
    """Citizens who filed by phone, SMS or through a form/CSC may not have WhatsApp: SMS them too."""
    return channel in {"phone", "intake", "csc", "sms"}
