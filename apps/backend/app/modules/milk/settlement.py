from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from uuid import UUID, uuid5

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.common.dependencies import get_db
from app.core.constants import UserRole
from app.core.exceptions import ConflictError, NotFoundError
from app.modules.auth.dependencies import require_roles
from app.modules.animals.model import Animal
from app.modules.farms.model import Farm
from app.modules.farmers.model import FarmerProfile
from app.modules.users.model import User
from app.modules.milk.model import MilkRecord, MilkSupply, MilkReceipt
from app.modules.milk_centers.model import MilkCenter

router = APIRouter()
farmer = Depends(require_roles(UserRole.FARMER))


class Submission(BaseModel):
    model_config = ConfigDict(extra="forbid")
    submission_id: UUID


class Supply(Submission):
    record_id: UUID
    center_id: UUID
    supply_date: date
    litres: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    rate: Decimal = Field(ge=0, max_digits=10, decimal_places=2)


class Receipt(Submission):
    supply_id: UUID
    payment_date: date
    amount: Decimal = Field(gt=0, max_digits=18, decimal_places=2)


def sales(db, farmer_id=None):
    query = (db.query(MilkSupply, MilkCenter.name, Farm.name, User.full_name, Animal.tag_number)
             .join(MilkCenter, MilkCenter.id == MilkSupply.center_id)
             .join(MilkRecord, MilkRecord.id == MilkSupply.record_id)
             .join(Farm, Farm.id == MilkRecord.farm_id)
             .join(FarmerProfile, FarmerProfile.id == Farm.farmer_id)
             .join(User, User.id == FarmerProfile.user_id)
             .outerjoin(Animal, Animal.id == MilkRecord.animal_id))
    if farmer_id is not None:
        query = query.filter(Farm.farmer_id == farmer_id)
    return query.order_by(MilkSupply.supply_date.desc(), MilkSupply.id)


def sale_item(row):
    sale, center, farm, owner, tag = row
    paid = sum((r.amount for r in sale.receipts), Decimal(0))
    return dict(id=sale.id, record_id=sale.record_id, center_id=sale.center_id,
                customer_name=center, farm_name=farm, farmer_name=owner, animal_tag=tag,
                record_date=sale.supply_date, total_quantity=sale.litres, milk_rate=sale.rate,
                milk_value=sale.amount, paid=paid, outstanding=sale.amount-paid,
                payments=[dict(id=r.id, date=r.payment_date, amount=r.amount) for r in sale.receipts])


@router.get("/ledger")
def ledger(db: Session = Depends(get_db), user=Depends(require_roles(UserRole.FARMER, UserRole.ADMIN))):
    owner = None if user.role == UserRole.ADMIN else user.farmer_profile.id
    centers = db.query(MilkCenter).filter(MilkCenter.is_active.is_(True)).order_by(MilkCenter.name)
    return {"items": [sale_item(row) for row in sales(db, owner)],
            "centers": [dict(id=c.id, name=c.name, code=c.code) for c in centers]}


@router.get("/previous-rate")
def previous_rate(farm_id: UUID, record_date: date, db: Session = Depends(get_db), user=farmer):
    if record_date == date.min:
        return {"rate": None}
    rate = db.scalar(select(MilkRecord.milk_rate).join(Farm, Farm.id == MilkRecord.farm_id).where(
        Farm.id == farm_id, Farm.farmer_id == user.farmer_profile.id,
        MilkRecord.record_date == record_date - timedelta(days=1),
        MilkRecord.milk_rate.is_not(None), MilkRecord.milk_session.is_(None)
    ).order_by(MilkRecord.created_at.desc(), MilkRecord.id.desc()).limit(1))
    return {"rate": rate}


def replay(db, model, key, values):
    prior = db.get(model, key)
    if prior and any(getattr(prior, field) != value for field, value in values.items()):
        raise ConflictError("This submission has already been saved with different details.")
    return prior is not None


def post(db, entry):
    key = entry.id
    db.add(entry)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Refresh and verify the existing transaction before retrying.") from exc
    return {"id": key}


@router.post("/supplies", status_code=201)
def supply(data: Supply, db: Session = Depends(get_db), user=farmer):
    record = (db.query(MilkRecord).join(Farm, Farm.id == MilkRecord.farm_id)
              .filter(Farm.farmer_id == user.farmer_profile.id, MilkRecord.id == data.record_id,
                      MilkRecord.milk_session.is_(None)).with_for_update(of=MilkRecord).first())
    if not record:
        raise NotFoundError("Production record not found.")
    key = uuid5(user.id, f"supply:{data.submission_id}")
    values = data.model_dump(exclude={"submission_id"})
    if replay(db, MilkSupply, key, values):
        return {"id": key}
    center = db.get(MilkCenter, data.center_id, with_for_update=True)
    if not center or not center.is_active:
        raise ConflictError("Choose an active milk center.")
    if data.supply_date < record.record_date:
        raise ConflictError("Supply date cannot precede production.")
    used = db.scalar(select(func.sum(MilkSupply.litres)).where(MilkSupply.record_id == record.id)) or 0
    if used + data.litres > (record.total_quantity or 0):
        raise ConflictError("Supply exceeds the remaining production.")
    amount = (data.litres * data.rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return post(db, MilkSupply(id=key, amount=amount, **values))


@router.post("/receipts", status_code=201)
def receipt(data: Receipt, db: Session = Depends(get_db), user=farmer):
    sale = (db.query(MilkSupply).join(MilkRecord, MilkRecord.id == MilkSupply.record_id)
            .join(Farm, Farm.id == MilkRecord.farm_id)
            .filter(Farm.farmer_id == user.farmer_profile.id, MilkSupply.id == data.supply_id)
            .with_for_update(of=MilkSupply).first())
    if not sale:
        raise NotFoundError("Supply not found.")
    key = uuid5(user.id, f"receipt:{data.submission_id}")
    values = data.model_dump(exclude={"submission_id"})
    if replay(db, MilkReceipt, key, values):
        return {"id": key}
    if data.payment_date < sale.supply_date:
        raise ConflictError("Payment date cannot precede supply.")
    if sum(r.amount for r in sale.receipts) + data.amount > sale.amount:
        raise ConflictError("Payment exceeds the outstanding balance.")
    return post(db, MilkReceipt(id=key, **values))
