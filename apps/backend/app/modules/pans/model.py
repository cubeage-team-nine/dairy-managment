import uuid

from sqlalchemy import Boolean, false, func, ForeignKey, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Pan(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "pans"

    farm_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("farms.id"), nullable=False)
    archived: Mapped[bool] = mapped_column(Boolean, server_default=false())
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    pen_number: Mapped[str | None] = mapped_column(String(100))
    pen_type: Mapped[str | None] = mapped_column(String(100))
    max_animal_capacity: Mapped[int | None] = mapped_column(Integer)
    location: Mapped[str | None] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)

    farm: Mapped["Farm"] = relationship(back_populates="pans")
    animals: Mapped[list["Animal"]] = relationship(back_populates="pan")

    @property
    def active_count(self):
        from sqlalchemy.orm import object_session
        from app.modules.pans.repository import count_active_animals
        return count_active_animals(object_session(self), self.id)

    __table_args__ = (
        Index("ix_pans_farm_id", "farm_id"),
        Index("uq_pan_name_per_farm", farm_id, func.lower(func.btrim(name)), unique=True),
    )
