from sqlalchemy.orm import Session

from app.modules.animals.model import Animal
from app.modules.doctor_requests.model import DoctorRequest


def get_farmer_requests(db: Session, farmer_id):
    return (
        db.query(DoctorRequest, Animal.tag_number)
        .join(Animal, DoctorRequest.animal_id == Animal.id)
        .filter(DoctorRequest.farmer_id == farmer_id)
        .order_by(DoctorRequest.requested_at.desc())
        .all()
    )


def get_farmer_request_by_id(db: Session, farmer_id, request_id):
    return (
        db.query(DoctorRequest, Animal.tag_number)
        .join(Animal, DoctorRequest.animal_id == Animal.id)
        .filter(
            DoctorRequest.farmer_id == farmer_id,
            DoctorRequest.id == request_id,
        )
        .first()
    )
