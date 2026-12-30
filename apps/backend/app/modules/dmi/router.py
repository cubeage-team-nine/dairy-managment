from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.common.dependencies import get_db
from app.core.constants import UserRole
from app.modules.auth.dependencies import require_roles
from app.modules.dmi.model import DmiCalculation
from app.modules.dmi.schema import Calculation
from app.modules.dmi.service import calculate

router = APIRouter(prefix="/dmi", tags=["Dry matter intake"])
farmer = Depends(require_roles(UserRole.FARMER))


def result(row):
    return dict(id=row.id, version=row.version, created_at=row.created_at, **row.snapshot)


@router.post("", status_code=201)
def record_calculation(data: Calculation, user=farmer, db: Session = Depends(get_db)):
    return result(calculate(db, user.farmer_profile.id, data))


@router.get("")
def recent_calculations(user=farmer, db: Session = Depends(get_db)):
    rows = (db.query(DmiCalculation).filter_by(farmer_id=user.farmer_profile.id)
            .order_by(DmiCalculation.created_at.desc()).limit(20))
    return {"items": [result(row) for row in rows]}
