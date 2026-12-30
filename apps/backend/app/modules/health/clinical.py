from datetime import date, datetime, timezone

from fastapi import HTTPException
from fastapi.encoders import jsonable_encoder
from sqlalchemy.orm import object_session

from app.core.constants import AnimalStatus, RequestStatus
from app.core.exceptions import ForbiddenError, ConflictError
from app.modules.animals.model import Animal
from app.modules.doctor_requests.model import DoctorRequest
from app.modules.mastitis.model import MastitisRecord, MastitisCaseHistory


def require(condition, message):
    if not condition:
        raise HTTPException(422, message)


def active(db, animal_id):
    status = db.query(Animal.status).filter_by(id=animal_id).with_for_update().scalar()
    if status != AnimalStatus.ACTIVE:
        raise ConflictError("Retired animals are read-only.")


def accepted(db, animal_id, doctor_id, request_id=None):
    query = db.query(DoctorRequest.id).filter_by(
        animal_id=animal_id, doctor_id=doctor_id, status=RequestStatus.ACCEPTED
    )
    return query.filter_by(id=request_id) if request_id else query


def details(record, doctor_id=None):
    db = object_session(record)
    editable = record.animal.status == AnimalStatus.ACTIVE and record.doctor_id == doctor_id
    if editable and doctor_id:
        editable = accepted(db, record.animal_id, doctor_id, record.request_id).count() == 1
    data = dict(request_id=record.request_id, previous_id=record.previous_id,
                treatment_start_date=record.treatment_start_date, treatment_end_date=record.treatment_end_date,
                can_edit=editable, revisions=record.revisions or [])
    if isinstance(record, MastitisRecord):
        data.update(observed_date=record.observed_date, recurrence=bool(record.recurrence))
        if record.doctor_id:
            rows = db.query(MastitisCaseHistory).filter_by(case_id=record.id).order_by(
                MastitisCaseHistory.changed_at).all()
            data["revisions"] = [dict(**row.snapshot, changed_at=row.changed_at) for row in rows]
    else:
        data.update(vaccination_date=record.vaccination_date, vaccination_completed=record.vaccination_completed)
    return data


def prepare(db, model, animal_id, data, doctor_id=None, record=None):
    active(db, animal_id)
    if record:
        db.refresh(record, with_for_update=True)
        if record.doctor_id != doctor_id:
            raise ForbiddenError("Only the author can edit this record.")
    if doctor_id:
        requests = accepted(db, animal_id, doctor_id, record.request_id if record else data.get("request_id"))
        matches = requests.with_for_update().all()
        if len(matches) != 1:
            raise ForbiddenError("Choose one accepted request for this animal.")
        data["request_id"] = matches[0].id
    elif data.get("request_id"):
        raise ForbiddenError("Only Doctors can attach an accepted request.")

    def value(key):
        return data.get(key, getattr(record, key, None))

    previous = db.get(model, value("previous_id")) if value("previous_id") else None
    if value("previous_id"):
        require(previous and previous.animal_id == animal_id, "Select a previous entry for this animal.")
        if doctor_id and model is MastitisRecord:
            require(previous.doctor_id in (None, doctor_id), "Select an accessible case.")
    start, end = value("treatment_start_date"), value("treatment_end_date")
    require(not end or (start and end >= start), "Treatment end requires an earlier or same-day start.")
    today = date.today()
    for key in ("visit_date", "observed_date", "test_date", "recovery_date",
                "treatment_start_date", "treatment_end_date"):
        if data.get(key):
            require(data[key] <= today, key.replace("_", " ").capitalize() + " cannot be in the future.")
    if model is MastitisRecord:
        if not doctor_id:
            restricted = ("treatment", "medicine", "dose", "severity", "diagnosis", "doctor_notes",
                          "recovery_date", "treatment_start_date", "treatment_end_date")
            if any(k in data and data[k] != getattr(record, k, None) for k in restricted) or (
                "status" in data and data["status"] != getattr(record, "status", "PENDING")
            ):
                raise ForbiddenError("Only Doctors can record clinical findings, treatment or recovery.")
        when = value("observed_date") or value("test_date")
        require(when, "Enter an observation or actual test date.")
        if not doctor_id and not record:
            require((value("symptoms") or "").strip() or value("affected_quarter") or value("test_date"),
                    "Enter an observation or record an actual test.")
        if previous and not record:
            require(when >= (previous.observed_date or previous.test_date),
                    "The entry cannot precede the linked case.")
        if data.get("affected_quarter") and data["affected_quarter"] != getattr(record, "affected_quarter", None):
            require(data["affected_quarter"] in {"LF", "RF", "LR", "RR"}, "Select LF, RF, LR or RR.")
        if not record or any(k in data and data[k] != getattr(record, k) for k in ("test_date","test_name","result")):
            test = (value("test_date"), (value("test_name") or "").strip(), (value("result") or "").strip())
            require(not any(test) or all(test), "Record the actual test date, name and result together.")
        require(value("status"), "Select a case status.")
        recovery = value("recovery_date")
        if doctor_id:
            require((value("status") == "RECOVERED") == bool(recovery),
                    "Select Recovered and enter its date together.")
            require(not recovery or recovery >= when, "Recovery cannot precede the case date.")
        if value("recurrence"):
            require(previous and previous.recovery_date and previous.status == "RECOVERED"
                    and when >= previous.recovery_date, "Link recurrence to a previously recovered case.")
        if record:
            for child in db.query(model).filter_by(previous_id=record.id, recurrence=True):
                require(recovery and recovery <= (child.observed_date or child.test_date),
                        "Keep recovery before the linked recurrence.")
    else:
        require(value("visit_date"), "Enter a visit date.")
        if value("vaccination_completed"):
            require(value("vaccination_date") and value("vaccination_date") <= today,
                    "Completion needs an actual vaccination date.")
    if record and not (doctor_id and model is MastitisRecord):
        snapshot = {c.name: getattr(record, c.name) for c in model.__table__.columns if c.name != "revisions"}
        snapshot["changed_at"] = datetime.now(timezone.utc)
        record.revisions = [*(record.revisions or []), jsonable_encoder(snapshot)]
