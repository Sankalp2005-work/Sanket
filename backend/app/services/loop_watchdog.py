"""Loop watchdog: no complaint is forgotten, and none is closed behind the citizen's back.

A sweep (on demand via ``POST /ops/loop-sweep``, or every LOOP_SWEEP_INTERVAL_MINUTES)
walks every complaint that is still open and does three things:

1. **Deadline passed -> escalate.** Each full SLA period past the due date moves the
   complaint one level up: L2 district nodal officer, L3 District Magistrate's office,
   L4 state monitoring cell. The clock restarts when the citizen reopens a complaint.
   A complaint reopened twice is escalated at once: the department's fix did not hold.
2. **Department says resolved, citizen silent -> remind.** After LOOP_REMINDER_DAYS the
   citizen is reminded on WhatsApp, and citizens who registered by phone get a voice call
   with a keypad answer (1 = fixed, 2 = not fixed).
3. **Still silent -> a person calls.** After LOOP_CALLBACK_DAYS (or at once when no
   number is on file) the complaint goes on the helpline's callback list.

It never closes anything. Closing stays with ``apply_citizen_feedback`` alone (see
``tests/test_responsible_ai_validation.py``). Every action is an audit-log entry with
actor ``loop_watchdog`` and is idempotent: running the sweep twice does nothing new.
"""

import logging
import threading
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import AuditLog, CitizenContact, Grievance, GrievanceResolution, GrievanceStatusEnum
from app.services import contact_vault, messaging

logger = logging.getLogger(__name__)

ACTOR = "loop_watchdog"
MAX_LEVEL = 3
LEVELS = {
    1: ("L2 district nodal officer", "ज़िला नोडल अधिकारी (L2)"),
    2: ("L3 District Magistrate's office", "ज़िलाधिकारी कार्यालय (L3)"),
    3: ("L4 state monitoring cell", "राज्य निगरानी प्रकोष्ठ (L4)"),
}
OPEN_STATES = {
    GrievanceStatusEnum.auto_routed,
    GrievanceStatusEnum.overridden,
    GrievanceStatusEnum.reopened,
    GrievanceStatusEnum.abstained,
}
REPEAT_REOPEN = 2
REOPEN_ESCALATION_MARK = "reopened twice"


def _utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


@dataclass
class SweepReport:
    now: datetime
    simulated_days: float
    checked: int = 0
    escalated: list[dict] = field(default_factory=list)
    reminders: list[dict] = field(default_factory=list)
    callbacks: list[dict] = field(default_factory=list)
    numbers_erased: int = 0

    def as_dict(self) -> dict:
        return {
            "now": self.now.isoformat(),
            "simulated_days": self.simulated_days,
            "checked": self.checked,
            "escalated": self.escalated,
            "reminders": self.reminders,
            "callbacks": self.callbacks,
            "numbers_erased": self.numbers_erased,
        }


def _audits(db: Session, grievance_id: int, action: str, since: Optional[datetime] = None) -> list[AuditLog]:
    q = select(AuditLog).where(AuditLog.grievance_id == grievance_id, AuditLog.action == action)
    if since is not None:
        q = q.where(AuditLog.created_at >= since)
    return list(db.execute(q.order_by(AuditLog.id)).scalars())


def escalation_level(db: Session, grievance_id: int) -> int:
    return min(
        MAX_LEVEL,
        db.execute(
            select(func.count()).select_from(AuditLog)
            .where(AuditLog.grievance_id == grievance_id, AuditLog.action == "escalated")
        ).scalar_one(),
    )


def clock_start(db: Session, grievance: Grievance) -> datetime:
    """The SLA clock runs from filing, and restarts when the citizen reopens the complaint."""
    reopened = _audits(db, grievance.id, "reopened")
    start = _utc(grievance.created_at)
    if reopened:
        start = max(start, _utc(reopened[-1].created_at))
    return start


def _escalate(db: Session, grievance: Grievance, why: str, notify: bool) -> dict:
    level = escalation_level(db, grievance.id) + 1
    en, hi = LEVELS[level]
    db.add(AuditLog(grievance_id=grievance.id, action="escalated", actor=ACTOR,
                    reason=f"Escalated to {en}: {why}"))
    db.commit()
    if notify:
        messaging.notify_status(grievance.id, "escalated", {"level_en": en, "level_hi": hi})
    return {"ticket_id": grievance.ticket_id, "level": f"L{level + 1}", "to": en, "why": why}


def on_reopen(db: Session, grievance: Grievance, notify: bool = True) -> Optional[dict]:
    """Called when a citizen reopens: a second reopen goes straight to a senior officer."""
    if len(_audits(db, grievance.id, "reopened")) < REPEAT_REOPEN:
        return None
    if any(REOPEN_ESCALATION_MARK in a.reason for a in _audits(db, grievance.id, "escalated")):
        return None
    if escalation_level(db, grievance.id) >= MAX_LEVEL:
        return None
    return _escalate(
        db, grievance,
        f"citizen {REOPEN_ESCALATION_MARK}, the department's fix did not hold", notify,
    )


def _check_deadline(db: Session, grievance: Grievance, now: datetime, report: SweepReport) -> None:
    if not grievance.sla_days:
        return
    start = clock_start(db, grievance)
    period = timedelta(days=grievance.sla_days)
    due = start + period
    if now <= due:
        return
    # Escalations caused by the deadline since the clock last started.
    done = sum(1 for a in _audits(db, grievance.id, "escalated", since=start)
               if REOPEN_ESCALATION_MARK not in a.reason)
    # One level per full SLA period overdue: due -> L2, due + 1 period -> L3, ...
    owed = 1 + int((now - due) / period)
    while done < owed and escalation_level(db, grievance.id) < MAX_LEVEL:
        days_late = (now - due).days
        report.escalated.append(_escalate(
            db, grievance,
            f"SLA of {grievance.sla_days} day(s) passed {days_late} day(s) ago with no resolution",
            notify=True,
        ))
        done += 1


def _remind(db: Session, grievance: Grievance, number: int) -> dict:
    """Remind every reachable number: WhatsApp for all, a voice call for phone filers."""
    from app.services import sms

    s = get_settings()
    whatsapp = calls = texts = 0
    for contact in contact_vault.subscribers(db, grievance.id):
        phone = contact_vault.decrypt(contact.phone_encrypted)
        if not phone:
            continue
        dept = grievance.department.name if grievance.department else None
        text = messaging.status_message("reminder", grievance.ticket_id, dept, None)
        if text and messaging.send_text(phone, text).ok:
            whatsapp += 1
        if sms.wants_sms(contact.channel) and sms.send_reminder(phone, grievance.ticket_id).ok:
            texts += 1
        if s.loop_voice_reminders and contact.channel not in {"whatsapp"}:
            purpose = (f"Reminder {number} for {grievance.ticket_id}: is it fixed? "
                       "Keypad 1 = yes, 2 = no")
            if messaging.place_call(phone, purpose).ok:
                calls += 1
    via = ", ".join(p for p in (f"WhatsApp x{whatsapp}" if whatsapp else "",
                                f"SMS x{texts}" if texts else "",
                                f"voice call x{calls}" if calls else "") if p) or "no reachable number"
    db.add(AuditLog(grievance_id=grievance.id, action="citizen_reminder", actor=ACTOR,
                    reason=f"Reminder {number}: asked the citizen to confirm the fix ({via}). "
                           "The complaint stays open until the citizen answers."))
    db.commit()
    return {"ticket_id": grievance.ticket_id, "reminder": number, "whatsapp": whatsapp, "sms": texts, "calls": calls}


def _check_awaiting_citizen(db: Session, grievance: Grievance, now: datetime, report: SweepReport) -> None:
    latest = db.execute(
        select(GrievanceResolution).where(GrievanceResolution.grievance_id == grievance.id)
        .order_by(desc(GrievanceResolution.id)).limit(1)
    ).scalar_one_or_none()
    if latest is None or latest.citizen_satisfied is not None:
        return
    resolved_at = _utc(latest.created_at)
    waited = now - resolved_at
    s = get_settings()
    try:
        steps = sorted(float(x) for x in s.loop_reminder_days.split(",") if x.strip())
    except ValueError:
        steps = [2.0, 4.0]
    sent = len(_audits(db, grievance.id, "citizen_reminder", since=resolved_at))
    due_reminders = sum(1 for d in steps if waited >= timedelta(days=d))
    reachable = bool(contact_vault.subscribers(db, grievance.id))
    if sent < due_reminders:
        report.reminders.append(_remind(db, grievance, sent + 1))
    already = _audits(db, grievance.id, "citizen_callback_needed", since=resolved_at)
    no_number = not reachable and due_reminders > 0
    if not already and (waited >= timedelta(days=s.loop_callback_days) or no_number):
        why = ("no reachable number on file" if no_number
               else f"no answer {int(waited.days)} day(s) after the department reported it resolved")
        db.add(AuditLog(grievance_id=grievance.id, action="citizen_callback_needed", actor=ACTOR,
                        reason=f"Helpline agent to call the citizen and ask if it is fixed: {why}. "
                               "Not closed: only the citizen's answer can close it."))
        db.commit()
        report.callbacks.append({"ticket_id": grievance.ticket_id, "why": why})


def sweep(
    db: Session,
    simulate_days: float = 0.0,
    now: Optional[datetime] = None,
    ticket_ids: Optional[list[str]] = None,
) -> SweepReport:
    """One pass over open and awaiting-confirmation complaints. Idempotent."""
    now = (now or datetime.now(timezone.utc)) + timedelta(days=simulate_days)
    report = SweepReport(now=now, simulated_days=simulate_days)
    q = select(Grievance).where(Grievance.status.in_(list(OPEN_STATES | {GrievanceStatusEnum.resolved})))
    if ticket_ids:
        q = q.where(Grievance.ticket_id.in_([t.strip().upper() for t in ticket_ids]))
    rows = db.execute(q.order_by(Grievance.id)).scalars().all()
    for grievance in rows:
        report.checked += 1
        try:
            if grievance.status == GrievanceStatusEnum.resolved:
                _check_awaiting_citizen(db, grievance, now, report)
            else:
                _check_deadline(db, grievance, now, report)
                if grievance.status == GrievanceStatusEnum.reopened:
                    hit = on_reopen(db, grievance)
                    if hit:
                        report.escalated.append(hit)
        except Exception:  # noqa: BLE001 — one bad ticket must not stop the sweep
            db.rollback()
            logger.exception("Loop sweep failed for %s", grievance.ticket_id)
    try:
        _apply_retention(db, now, report, ticket_ids)
    except Exception:  # noqa: BLE001
        db.rollback()
        logger.exception("Retention step failed")
    return report


def _apply_retention(db: Session, now: datetime, report: SweepReport, ticket_ids: Optional[list[str]]) -> None:
    """DPDP: delete phone numbers CONTACT_RETENTION_DAYS after the citizen closed the complaint."""
    days = get_settings().contact_retention_days
    if days <= 0:
        return
    q = (
        select(CitizenContact, Grievance)
        .join(Grievance, Grievance.id == CitizenContact.grievance_id)
        .where(Grievance.status == GrievanceStatusEnum.closed, CitizenContact.channel != contact_vault.ERASED)
    )
    if ticket_ids:
        q = q.where(Grievance.ticket_id.in_([t.strip().upper() for t in ticket_ids]))
    due: list[CitizenContact] = []
    for contact, grievance in db.execute(q).all():
        closed = _audits(db, grievance.id, "closed")
        if closed and now - _utc(closed[-1].created_at) >= timedelta(days=days):
            due.append(contact)
    if due:
        report.numbers_erased += contact_vault.erase_contacts(
            db, due, f"retention period of {days} days after closure ended", actor="retention_policy"
        )


# ----------------------------------------------------------------------------- loop health
def _channel_of(contacts: list[CitizenContact]) -> str:
    return contacts[0].channel if contacts else "web_no_number"


def loop_health(db: Session, now: Optional[datetime] = None) -> dict:
    """Is every loop closing? Counts by stage and by the channel the citizen used."""
    now = now or datetime.now(timezone.utc)
    grievances = db.execute(select(Grievance)).scalars().all()
    contacts: dict[int, list[CitizenContact]] = {}
    for c in db.execute(select(CitizenContact).order_by(CitizenContact.id)).scalars():
        contacts.setdefault(c.grievance_id, []).append(c)
    audits: dict[int, dict[str, list[AuditLog]]] = {}
    for a in db.execute(
        select(AuditLog).where(AuditLog.action.in_(
            ["escalated", "reopened", "closed", "citizen_reminder", "citizen_callback_needed", "resolved"]
        )).order_by(AuditLog.id)
    ).scalars():
        audits.setdefault(a.grievance_id, {}).setdefault(a.action, []).append(a)
    latest_res: dict[int, GrievanceResolution] = {}
    for r in db.execute(select(GrievanceResolution).order_by(GrievanceResolution.id)).scalars():
        latest_res[r.grievance_id] = r

    totals = {"filed": 0, "open": 0, "overdue": 0, "escalated_open": 0, "awaiting_citizen": 0,
              "reminded": 0, "callback_needed": 0, "reopened_ever": 0, "closed_by_citizen": 0,
              "pending_triage": 0}
    levels = {LEVELS[k][0]: 0 for k in LEVELS}
    by_channel: dict[str, dict[str, int]] = {}
    by_source: dict[str, int] = {}
    for reason in db.execute(select(AuditLog.reason).where(AuditLog.action == "filing_source")).scalars():
        src = (reason or "").partition("=")[2] or "web"
        by_source[src] = by_source.get(src, 0) + 1
    callback_list: list[dict] = []
    overdue_list: list[dict] = []
    close_days: list[float] = []

    for g in grievances:
        a = audits.get(g.id, {})
        channel = _channel_of(contacts.get(g.id, []))
        ch = by_channel.setdefault(channel, {"filed": 0, "open": 0, "awaiting_citizen": 0, "closed": 0})
        totals["filed"] += 1
        ch["filed"] += 1
        if a.get("reopened"):
            totals["reopened_ever"] += 1
        level = min(MAX_LEVEL, len(a.get("escalated", [])))
        if g.status == GrievanceStatusEnum.closed:
            totals["closed_by_citizen"] += 1
            ch["closed"] += 1
            if a.get("closed"):
                close_days.append((_utc(a["closed"][-1].created_at) - _utc(g.created_at)).total_seconds() / 86400)
        elif g.status == GrievanceStatusEnum.resolved:
            totals["awaiting_citizen"] += 1
            ch["awaiting_citizen"] += 1
            res = latest_res.get(g.id)
            since = _utc(res.created_at) if res else _utc(g.updated_at)
            if any(_utc(x.created_at) >= since for x in a.get("citizen_reminder", [])):
                totals["reminded"] += 1
            if any(_utc(x.created_at) >= since for x in a.get("citizen_callback_needed", [])):
                totals["callback_needed"] += 1
                owner = contact_vault.owner_contact(db, g.id)
                callback_list.append({
                    "ticket_id": g.ticket_id,
                    "department": g.department.name if g.department else None,
                    "days_waiting": round((now - since).total_seconds() / 86400, 1),
                    "number": owner.phone_masked if owner else None,
                    "channel": channel,
                })
        elif g.status == GrievanceStatusEnum.pending:
            totals["pending_triage"] += 1
            ch["open"] += 1
            totals["open"] += 1
        else:
            totals["open"] += 1
            ch["open"] += 1
            if level:
                totals["escalated_open"] += 1
                levels[LEVELS[level][0]] += 1
            if g.sla_days:
                start = _utc(g.created_at)
                if a.get("reopened"):
                    start = max(start, _utc(a["reopened"][-1].created_at))
                due = start + timedelta(days=g.sla_days)
                if now > due:
                    totals["overdue"] += 1
                    overdue_list.append({
                        "ticket_id": g.ticket_id,
                        "department": g.department.name if g.department else None,
                        "days_overdue": round((now - due).total_seconds() / 86400, 1),
                        "level": LEVELS[level][0] if level else "L1 department",
                        "channel": channel,
                    })

    answered = totals["closed_by_citizen"] + totals["reopened_ever"]
    close_days.sort()
    return {
        "generated_at": now.isoformat(),
        "totals": totals,
        "escalation_levels": levels,
        "citizen_confirmed_rate": round(totals["closed_by_citizen"] / answered, 4) if answered else None,
        "median_days_to_close": round(close_days[len(close_days) // 2], 1) if close_days else None,
        "by_channel": by_channel,
        # Web filings that said where they came from (QR poster, installed app).
        "by_source": by_source,
        "callback_list": sorted(callback_list, key=lambda x: -x["days_waiting"])[:25],
        "overdue_list": sorted(overdue_list, key=lambda x: -x["days_overdue"])[:25],
        "sweep_interval_minutes": get_settings().loop_sweep_interval_minutes,
    }


# ----------------------------------------------------------------------------- background
_stop = threading.Event()


def start_background_sweeps() -> Optional[threading.Thread]:
    minutes = get_settings().loop_sweep_interval_minutes
    if minutes <= 0:
        return None

    def run() -> None:
        from app.core.db import get_session_factory

        while not _stop.wait(minutes * 60):
            try:
                with get_session_factory()() as db:
                    r = sweep(db)
                if r.escalated or r.reminders or r.callbacks:
                    logger.info("Loop sweep: %d escalated, %d reminded, %d callbacks",
                                len(r.escalated), len(r.reminders), len(r.callbacks))
            except Exception:  # noqa: BLE001
                logger.exception("Loop sweep failed")

    thread = threading.Thread(target=run, name="loop-watchdog", daemon=True)
    thread.start()
    return thread
