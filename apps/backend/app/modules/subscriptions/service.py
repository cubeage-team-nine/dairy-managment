from app.core.exceptions import ConflictError
from app.modules.farms.model import Farm
from app.modules.farmers.model import FarmerProfile
from app.modules.pans.model import Pan
from app.modules.pans.repository import count_active_animals


def active_pans(db, farmer):
    return db.query(Pan).join(Farm).filter(Farm.farmer_id == farmer.id, Pan.archived.is_(False))


def check_pan_limit(db, farmer):
    db.refresh(farmer, with_for_update=True)
    if farmer.plan == "FREE" and active_pans(db, farmer).count() >= 3:
        raise ConflictError("Free plan allows 3 active PANs across all farms.")


def check_animal_limit(db, pan):
    # The destination PAN is already locked by check_capacity.
    plan = (db.query(FarmerProfile.plan).join(Farm).filter(Farm.id == pan.farm_id)
            .with_for_update(read=True, of=FarmerProfile).scalar())
    if plan == "FREE" and count_active_animals(db, pan.id) >= 10:
        raise ConflictError("Free plan allows 10 active animals per PAN.")
