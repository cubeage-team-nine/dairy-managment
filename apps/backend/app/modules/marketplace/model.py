import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import ForeignKey, Index, Numeric, String, text
from sqlalchemy.orm import Mapped, mapped_column
from app.database.base import Base, UUIDPrimaryKeyMixin, TimestampMixin


class Listing(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "market_listings"
    animal_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("animals.id"))
    seller_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("farmer_profiles.id"))
    asking_price: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    capacity: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    lactation: Mapped[int | None]
    status: Mapped[str] = mapped_column(String(20), default="PENDING")
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    sale_date: Mapped[date | None]
    sale_amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    farm_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("farms.id"))
    pan_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("pans.id"))
    __table_args__ = (Index("uq_live_market_animal", "animal_id", unique=True,
                            postgresql_where=text("status IN ('PENDING','APPROVED','SOLD')")),)


class Product(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "market_products"
    name: Mapped[str] = mapped_column(String(150))
    category: Mapped[str] = mapped_column(String(50))
    description: Mapped[str | None]
    active: Mapped[bool] = mapped_column(default=True)


class Enquiry(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "market_enquiries"
    farmer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("farmer_profiles.id"))
    listing_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("market_listings.id"))
    product_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("market_products.id"))
    message: Mapped[str]
