# Business logic for the Animals module
import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.constants import AnimalStatus
from app.core.exceptions import ConflictError, NotFoundError
from app.modules.animals import repository
from app.modules.animals.model import Animal, AnimalPanHistory
from app.modules.dashboard.repository import get_farmer_profile
from app.modules.pans.model import Pan
from app.modules.finance.model import FarmExpense
from app.modules.pans.repository import count_active_animals, get_pan_by_id_and_farmer


def _get_farmer(db: Session, user_id: uuid.UUID):
    farmer = get_farmer_profile(db, user_id)
    if farmer is None:
        raise NotFoundError("Farmer profile not found.")
    return farmer


def get_farmer_animals(
    db: Session,
    user_id: uuid.UUID,
    pan_id: uuid.UUID | None = None,
):
    farmer = _get_farmer(db, user_id)

    if pan_id is not None and get_pan_by_id_and_farmer(
        db=db,
        pan_id=pan_id,
        farmer_id=farmer.id,
    ) is None:
        raise NotFoundError("Pan not found.")

    return {
        "items": repository.get_animals_by_farmer(
            db=db,
            farmer_id=farmer.id,
            pan_id=pan_id,
        )
    }


CATEGORIES = {
    "COW": {"FEMALE_CALF", "HEIFER", "MILKING_COW", "DRY_COW"},
    "BUFFALO": {"FEMALE_CALF", "PADI", "MILKING_BUFFALO", "DRY_BUFFALO"},
}


def validate_category(data, animal=None):
    species = data.get("animal_type", getattr(animal, "animal_type", "")).upper()
    gender = data.get("gender", getattr(animal, "gender", None))
    category = data.get("category", getattr(animal, "category", None))
    if species not in CATEGORIES:
        if category:
            raise ConflictError("This category requires cow or buffalo.")
        return
    if animal and not category and not animal.category and species == animal.animal_type.upper():
        return  # Preserve legacy unclassified records without inventing a category.
    valid = {"MALE_CALF"} if gender == "MALE" else CATEGORIES[species]
    if category not in valid:
        raise ConflictError("Choose a category matching the species and gender.")


def transfer_animal(db, user_id, animal_id, data):
    farmer = _get_farmer(db, user_id)
    animal = get_farmer_animal(db, user_id, animal_id)
    db.refresh(animal, with_for_update=True)
    if animal.status != AnimalStatus.ACTIVE:
        raise ConflictError("Only active animals can move.")
    if data.from_pan_id != animal.pan_id or data.to_pan_id == animal.pan_id:
        raise ConflictError("Check the current pen and choose a different destination.")
    destination = get_pan_by_id_and_farmer(db, data.to_pan_id, farmer.id)
    if destination is None:
        raise NotFoundError("Destination pen not found.")
    check_capacity(db, destination, animal.status)
    db.add(AnimalPanHistory(
        animal_id=animal.id, from_pan_id=animal.pan_id, to_pan_id=destination.id,
        moved_at=datetime.now(timezone.utc), reason=data.reason or None,
    ))
    animal.pan_id = destination.id
    db.commit()
    db.refresh(animal)
    return animal


def check_capacity(db, pan, status):
    # Hold the PAN lock through the write so a waiting request sees committed occupancy.
    db.refresh(pan, with_for_update=True)
    if pan.archived:
        raise ConflictError("Archived pens cannot receive animals.")
    if status != AnimalStatus.ACTIVE:
        return
    from app.modules.subscriptions.service import check_animal_limit
    check_animal_limit(db, pan)
    if (
        pan.max_animal_capacity is not None
        and count_active_animals(db, pan.id) >= pan.max_animal_capacity
    ):
        raise ConflictError("This pen has reached its maximum animal capacity.")


def create_farmer_animal(
    db: Session,
    user_id: uuid.UUID,
    animal_data: dict,
):
    farmer = _get_farmer(db, user_id)

    pan = get_pan_by_id_and_farmer(
        db=db,
        pan_id=animal_data["pan_id"],
        farmer_id=farmer.id,
    )
    if pan is None:
        raise NotFoundError("Pan not found.")
    validate_category(animal_data)
    check_capacity(db, pan, animal_data["status"])

    return repository.create_animal(
        db=db,
        animal_data=animal_data,
    )


def get_farmer_animal(db: Session, user_id: uuid.UUID, animal_id: uuid.UUID):
    farmer = _get_farmer(db, user_id)
    animal = repository.get_animal_by_id_and_farmer(
        db=db,
        animal_id=animal_id,
        farmer_id=farmer.id,
    )
    if animal is None:
        raise NotFoundError("Animal not found.")
    return animal


def animal_history(db: Session, animal: Animal):
    events = [
        dict(at=row.moved_at, source=row.from_pan_id, destination=row.to_pan_id, reason=row.reason)
        for row in animal.pan_history
    ]
    events.extend(
        dict(at=row.changed_at, previous=row.previous_status, status=row.new_status, reason=row.reason)
        for row in animal.lifecycle_history
    )
    counts = {"expenses": db.query(FarmExpense).filter_by(animal_id=animal.id, farmer_id=animal.pan.farm.farmer_id).count()}
    for key in ("milk", "feed", "health", "breeding", "mastitis"):
        model = getattr(Animal, key + "_records").property.mapper.class_
        counts[key] = db.query(model).filter(model.animal_id == animal.id).count()
    # Show actual daily production beside dated entries, without deriving a diagnosis.
    from sqlalchemy import func
    from app.modules.milk.model import MilkRecord
    daily = db.query(MilkRecord.record_date, func.sum(MilkRecord.total_quantity)).filter_by(
        animal_id=animal.id
    ).group_by(MilkRecord.record_date)
    timeline = [dict(day=day, kind="Milk", litres=total) for day, total in daily]
    for row in animal.mastitis_records:
        timeline.append(dict(day=row.observed_date or row.test_date, kind="Mastitis", id=row.id,
                             previous_id=row.previous_id, request_id=row.request_id, status=row.status))
    for row in animal.health_records:
        timeline.append(dict(day=row.visit_date, kind="Health", id=row.id, previous_id=row.previous_id,
                             request_id=row.request_id, status=row.health_status))
    return {"timeline": sorted(timeline, key=lambda item: item["day"], reverse=True),
            "events": sorted(events, key=lambda item: item["at"], reverse=True), "counts": counts}


def update_farmer_animal(
    db: Session,
    user_id: uuid.UUID,
    animal_id: uuid.UUID,
    update_data: dict,
):
    farmer = _get_farmer(db, user_id)
    animal = repository.get_animal_by_id_and_farmer(
        db=db,
        animal_id=animal_id,
        farmer_id=farmer.id,
    )
    if animal is None:
        raise NotFoundError("Animal not found.")

    db.refresh(animal, with_for_update=True)
    if animal.status != AnimalStatus.ACTIVE:
        raise ConflictError("Retired animal details are read-only.")
    validate_category(update_data, animal)
    return repository.update_animal(
        db=db,
        animal=animal,
        update_data=update_data,
        user_id=user_id,
    )


def delete_farmer_animal(db: Session, user_id: uuid.UUID, animal_id: uuid.UUID):
    farmer = _get_farmer(db, user_id)
    animal = repository.get_animal_by_id_and_farmer(
        db=db,
        animal_id=animal_id,
        farmer_id=farmer.id,
    )
    if animal is None:
        raise NotFoundError("Animal not found.")

    repository.delete_animal(db=db, animal=animal)


def get_admin_animals(db: Session):
    items = []
    for row in repository.get_admin_animals(db):
        animal = row["animal"]
        items.append(
            {
                "id": animal.id,
                "pan_id": animal.pan_id,
                "tag_number": animal.tag_number,
                "animal_type": animal.animal_type,
                "category": animal.category,
                "breed": animal.breed,
                "date_of_birth": animal.date_of_birth,
                "gender": animal.gender,
                "weight": animal.weight,
                "status": animal.status,
                "farm_id": row["farm_id"],
                "farm_name": row["farm_name"],
                "pan_name": row["pan_name"],
                "farmer_name": row["farmer_name"],
            }
        )
    return {
        "items": items
    }


def get_admin_animal_options(db: Session):
    return repository.get_admin_animal_options(db)


def create_admin_animal(db: Session, animal_data: dict):
    pan = db.get(Pan, animal_data["pan_id"])
    if pan is None:
        raise NotFoundError("Pan not found.")
    validate_category(animal_data)
    check_capacity(db, pan, animal_data["status"])
    return repository.create_animal(db=db, animal_data=animal_data)


def update_admin_animal(
    db: Session,
    user_id: uuid.UUID,
    animal_id: uuid.UUID,
    update_data: dict,
):
    animal = db.get(Animal, animal_id)
    if animal is None:
        raise NotFoundError("Animal not found.")
    db.refresh(animal, with_for_update=True)
    if animal.status != AnimalStatus.ACTIVE:
        raise ConflictError("Retired animal details are read-only.")
    validate_category(update_data, animal)
    return repository.update_animal(
        db=db,
        animal=animal,
        update_data=update_data,
        user_id=user_id,
    )


def delete_admin_animal(db: Session, animal_id: uuid.UUID):
    animal = db.get(Animal, animal_id)
    if animal is None:
        raise NotFoundError("Animal not found.")
    repository.delete_animal(db=db, animal=animal)
