from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class CitizenContact(Base):
    """A citizen's phone number linked to one complaint, for WhatsApp updates and OTP.

    The number is never stored in clear text: ``phone_hash`` (keyed HMAC) finds it,
    ``phone_encrypted`` (Fernet) is decrypted only to send a message, ``phone_masked``
    is what officers and logs see. The complaint text itself stays PII-redacted.
    """

    __tablename__ = "citizen_contacts"
    __table_args__ = (UniqueConstraint("grievance_id", "phone_hash", name="uq_contact_grievance_phone"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    grievance_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("grievances.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    phone_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    phone_encrypted: Mapped[str] = mapped_column(Text, nullable=False)
    phone_masked: Mapped[str] = mapped_column(String(32), nullable=False)
    channel: Mapped[str] = mapped_column(String(16), nullable=False, default="whatsapp")
    verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    updates_opt_in: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    consent_version: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    opted_out_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class OtpChallenge(Base):
    """A one-time code sent to a citizen. Only a hash of the code is stored."""

    __tablename__ = "otp_challenges"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    grievance_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("grievances.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    phone_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    code_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    purpose: Mapped[str] = mapped_column(String(32), nullable=False, default="citizen_action")
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    consumed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
