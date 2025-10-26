from fastapi import APIRouter, Depends
from sqlmodel import Session, select
from app.db.database import get_session
from app.models.vastu_model import VastuEntry

router = APIRouter()

@router.get("/entries")
def get_entries(session: Session = Depends(get_session)):
    entries = session.exec(select(VastuEntry)).all()
    return {"entries": entries}

@router.post("/entries")
def create_entry(entry: VastuEntry, session: Session = Depends(get_session)):
    session.add(entry)
    session.commit()
    session.refresh(entry)
    return {"message": "Entry added successfully", "entry": entry}
