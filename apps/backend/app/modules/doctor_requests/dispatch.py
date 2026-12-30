"""Routing and responses share a lock on the parent request."""
from datetime import datetime, timezone
from math import asin, cos, radians, sin, sqrt

from sqlalchemy import func, or_

from app.core.constants import AccountStatus, AnimalStatus, RequestStatus, UserRole
from app.core.exceptions import ConflictError, NotFoundError
from app.modules.doctor_requests.model import DoctorOffer, DoctorRequest
from app.modules.animals.model import Animal
from app.modules.doctors.model import DoctorProfile
from app.modules.users.model import User
from app.modules.doctors.repository import list_approved_active_doctors


def located(place):
    return place.latitude is not None and place.longitude is not None


def distance(a, b):
    lat1, lat2 = radians(a.latitude), radians(b.latitude)
    delta = radians(b.longitude - a.longitude)
    h = sin((lat2 - lat1) / 2)**2 + cos(lat1) * cos(lat2) * sin(delta / 2)**2
    return 12742 * asin(sqrt(min(h, 1)))


def route(db, request):
    """Caller holds the request lock or is creating this request."""
    farm = request.animal.pan.farm
    attempted = {row.doctor_id for row in db.query(DoctorOffer.doctor_id).filter_by(request_id=request.id)}
    candidates = []
    for doctor, _ in list_approved_active_doctors(db):
        if doctor.id in attempted:
            continue
        km = distance(farm, doctor) if located(farm) and located(doctor) else None
        if request.selection_mode == "AUTO":
            if km is None:
                continue
        elif doctor.id != request.doctor_id:
            continue
        candidates.append((km, doctor.id))
    if not candidates or request.animal.status != AnimalStatus.ACTIVE:
        request.status = RequestStatus.UNAVAILABLE
    else:
        km, doctor_id = min(candidates)
        db.add(DoctorOffer(request_id=request.id, doctor_id=doctor_id, distance_km=km,
                           offered_at=datetime.now(timezone.utc), outcome="PENDING"))
    db.flush()


def advance(db, request, offer, outcome):
    request.updated_at = offer.responded_at = datetime.now(timezone.utc)
    offer.outcome = outcome
    db.flush()
    if request.selection_mode == "AUTO":
        route(db, request)
    elif outcome == "REJECTED":
        request.status = RequestStatus.REJECTED
        request.rejected_at = offer.responded_at
    else:
        request.status = RequestStatus.UNAVAILABLE


def reconcile(db):
    # Only lock orphaned or ineligible offers. Recheck under lock in case
    # a response already advanced the same request.
    rows = db.query(DoctorRequest, DoctorOffer).join(Animal, Animal.id == DoctorRequest.animal_id).outerjoin(
        DoctorOffer, (DoctorOffer.request_id == DoctorRequest.id) & (DoctorOffer.outcome == "PENDING")
    ).outerjoin(DoctorProfile, DoctorProfile.id == DoctorOffer.doctor_id).outerjoin(
        User, User.id == DoctorProfile.user_id
    ).filter(DoctorRequest.status == RequestStatus.PENDING, or_(
        DoctorOffer.doctor_id.is_(None), Animal.status != AnimalStatus.ACTIVE,
        DoctorProfile.is_available.is_(False), User.is_verified.is_(False),
        User.role != UserRole.DOCTOR, User.status != AccountStatus.ACTIVE,
        (DoctorRequest.selection_mode == "AUTO") & DoctorProfile.latitude.is_(None),
        (DoctorRequest.selection_mode == "AUTO") & DoctorProfile.longitude.is_(None),
    )).order_by(DoctorRequest.id).with_for_update(of=DoctorRequest).all()
    changed = False
    for request, offer in rows:
        if request.status != RequestStatus.PENDING:
            continue
        current = db.query(DoctorOffer).filter_by(request_id=request.id, outcome="PENDING").first()
        if current is not offer:
            continue
        if offer:
            advance(db, request, offer, "INELIGIBLE")
        else:
            route(db, request)
        changed = True
    if changed:
        db.commit()


def respond(db, request_id, doctor_id, decision):
    request = db.query(DoctorRequest).filter_by(id=request_id).with_for_update().first()
    offer = db.get(DoctorOffer, (request_id, doctor_id))
    if not request or not offer:
        raise NotFoundError("Offer not found.")
    if offer.outcome != "PENDING" or request.status != RequestStatus.PENDING:
        raise ConflictError("This offer is no longer open. Refresh your requests.")
    # Hold eligibility through the decision, including concurrent availability edits.
    doctor = db.query(DoctorProfile).join(User, User.id == DoctorProfile.user_id).filter(
        DoctorProfile.id == doctor_id, DoctorProfile.is_available.is_(True),
        User.role == UserRole.DOCTOR, User.status == AccountStatus.ACTIVE, User.is_verified.is_(True)
    ).populate_existing().with_for_update().first()
    if (not doctor or request.animal.status != AnimalStatus.ACTIVE or
            (request.selection_mode == "AUTO" and not located(doctor))):
        advance(db, request, offer, "INELIGIBLE")
        db.commit()
        raise ConflictError("This offer is no longer available.")
    now = datetime.now(timezone.utc)
    offer.opened_at = offer.opened_at or now
    if decision == "ACCEPTED":
        request.status = RequestStatus.ACCEPTED
        request.doctor_id = doctor_id
        request.accepted_at = offer.responded_at = now
        offer.outcome = decision
    elif decision == "REJECTED":
        advance(db, request, offer, decision)
    db.commit()
    return {"id": request_id, "status": offer.outcome, "opened_at": offer.opened_at}


def monitor(db):
    rows = db.query(DoctorRequest, func.count(DoctorOffer.doctor_id)).outerjoin(
        DoctorOffer, DoctorOffer.request_id == DoctorRequest.id
    ).group_by(DoctorRequest.id).order_by(DoctorRequest.requested_at.desc())
    return {"items": [dict(id=r.id, status=r.status, requested_at=r.requested_at,
                           updated_at=r.updated_at, attempt_count=count) for r, count in rows]}
