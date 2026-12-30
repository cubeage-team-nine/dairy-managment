import uuid
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy.orm import Session

from app.core.exceptions import AppError, ConflictError, NotFoundError
from app.modules.dashboard.repository import get_farmer_profile
from app.modules.farms import repository as farms_repository
from app.modules.milk import repository
from app.modules.milk.model import MilkSupply
from app.modules.animals.model import Animal
from app.core.constants import AnimalStatus, Gender


def require_producer(db, animal_id, farm_id):
    if animal_id is None:
        raise ConflictError("Select a milking cow or buffalo.")
    animal = db.get(Animal, animal_id, with_for_update=True, populate_existing=True)
    if animal is None or animal.pan.farm_id != farm_id:
        raise NotFoundError("Animal not found in this farm.")
    categories = {"COW": "MILKING_COW", "BUFFALO": "MILKING_BUFFALO"}
    if (animal.status != AnimalStatus.ACTIVE or animal.gender != Gender.FEMALE
            or animal.animal_type.upper() not in categories
            or animal.category != categories[animal.animal_type.upper()]):
        raise ConflictError("Select an active milking cow or milking buffalo.")



def _get_farmer(db: Session, user_id: uuid.UUID):
    farmer = get_farmer_profile(db, user_id)
    if farmer is None:
        raise NotFoundError("Farmer profile not found.")
    return farmer


def _set_calculated_totals(record_data: dict, existing=None):
    morning = record_data.get(
        "morning_quantity",
        existing.morning_quantity if existing is not None else None,
    )
    evening = record_data.get(
        "evening_quantity",
        existing.evening_quantity if existing is not None else None,
    )
    total = None
    if morning is not None or evening is not None:
        morning_value = Decimal(str(morning or 0)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        evening_value = Decimal(str(evening or 0)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        total = morning_value + evening_value
    if total is None:
        raise AppError("Enter a morning or evening quantity. Zero is allowed.")
    if total > Decimal("99999999.99"):
        raise AppError("Combined quantity exceeds the supported range.")
    record_data["total_quantity"] = total

    rate = record_data.get(
        "milk_rate",
        existing.milk_rate if existing is not None else None,
    )
    if "milk_rate" in record_data and rate is not None:
        rate = Decimal(str(rate)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        record_data["milk_rate"] = rate
    if total is not None and rate is not None:
        record_data["milk_value"] = (total * Decimal(str(rate))).quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP,
        )
        if record_data["milk_value"] > Decimal("9999999999.99"):
            raise AppError("Milk value exceeds the supported range.")
    else:
        record_data["milk_value"] = None


def get_farmer_milk_records(
    db: Session,
    user_id: uuid.UUID,
    farm_id: uuid.UUID | None = None,
    animal_id: uuid.UUID | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
):
    farmer = _get_farmer(db, user_id)

    if farm_id is not None and farms_repository.get_farm_by_id_and_farmer(
        db=db,
        farm_id=farm_id,
        farmer_id=farmer.id,
    ) is None:
        raise NotFoundError("Farm not found.")

    return {
        "items": repository.get_milk_records_by_farmer(
            db=db,
            farmer_id=farmer.id,
            farm_id=farm_id,
            animal_id=animal_id,
            from_date=from_date,
            to_date=to_date,
        )
    }


def create_farmer_milk_record(
    db: Session,
    user_id: uuid.UUID,
    record_data: dict,
):
    if record_data.get("milk_session") is not None:
        raise ConflictError("Record a supply against production for milk income.")
    farmer = _get_farmer(db, user_id)
    farm = farms_repository.get_farm_by_id_and_farmer(
        db=db,
        farm_id=record_data["farm_id"],
        farmer_id=farmer.id,
    )
    if farm is None:
        raise NotFoundError("Farm not found.")

    # A retry may arrive after the animal has moved to another farm.
    if record_data.get("submission_id"):
        prior_id = uuid.uuid5(user_id, f"milk:{record_data['submission_id']}")
        prior = repository.get_milk_record_by_id_and_farmer(db, prior_id, farmer.id)
        if prior is not None:
            retry = dict(record_data)
            retry.pop("submission_id")
            _set_calculated_totals(retry)
            if _matches_submission(prior, retry):
                return prior
            raise ConflictError("This submission already exists with different details.")

    animal_id = record_data.get("animal_id")
    require_producer(db, animal_id, farm.id)

    _set_calculated_totals(record_data)
    submission_id = record_data.pop("submission_id", None)
    if submission_id is None:
        # Manual finance entries use a separate creation flow.
        return repository.create_milk_record(db=db, record_data=record_data)

    record_id = uuid.uuid5(user_id, f"milk:{submission_id}")
    record = repository.insert_submission(db, {**record_data, "id": record_id})
    if record is not None:
        return record

    existing = repository.get_milk_record_by_id_and_farmer(db, record_id, farmer.id)
    if existing is None or not _matches_submission(existing, record_data):
        raise ConflictError(
            "This submission was already saved with different details. "
            "Check the existing record before adding a new entry."
        )
    return existing


def _matches_submission(record, data: dict) -> bool:
    for field, value in data.items():
        # Compare inputs at the same precision as the stored NUMERIC columns.
        if isinstance(value, float):
            value = Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if getattr(record, field) != value:
            return False
    return True


def _get_owned_record(db: Session, user_id: uuid.UUID, record_id: uuid.UUID):
    farmer = _get_farmer(db, user_id)
    record = repository.get_milk_record_by_id_and_farmer(
        db=db,
        record_id=record_id,
        farmer_id=farmer.id,
    )
    if record is None:
        raise NotFoundError("Milk record not found.")
    return record


def get_farmer_milk_record(db: Session, user_id: uuid.UUID, record_id: uuid.UUID):
    return _get_owned_record(db, user_id, record_id)


def protect_supply(db, record):
    db.refresh(record, with_for_update=True)
    if record.milk_session or db.query(MilkSupply.id).filter_by(record_id=record.id).first():
        raise ConflictError("This record is linked to income and cannot be changed.")


def update_farmer_milk_record(
    db: Session,
    user_id: uuid.UUID,
    record_id: uuid.UUID,
    update_data: dict,
):
    record = _get_owned_record(db, user_id, record_id)
    protect_supply(db, record)

    if update_data.get("milk_session") or update_data.get("record_date", record.record_date) is None:
        raise AppError("Production requires a date and cannot be converted to manual income.")
    animal_id = update_data.get("animal_id", record.animal_id)
    require_producer(db, animal_id, record.farm_id)

    _set_calculated_totals(update_data, existing=record)
    return repository.update_milk_record(
        db=db,
        record=record,
        update_data=update_data,
    )


def delete_farmer_milk_record(db: Session, user_id: uuid.UUID, record_id: uuid.UUID):
    record = _get_owned_record(db, user_id, record_id)
    protect_supply(db, record)
    repository.delete_milk_record(db=db, record=record)