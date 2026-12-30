"""Build the Farmer preview and export from one scoped data set."""
from collections import defaultdict
from datetime import date
from decimal import Decimal
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import selectinload

from app.common.dependencies import get_db
from app.core.constants import UserRole
from app.core.exceptions import NotFoundError
from app.modules.auth.dependencies import require_roles
from app.modules.animals.model import Animal
from app.modules.farms.model import Farm
from app.modules.pans.model import Pan
from app.modules.finance.service import _get_farmer
from app.modules.finance.model import FarmExpense
from app.modules.marketplace.model import Listing
from app.modules.milk.model import MilkRecord
from app.modules.milk.settlement import sales, sale_item
from app.modules.health.service import get_farmer_health_records
from app.modules.breeding.service import get_farmer_breeding_records
from app.modules.mastitis.service import get_farmer_mastitis_records
from app.modules.feed.service import get_farmer_feed_records
from app.modules.reports.download import download

router = APIRouter(prefix="/farmer/reports", tags=["Farmer reports"])
REPORTS = {
    "Profit and Loss": ("source", "source description income expense net reference unclassified"),
    "Animal Summary": ("species", "breed gender date_of_birth weight status"),
    "Milk Yield": ("animal", "morning_quantity evening_quantity total_quantity fat snf milk_rate milk_value"),
    "Financial Log": ("customer_name", "customer_name total_quantity milk_rate milk_value paid outstanding"),
    "Health Summary": ("disease", "disease treatment medicine dose vaccination_date vaccination_completed"),
    "Breeding Records": ("pregnancy_status", "breed lactation_number ai_date pregnancy_status pregnancy_confirmation_date calving_date"),
    "Mastitis Records": ("status", "observed_date test_date test_name result treatment status recovery_date follow_up_date"),
    "Feed Audit": ("feed_type_name", "feed_type_name quantity unit quantity_kg dry_matter_kg"),
}
SERVICES = {
    "Health Summary": (get_farmer_health_records, ["visit_date"]),
    "Breeding Records": (get_farmer_breeding_records, ["ai_date","pregnancy_confirmation_date","calving_date"]),
    "Mastitis Records": (get_farmer_mastitis_records, ["observed_date","test_date"]),
    "Feed Audit": (get_farmer_feed_records, ["record_date"]),
}


def ledger(db, owner):
    for row in sales(db, owner).add_columns(MilkRecord):
        sale, production = row[0], row[-1]
        yield sale.supply_date, production.animal_id, production.farm_id, None, dict(
            source="Milk supply", description=row[1], income=sale.amount, reference=str(sale.id))
    for sale in db.query(Listing).filter_by(seller_id=owner, status="SOLD"):
        yield sale.sale_date, sale.animal_id, sale.farm_id, sale.pan_id, dict(
            source="Animal sale", description="Confirmed sale", income=sale.sale_amount, reference=str(sale.id))
    for cost in db.query(FarmExpense).filter_by(farmer_id=owner):
        if cost.category in ("Equipment", "Animal Purchase"):
            yield cost.expense_date, cost.animal_id, cost.farm_id, cost.pan_id, dict(
                source=cost.category, description=cost.title, unclassified=cost.amount, reference=str(cost.id))
            if cost.reversal_date:
                yield cost.reversal_date, cost.animal_id, cost.farm_id, cost.pan_id, dict(
                    source="Reversal", description=cost.reversal_reason, unclassified=-cost.amount, reference=str(cost.id))
            continue
        yield cost.expense_date, cost.animal_id, cost.farm_id, cost.pan_id, dict(
            source=cost.category, description=cost.title, expense=cost.amount, reference=str(cost.id))
        if cost.reversal_date:
            yield cost.reversal_date, cost.animal_id, cost.farm_id, cost.pan_id, dict(
                source="Reversal", description=cost.reversal_reason, expense=-cost.amount, reference=str(cost.id))


def entries(db, owner, user, kind, animals):
    if kind == "Profit and Loss":
        yield from ledger(db, owner)
    elif kind == "Animal Summary":
        for animal in animals.values():
            yield None, animal.id, None, animal.pan_id, vars(animal)
    elif kind == "Financial Log":
        for row in sales(db, owner).add_columns(MilkRecord):
            milk = row[-1]
            yield row[0].supply_date, milk.animal_id, milk.farm_id, None, sale_item(row[:-1])
    elif kind == "Milk Yield":
        for milk in db.query(MilkRecord).join(Farm).filter(Farm.farmer_id == owner):
            if not milk.milk_session and milk.animal_id in animals and animals[milk.animal_id].gender == "FEMALE":
                yield milk.record_date, milk.animal_id, milk.farm_id, None, vars(milk)
    else:
        service, keys = SERVICES[kind]
        for item in service(db, user.id)["items"]:
            day = next((item[k] for k in keys if item.get(k)), None)
            yield day, item["animal_id"], None, None, item


def scope_pan(animal, when, pans, farm_id):
    if not animal:
        return None
    current = animal.pan_id
    # Walk back through recorded transfers. Registration can follow backdated entries.
    for move in sorted(animal.pan_history, key=lambda h: h.moved_at, reverse=True):
        if move.from_pan_id and when and move.moved_at.date() > when:
            current = move.from_pan_id
    if current not in pans or (farm_id and pans[current].farm_id != farm_id):
        return None
    return current


@router.get("")
def report(kind: str, start: date | None = None, end: date | None = None,
           farm_id: UUID | None = None, pan_id: UUID | None = None, animal_id: UUID | None = None,
           species: Literal["COW","BUFFALO"] | None = None, search: str = "",
           group: Literal["Detail","Date","Category","Month"] = "Detail",
           output: Literal["json","pdf","xlsx"] = "json",
           db=Depends(get_db), user=Depends(require_roles(UserRole.FARMER))):
    if kind not in REPORTS:
        raise HTTPException(422, "Unknown report.")
    census = kind == "Animal Summary"
    if not census and (not start or not end or end < start):
        raise HTTPException(422, "Choose an inclusive start and end date.")
    owner = _get_farmer(db, user.id).id
    farms = {r.id:r for r in db.query(Farm).filter_by(farmer_id=owner)}
    pans = {r.id:r for r in db.query(Pan).filter(Pan.farm_id.in_(farms.keys()))}
    animals = {r.id:r for r in db.query(Animal).options(selectinload(Animal.pan_history)).filter(
        Animal.pan_id.in_(pans.keys()))}
    if (farm_id and farm_id not in farms) or (pan_id and pan_id not in pans) or (animal_id and animal_id not in animals):
        raise NotFoundError("Report scope not found.")
    category, fields = REPORTS[kind]
    columns = ([] if census else ["date"]) + ["farm","pan","species","animal"] + fields.split()
    rows = []
    for day, aid, fid, pid, raw in entries(db, owner, user, kind, animals):
        if not census and (not day or not start <= day <= end):
            continue
        animal = animals.get(aid)
        if animal_id and animal_id != aid or species and (not animal or animal.animal_type != species):
            continue
        pid = pid or scope_pan(animal, day, pans, fid)
        if pid in pans and not fid:
            fid = pans[pid].farm_id
        if farm_id and farm_id != fid or pan_id and pan_id != pid:
            continue
        row = {key:raw.get(key) for key in fields.split()}
        row.update(date=day, farm=farms[fid].name if fid in farms else "Unallocated",
                   pan=pans[pid].name if pid in pans else None,
                   species=animal.animal_type if animal else None, animal=animal.tag_number if animal else None)
        if kind == "Profit and Loss":
            row["net"] = (row["income"] or 0) - (row["expense"] or 0)
        if search.casefold().strip() in " ".join(str(row[k]) for k in columns if row[k] is not None).casefold():
            rows.append(row)
    rows.sort(key=lambda r:(str(r["date"]),str(r["animal"]),str(r.get("reference"))))
    keys = [k for k in ("income","expense","net","unclassified","total_quantity","milk_value","paid","outstanding","quantity_kg") if k in columns]
    def totals(items):
        return {key:sum((Decimal(str(r[key])) for r in items if r[key] is not None), Decimal("0.00")) for key in keys}
    result = dict(records=len(rows), animals=len({r["animal"] for r in rows if r["animal"]}), **totals(rows))
    monthly = defaultdict(lambda: Decimal(0))
    if kind == "Profit and Loss":
        for row in rows:
            monthly[str(row["date"])[:7]] += row["net"]
    if group != "Detail":
        if census and group != "Category":
            raise HTTPException(422, "Census can be grouped by category.")
        groups = defaultdict(list)
        for row in rows:
            label = row[category] if group == "Category" else str(row["date"])[:7 if group == "Month" else 10]
            groups[label or "Unspecified"].append(row)
        rows = [dict(group=label,records=len(items),**totals(items)) for label,items in groups.items()]
        columns = ["group","records"] + keys
    options = dict(farms=[dict(id=r.id,name=r.name) for r in farms.values()],
                   pans=[dict(id=r.id,name=r.name,farm_id=r.farm_id) for r in pans.values()],
                   animals=[dict(id=r.id,name=r.tag_number,species=r.animal_type) for r in animals.values()])
    scope = " / ".join(filter(None, ["Current census" if census else f"{start} to {end}",
        farms[farm_id].name if farm_id else "All farms", pans[pan_id].name if pan_id else "All PANs",
        species or "All species", animals[animal_id].tag_number if animal_id else "All animals", group, search]))
    if result.get("unclassified"):
        scope += " / Provisional. Unclassified costs excluded from operating net."
    data = dict(title=kind, scope=scope, columns=columns, rows=rows, totals=result)
    if output != "json":
        return download(data, output, user.full_name or "Farmer")
    return dict(**data, options=options, monthly=monthly)
