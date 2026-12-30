from decimal import Decimal, ROUND_HALF_UP

from fastapi.encoders import jsonable_encoder
from sqlalchemy.orm import joinedload

from app.core.exceptions import NotFoundError
from app.modules.animals.repository import get_animal_by_id_and_farmer
from app.modules.dmi.model import DmiCalculation
from app.modules.feed.model import FeedRecord
from app.modules.feed.units import dry_matter_kg, kilograms

VERSION = "existing-fcm-v1"


def estimate(data):
    # Preserve the existing calculator and compare against its displayed kg value.
    fcm = 0.4 * data.milkYield + 15 * (data.milkFat / 100) * data.milkYield
    value = 0.096 * data.liveWeight ** 0.75 + 0.372 * fcm
    if data.lactationStage == "dry":
        value = data.liveWeight * 0.019
    else:
        value *= {"early": 0.92, "mid": 1, "late": 0.98}[data.lactationStage]
    return Decimal.from_float(value).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def calculate(db, farmer_id, data):
    required = estimate(data)
    entries = []
    actual = None
    reason = "Select an animal to compare its recorded feed."
    if data.animal_id:
        if not get_animal_by_id_and_farmer(db, data.animal_id, farmer_id):
            raise NotFoundError("Animal not found.")
        rows = (db.query(FeedRecord).options(joinedload(FeedRecord.feed_type))
                .filter_by(animal_id=data.animal_id, record_date=data.record_date)
                .order_by(FeedRecord.created_at, FeedRecord.id).all())
        amounts = [dry_matter_kg(row) for row in rows]
        for row, amount in zip(rows, amounts):
            entries.append(dict(id=str(row.id), name=row.feed_type.name, quantity=str(row.quantity),
                                unit=row.unit, kg=kilograms(row.quantity, row.unit),
                                percent=row.dry_matter_percent, dry_kg=amount))
        if not rows:
            reason = "No feed entries for this animal and date."
        elif None in amounts:
            reason = "At least one entry lacks a validated percentage or supported unit."
        elif not data.complete:
            reason = "Confirm the full day of feed has been logged before comparing."
        else:
            actual = sum(amounts)
            reason = None
    snapshot = jsonable_encoder(dict(inputs=data, entries=entries, required=required,
                                     actual=actual, reason=reason,
                                     difference=actual-required if actual is not None else None))
    row = DmiCalculation(farmer_id=farmer_id, animal_id=data.animal_id,
                         record_date=data.record_date, version=VERSION, snapshot=snapshot)
    db.add(row)
    db.commit()
    db.refresh(row)
    return row
