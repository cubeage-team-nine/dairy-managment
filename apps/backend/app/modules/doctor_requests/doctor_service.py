from datetime import date
import uuid

from app.modules.doctor_requests.dispatch import respond, reconcile
from app.modules.doctor_requests.model import DoctorOffer
from sqlalchemy.orm import Session

from app.core.constants import RequestStatus
from app.core.exceptions import ConflictError, NotFoundError
from app.modules.animals.model import Animal
from app.modules.dashboard.repository import get_doctor_profile
from app.modules.doctor_requests.model import DoctorRequest
from app.modules.doctors.model import DoctorProfile
from app.modules.farmers.model import FarmerProfile
from app.modules.farms.model import Farm
from app.modules.health.model import HealthRecord
from app.modules.pans.model import Pan
from app.modules.users.model import User


def _doctor(db: Session, user_id: uuid.UUID) -> DoctorProfile:
    result = get_doctor_profile(db, user_id)
    if result is None:
        raise NotFoundError("Doctor profile not found.")
    return result[0]


def _request_item(request, animal, farmer, user, farm):
    return {
        "id": request.id,
        "animal_id": animal.id,
        "animal_name": animal.tag_number,
        "animal_tag": animal.tag_number,
        "animal_type": animal.animal_type,
        "breed": animal.breed,
        "animal_gender": animal.gender,
        "animal_date_of_birth": animal.date_of_birth,
        "farmer_id": farmer.id,
        "doctor_id": request.doctor_id,
        "selection_mode": request.selection_mode,
        "farmer_name": user.full_name or " ".join(filter(None, [farmer.first_name, farmer.middle_name, farmer.last_name])),
        "farmer_contact": user.mobile_number,
        "farm_name": farm.name,
        "village": farm.village or farmer.village,
        "request_description": request.request_description,
        "priority": request.priority,
        "status": request.status,
        "requested_at": request.requested_at,
        "accepted_at": request.accepted_at,
        "rejected_at": request.rejected_at,
    }


def list_doctor_requests(db: Session, user_id: uuid.UUID):
    doctor = _doctor(db, user_id)
    reconcile(db)
    rows = (
        db.query(DoctorRequest, Animal, FarmerProfile, User, Farm)
        .join(Animal, DoctorRequest.animal_id == Animal.id)
        .join(FarmerProfile, DoctorRequest.farmer_id == FarmerProfile.id)
        .join(User, FarmerProfile.user_id == User.id)
        .join(Pan, Animal.pan_id == Pan.id)
        .join(Farm, Pan.farm_id == Farm.id)
        .filter(DoctorRequest.doctor_id == doctor.id, DoctorRequest.status != RequestStatus.PENDING)
        .all()
    )
    items = [_request_item(*row) for row in rows if row[0].status in ("ACCEPTED", "COMPLETED")]
    history = db.query(DoctorOffer, DoctorRequest, Animal.animal_type).join(
        DoctorRequest, DoctorRequest.id == DoctorOffer.request_id
    ).join(Animal, Animal.id == DoctorRequest.animal_id).filter(
        DoctorOffer.doctor_id == doctor.id, DoctorOffer.outcome.in_(["PENDING", "REJECTED"])
    ).all()
    for offer, request, species in history:
        item = dict(id=request.id, status=offer.outcome, requested_at=request.requested_at,
                    opened_at=offer.opened_at, offered_at=offer.offered_at, responded_at=offer.responded_at)
        if offer.outcome == "PENDING":
            item.update(animal_type=species, priority=request.priority, request_description=request.request_description,
                        distance_km=round(offer.distance_km, 1) if offer.distance_km is not None else None)
        items.append(item)
    known = {item["id"] for item in items}
    for request, *_ in rows:
        if request.status == RequestStatus.REJECTED and request.id not in known:
            items.append(dict(id=request.id, requested_at=request.requested_at, status="REJECTED"))
    return {"items": sorted(items, key=lambda item: item["requested_at"], reverse=True)}


def update_doctor_request(
    db: Session,
    user_id: uuid.UUID,
    request_id: uuid.UUID,
    decision: str,
    notes: str | None = None,
):
    doctor = _doctor(db, user_id)
    if decision != "COMPLETED":
        return respond(db, request_id, doctor.id, decision)
    request = db.query(DoctorRequest).filter_by(id=request_id, doctor_id=doctor.id).with_for_update().first()
    if request is None:
        raise NotFoundError("Assigned health request not found.")
    if request.status != RequestStatus.ACCEPTED:
        raise ConflictError("Only accepted requests can be completed.")
    request.status = RequestStatus.COMPLETED
    if notes and notes.strip():
        db.add(HealthRecord(
            request_id=request.id,
            animal_id=request.animal_id,
            doctor_id=doctor.id,
            treatment=notes.strip(),
            doctor_recommendation=notes.strip(),
            visit_date=date.today(),
        ))
    db.commit()
    db.refresh(request)
    return {"id": request.id, "status": request.status}
