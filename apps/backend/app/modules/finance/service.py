import uuid
from datetime import date

from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError, ConflictError
from app.modules.finance.model import FarmExpense
from app.modules.farms.model import Farm
from app.modules.users.model import User
from app.modules.dashboard.repository import get_farmer_profile
from app.modules.animals.repository import get_animal_by_id_and_farmer
from app.modules.finance import repository


def get_farmer_milk_income_summary(db: Session, user_id: uuid.UUID):
    farmer = get_farmer_profile(db, user_id)
    if farmer is None:
        raise NotFoundError("Farmer profile not found.")

    as_of = date.today()
    month_start = as_of.replace(day=1)
    total_value, month_value = repository.get_milk_value_totals(
        db=db,
        farmer_id=farmer.id,
        month_start=month_start,
        as_of=as_of,
    )
    return {
        "total_milk_value": total_value,
        "current_month_milk_value": month_value,
        "month_start": month_start,
        "as_of": as_of,
    }


def _get_farmer(db: Session, user_id: uuid.UUID):
    farmer = get_farmer_profile(db, user_id)
    if farmer is None:
        raise NotFoundError("Farmer profile not found.")
    return farmer


def _expense_item(row):
    if row is None:
        return None
    expense, animal_tag = row
    return {
        "id": expense.id,
        "farm_id": expense.farm_id,
        "reversal_date": expense.reversal_date,
        "reversal_reason": expense.reversal_reason,
        "title": expense.title,
        "category": expense.category,
        "amount": expense.amount,
        "expense_date": expense.expense_date,
        "animal_id": expense.animal_id,
        "animal_tag": animal_tag,
        "description": expense.description,
        "payment_method": expense.payment_method,
    }


def list_farmer_expenses(db: Session, user_id: uuid.UUID, start_date=None, end_date=None, category=None):
    farmer = _get_farmer(db, user_id)
    rows = repository.list_expenses(db, farmer.id, start_date, end_date, category)
    return {"items": [_expense_item(row) for row in rows]}


def create_farmer_expense(db: Session, user_id: uuid.UUID, data: dict):
    farmer = _get_farmer(db, user_id)
    db.query(User.id).filter_by(id=user_id).with_for_update().one()
    prior = db.query(FarmExpense).filter_by(farmer_id=farmer.id, submission_id=data["submission_id"]).first()
    if prior:
        if any(getattr(prior, k) != v for k, v in data.items() if k != "farm_id" or v):
            raise ConflictError("Submission already posted with different details.")
        return _expense_item(repository.get_expense(db, farmer.id, prior.id))
    if data["expense_date"] > date.today():
        raise ConflictError("Post actual expenses through today.")
    if data.get("animal_id"):
        animal = get_animal_by_id_and_farmer(db, data["animal_id"], farmer.id)
        if animal is None:
            raise NotFoundError("Animal not found.")
        db.refresh(animal, with_for_update=True)
        if data.get("farm_id") and data["farm_id"] != animal.pan.farm_id:
            raise ConflictError("Choose an animal from this farm.")
        data.update(farm_id=animal.pan.farm_id, pan_id=animal.pan_id)
    elif not data.get("farm_id") or not db.query(Farm.id).filter_by(id=data["farm_id"], farmer_id=farmer.id).first():
        raise ConflictError("Choose your farm for this shared expense.")
    return _expense_item(repository.create_expense(db, farmer.id, data))


def reverse_expense(db, user_id, expense_id, payload):
    owner = _get_farmer(db, user_id).id
    expense = db.query(FarmExpense).filter_by(id=expense_id, farmer_id=owner).with_for_update().first()
    if expense is None:
        raise NotFoundError("Expense not found.")
    if expense.reversal_date:
        if (expense.reversal_date, expense.reversal_reason) != (payload.reversal_date, payload.reversal_reason):
            raise ConflictError("An expense can be reversed only once.")
    else:
        if not expense.expense_date <= payload.reversal_date <= date.today():
            raise ConflictError("Reversal must fall between the posting date and today.")
        expense.reversal_date = payload.reversal_date
        expense.reversal_reason = payload.reversal_reason
        db.commit()
    return _expense_item(repository.get_expense(db, owner, expense_id))
