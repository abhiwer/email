import uuid
from typing import Optional

from pydantic import BaseModel


class LabelModel(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    name: str
    color: Optional[str] = None


class LabelCreatePayload(BaseModel):
    name: str
    color: Optional[str] = None


class LabelUpdatePayload(BaseModel):
    name: Optional[str] = None
    color: Optional[str] = None
