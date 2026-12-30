import uuid
from datetime import datetime

from sqlalchemy import Float, UniqueConstraint, DateTime, Enum, ForeignKey, Index, String, Text, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.constants import RequestStatus
from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class DoctorRequest(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "doctor_requests"

    submission_id: Mapped[uuid.UUID | None] = mapped_column()
    farmer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("farmer_profiles.id"), nullable=False
    )
    doctor_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("doctor_profiles.id")
    )
    selection_mode: Mapped[str] = mapped_column(
        String(20), nullable=False, default="MANUAL", server_default=text("'MANUAL'")
    )
    animal_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("animals.id"), nullable=False
    )
    request_description: Mapped[str | None] = mapped_column(Text)
    priority: Mapped[str] = mapped_column(String(20), nullable=False, default="MEDIUM")
    status: Mapped[RequestStatus] = mapped_column(
        Enum(RequestStatus, name="request_status"), nullable=False, default=RequestStatus.PENDING
    )
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    rejected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    farmer: Mapped["FarmerProfile"] = relationship()
    doctor: Mapped["DoctorProfile | None"] = relationship()
    animal: Mapped["Animal"] = relationship()

    __table_args__ = (
        UniqueConstraint("farmer_id", "submission_id", name="uq_dispatch_submission"),
        Index("ix_doctor_requests_farmer_id", "farmer_id"),
        Index("ix_doctor_requests_doctor_id", "doctor_id"),
        Index("ix_doctor_requests_animal_id", "animal_id"),
        Index("ix_doctor_requests_status", "status"),
    )


class DoctorOffer(Base):
    __tablename__ = "doctor_offers"

    request_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("doctor_requests.id"), primary_key=True)
    doctor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("doctor_profiles.id"), primary_key=True)
    offered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    opened_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    distance_km: Mapped[float | None] = mapped_column(Float)
    outcome: Mapped[str] = mapped_column(String(20))

    __table_args__ = (
        Index("uq_open_offer", "request_id", unique=True, postgresql_where=text("outcome = 'PENDING'")),
        Index("ix_offer_inbox", "doctor_id", "outcome"),
    )
