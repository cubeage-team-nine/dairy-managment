from decimal import Decimal


def kilograms(quantity, unit):
    unit = unit.strip().lower()
    if unit == "kg":
        return Decimal(str(quantity))
    if unit == "g":
        return Decimal(str(quantity)) / 1000
    return None


def dry_matter_kg(record):
    kg = kilograms(record.quantity, record.unit)
    percent = record.dry_matter_percent
    if kg is None or percent is None or not 0 <= percent <= 100:
        return None
    return kg * percent / 100
