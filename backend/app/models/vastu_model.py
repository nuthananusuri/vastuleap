from sqlmodel import SQLModel, Field
from typing import Optional

class VastuEntry(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str
    score: float
    notes: Optional[str] = None
