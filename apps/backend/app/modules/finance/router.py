import uuid

from datetime import date
from fastapi import APIRouter, HTTPException, Depends, Response, status
from sqlalchemy.orm import Session

from app.common.dependencies import get_db
from app.core.constants import UserRole
from app.modules.auth.dependencies import require_roles
from app.modules.finance.expense_schema import (
    FarmExpenseCreate,
    FarmExpenseListResponse,
    FarmExpenseResponse,
    Reversal,
)
from app.modules.finance.schema import FarmerMilkIncomeSummary
from app.modules.finance.service import (
    create_farmer_expense,
    get_farmer_milk_income_summary,
    list_farmer_expenses,
    reverse_expense,
)


router = APIRouter()


@router.post("/milk-income")
@router.put("/milk-income/{record_id}")
@router.delete("/milk-income/{record_id}")
def manual_income_closed(current_user=Depends(require_roles(UserRole.FARMER))):
    raise HTTPException(409, "Record milk supply from Milk Production. Existing income is read-only.")


@router.get("/expenses", response_model=FarmExpenseListResponse)
def list_farmer_expenses_route(
    start_date: date | None = None,
    end_date: date | None = None,
    category: str | None = None,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(UserRole.FARMER)),
):
    return list_farmer_expenses(db, current_user.id, start_date, end_date, category)


@router.post("/expenses", response_model=FarmExpenseResponse, status_code=status.HTTP_201_CREATED)
def create_farmer_expense_route(
    payload: FarmExpenseCreate,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(UserRole.FARMER)),
):
    return create_farmer_expense(db, current_user.id, payload.model_dump())


@router.put("/expenses/{expense_id}")
@router.delete("/expenses/{expense_id}")
def protect_expense(expense_id: uuid.UUID, current_user=Depends(require_roles(UserRole.FARMER))):
    raise HTTPException(409, "Posted expenses are retained. Record a dated reversal.")


@router.post("/expenses/{expense_id}/reverse", response_model=FarmExpenseResponse)
def reverse(expense_id: uuid.UUID, payload: Reversal, db: Session = Depends(get_db),
            current_user=Depends(require_roles(UserRole.FARMER))):
    return reverse_expense(db, current_user.id, expense_id, payload)


@router.get(
    "/milk-income-summary",
    response_model=FarmerMilkIncomeSummary,
)
def get_farmer_milk_income_summary_route(
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(UserRole.FARMER)),
):
    return get_farmer_milk_income_summary(
        db=db,
        user_id=current_user.id,
    )
