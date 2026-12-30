import uuid
from datetime import date

from sqlalchemy import Date, ForeignKey, JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, CreatedAtMixin, UUIDPrimaryKeyMixin


class DmiCalculation(Base, UUIDPrimaryKeyMixin, CreatedAtMixin):
    __tablename__ = "dmi_calculations"

    farmer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("farmer_profiles.id"), index=True)
    animal_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("animals.id"))
    record_date: Mapped[date] = mapped_column(Date)
    version: Mapped[str] = mapped_column(String(60))
    snapshot: Mapped[dict] = mapped_column(JSON)
