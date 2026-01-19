import uuid
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field
from pydantic.config import ConfigDict


class MailboxSummary(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    name: str
    total_count: int
    unread_count: int


class MailboxUpdatePayload(BaseModel):
    name: str


class ThreadSummary(BaseModel):
    thread_id: uuid.UUID
    mailbox_id: uuid.UUID
    subject: Optional[str]
    latest_email_id: uuid.UUID
    latest_at: datetime
    message_count: int
    unread_count: int


class EmailModel(BaseModel):
    id: uuid.UUID
    thread_id: uuid.UUID
    mailbox_id: uuid.UUID
    sender: str
    recipients: List[str]
    subject: Optional[str]
    created_at: datetime
    is_read: bool
    is_flagged: bool = False
    storage_path: str
    preview: Optional[str] = None
    labels: List[str] = []


class MarkReadPayload(BaseModel):
    is_read: bool


class FlagPayload(BaseModel):
    is_flagged: bool


class AttachmentMetadata(BaseModel):
    id: int
    filename: str
    content_type: str
    size: int
    disposition: str
    content_id: Optional[str] = None


class OutboundPayload(BaseModel):
    to: List[str]
    subject: Optional[str] = None
    body: str
    from_: Optional[str] = Field(default=None, alias="from")
    model_config = ConfigDict(populate_by_name=True)
