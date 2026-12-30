from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from app.common.dependencies import get_db
from app.core.constants import UserRole, AnimalStatus
from app.core.exceptions import ConflictError, NotFoundError
from app.modules.animals.model import Animal, AnimalLifecycleHistory
from app.modules.animals.repository import get_animal_by_id_and_farmer
from app.modules.auth.dependencies import require_roles
from app.modules.finance.service import _get_farmer
from app.modules.marketplace.model import Listing, Product, Enquiry

router = APIRouter(prefix="/marketplace", tags=["Marketplace"])
farmer = Depends(require_roles(UserRole.FARMER))
admin = Depends(require_roles(UserRole.ADMIN))
member = Depends(require_roles(UserRole.FARMER, UserRole.ADMIN))
session = Depends(get_db)


class Form(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Offer(Form):
    animal_id: UUID
    asking_price: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    capacity: Decimal | None = Field(None, ge=0, max_digits=8, decimal_places=2)
    lactation: int | None = Field(None, ge=0, le=2147483647)


class Sale(Form):
    sale_amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    sale_date: date


class Catalogue(Form):
    name: str = Field(min_length=1, max_length=150)
    category: Literal["Equipment", "Veterinary medicines", "Mineral mixture", "Cattle feed"]
    description: str | None = Field(None, max_length=2000)
    active: bool = True


class Message(Form):
    message: str = Field(min_length=1, max_length=1000)


def locked(db, model, key, **filters):
    row = db.query(model).filter_by(id=key, **filters).with_for_update().first()
    if row is None:
        raise NotFoundError("Item not found.")
    return row


@router.get("")
def browse(db=session, user=member):
    managing = user.role == UserRole.ADMIN
    owner = None if managing else _get_farmer(db, user.id).id
    listings = []
    for row, animal in db.query(Listing, Animal).join(Animal, Animal.id == Listing.animal_id).order_by(Listing.created_at.desc()):
        mine = row.seller_id == owner
        available = animal.status == AnimalStatus.ACTIVE
        if not (mine or managing or (available and row.status == "APPROVED")):
            continue
        item = dict(id=row.id, mine=mine, species=animal.animal_type, breed=animal.breed,
                    village=animal.pan.farm.village, asking_price=row.asking_price,
                    capacity=row.capacity, lactation=row.lactation, status=row.status)
        if mine or managing:
            item.update(tag=animal.tag_number, available=available)
        if mine:
            item.update(animal_id=row.animal_id, sale_amount=row.sale_amount, sale_date=row.sale_date)
        listings.append(item)
    products = [dict(id=r.id, name=r.name, description=r.description, category=r.category, active=r.active)
                for r in db.query(Product).order_by(Product.name) if managing or r.active]
    messages = db.query(Enquiry)
    if managing:
        messages = messages.filter(Enquiry.product_id.isnot(None))
    else:
        own = db.query(Listing.id).filter_by(seller_id=owner)
        messages = messages.filter((Enquiry.farmer_id == owner) | Enquiry.listing_id.in_(own))
    return dict(listings=listings, products=products, enquiries=[
        dict(id=m.id, target=m.product_id or m.listing_id, message=m.message, sent=m.farmer_id == owner,
             created_at=m.created_at) for m in messages.order_by(Enquiry.created_at.desc())
    ])


@router.post("/listings", status_code=201)
def create(data: Offer, db=session, user=farmer):
    owner = _get_farmer(db, user.id).id
    animal = get_animal_by_id_and_farmer(db, data.animal_id, owner)
    if not animal:
        raise NotFoundError("Animal not found.")
    db.refresh(animal, with_for_update=True)
    if animal.status != AnimalStatus.ACTIVE or animal.animal_type not in ("COW", "BUFFALO"):
        raise ConflictError("Choose an active cow or buffalo.")
    if db.query(Listing).filter_by(animal_id=animal.id).filter(Listing.status.in_(["PENDING","APPROVED","SOLD"])).first():
        raise ConflictError("This animal already has a listing.")
    row = Listing(seller_id=owner, **data.model_dump())
    db.add(row)
    db.commit()
    return dict(id=row.id, status=row.status)


@router.patch("/listings/{key}/review")
def review(key: UUID, decision: Literal["APPROVED","REJECTED"], db=session, user=admin):
    row = locked(db, Listing, key)
    if row.status != "PENDING" or locked(db, Animal, row.animal_id).status != AnimalStatus.ACTIVE:
        raise ConflictError("This listing is no longer pending for an active animal.")
    row.status, row.reviewed_by = decision, user.id
    db.commit()
    return dict(status=row.status)


@router.patch("/listings/{key}/withdraw")
def withdraw(key: UUID, db=session, user=farmer):
    row = locked(db, Listing, key, seller_id=_get_farmer(db, user.id).id)
    if row.status not in ("PENDING", "APPROVED"):
        raise ConflictError("Only open listings can be withdrawn.")
    row.status = "WITHDRAWN"
    db.commit()
    return dict(status=row.status)


@router.post("/listings/{key}/sale")
def sell(key: UUID, data: Sale, db=session, user=farmer):
    owner = _get_farmer(db, user.id).id
    row = locked(db, Listing, key, seller_id=owner)
    if row.status == "SOLD" and (row.sale_date, row.sale_amount) == (data.sale_date, data.sale_amount):
        return dict(id=row.id, status=row.status)
    animal = locked(db, Animal, row.animal_id)
    if row.status != "APPROVED" or animal.status != AnimalStatus.ACTIVE or animal.pan.farm.farmer_id != owner:
        raise ConflictError("Only an approved listing for your active animal can be sold.")
    if data.sale_date > date.today() or (animal.date_of_birth and data.sale_date < animal.date_of_birth):
        raise HTTPException(422, "Enter a valid actual sale date.")
    row.status, row.sale_date, row.sale_amount = "SOLD", data.sale_date, data.sale_amount
    row.pan_id, row.farm_id = animal.pan_id, animal.pan.farm_id
    db.add(AnimalLifecycleHistory(animal_id=animal.id, previous_status=animal.status,
            new_status=AnimalStatus.SOLD, changed_at=datetime.now(timezone.utc),
            created_by=user.id, reason=f"Marketplace sale {row.id} on {data.sale_date}"))
    animal.status = AnimalStatus.SOLD
    db.commit()
    return dict(id=row.id, status=row.status)


@router.post("/products", status_code=201)
def create_product(data: Catalogue, db=session, user=admin):
    product = Product(**data.model_dump())
    db.add(product)
    db.commit()
    return dict(id=product.id)


@router.put("/products/{key}")
def edit_product(key: UUID, data: Catalogue, db=session, user=admin):
    product = locked(db, Product, key)
    for name, value in data.model_dump().items():
        setattr(product, name, value)
    db.commit()
    return dict(id=product.id)


@router.post("/{kind}/{key}/enquiries", status_code=201)
def enquire(kind: Literal["listings","products"], key: UUID, data: Message, db=session, user=farmer):
    owner = _get_farmer(db, user.id).id
    message = Enquiry(farmer_id=owner, message=data.message)
    if kind == "listings":
        row = locked(db, Listing, key, status="APPROVED")
        if row.seller_id == owner or locked(db, Animal, row.animal_id).status != AnimalStatus.ACTIVE:
            raise ConflictError("Select another Farmer's available animal.")
        message.listing_id = key
    else:
        message.product_id = locked(db, Product, key, active=True).id
    db.add(message)
    db.commit()
    return dict(id=message.id)
