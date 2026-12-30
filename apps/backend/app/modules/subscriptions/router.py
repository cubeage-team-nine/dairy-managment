import json
from hashlib import sha256
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, ValidationError
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.common.dependencies import get_db
from app.core.constants import UserRole, AnimalStatus
from app.core.exceptions import ConflictError, NotFoundError
from app.modules.auth.dependencies import require_roles
from app.modules.farmers.model import FarmerProfile
from app.modules.animals.model import Animal
from app.modules.animals.schema import AnimalCreate
from app.modules.animals.service import create_farmer_animal
from app.modules.health.schema import FarmerHealthRecordCreate
from app.modules.health.service import create_farmer_health_record
from app.modules.milk.schema import MilkRecordCreate
from app.modules.milk.service import create_farmer_milk_record
from .model import OfflineReceipt
from .service import active_pans

router = APIRouter(tags=["Account access"])
admin = Depends(require_roles(UserRole.ADMIN))
farmer = Depends(require_roles(UserRole.FARMER))


class Plan(BaseModel):
    plan: Literal["FREE", "UNLIMITED"]


@router.get("/admin/plans")
def plans(db: Session = Depends(get_db), user=admin):
    return [{"id": p.id, "name": p.user.full_name or p.first_name,
             "mobile": p.user.mobile_number, "plan": p.plan}
            for p in db.query(FarmerProfile).order_by(FarmerProfile.first_name, FarmerProfile.id)]


@router.put("/admin/plans/{profile_id}")
def set_plan(profile_id: UUID, body: Plan, db: Session = Depends(get_db), user=admin):
    profile = db.get(FarmerProfile, profile_id, with_for_update=True)
    if not profile:
        raise NotFoundError("Farmer not found.")
    profile.plan = body.plan
    db.commit()
    return body


@router.get("/farmer/access")
def access(db: Session = Depends(get_db), user=farmer):
    profile = db.query(FarmerProfile).filter_by(user_id=user.id).one_or_none()
    if not profile:
        raise NotFoundError("Farmer not found.")
    pans = active_pans(db, profile).all()
    return {"user_id": user.id, "plan": profile.plan,
            "pans": [{"id": p.id, "farm_id": p.farm_id, "name": p.farm.name + " / " + p.name}
                     for p in pans],
            "animals": [{"id": a.id, "pan_id": a.pan_id, "tag": a.tag_number,
                         "milking": a.gender == "FEMALE" and a.category in ("MILKING_COW", "MILKING_BUFFALO")}
                        for a in db.query(Animal).filter(Animal.pan_id.in_([p.id for p in pans]),
                                                         Animal.status == AnimalStatus.ACTIVE)]}


class Entry(BaseModel):
    model_config = ConfigDict(extra="forbid")
    user_id: UUID
    operation_id: UUID
    kind: Literal["animal", "health", "milk"]
    data: dict


@router.post("/farmer/sync")
def sync(entry: Entry, db: Session = Depends(get_db), user=farmer):
    if entry.user_id != user.id:
        raise HTTPException(403, "Account mismatch.")
    model = {"animal": AnimalCreate, "health": FarmerHealthRecordCreate,
             "milk": MilkRecordCreate}[entry.kind]
    if entry.kind == "milk":
        entry.data["submission_id"] = entry.operation_id
    try:
        data = model.model_validate(entry.data).model_dump()
    except ValidationError as error:
        raise HTTPException(422, error.errors()[0]["msg"]) from error

    # Reserve within the domain write transaction. Concurrent retries wait for
    # commit or rollback. Only a digest is needed for detecting changed retries.
    digest = sha256(json.dumps([entry.kind, data], sort_keys=True, default=str).encode()).hexdigest()
    result = db.execute(insert(OfflineReceipt).values(user_id=user.id,
        operation_id=entry.operation_id, fingerprint=digest).on_conflict_do_nothing()
        .returning(OfflineReceipt.operation_id)).scalar()
    if result is None:
        if db.get(OfflineReceipt, (user.id, entry.operation_id)).fingerprint != digest:
            raise ConflictError("Submission already used for another entry.")
        return {"synced": True}

    if entry.kind == "animal":
        create_farmer_animal(db, user.id, data)
    elif entry.kind == "health":
        create_farmer_health_record(db, user.id, data.pop("animal_id"), data)
    else:
        create_farmer_milk_record(db, user.id, data)
    db.commit()
    return {"synced": True}
