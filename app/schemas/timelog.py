
from typing import Optional
from pydantic import BaseModel, Field
from datetime import datetime


class TimeLogBase(BaseModel):
    hours: float = Field(..., gt=0, description="Hours spent (must be positive)")
    description: Optional[str] = None
    logged_at: Optional[datetime] = None


class TimeLogCreate(TimeLogBase):
    pass


class TimeLogResponse(TimeLogBase):
    id: int
    task_id: int
    user_id: int
    created_at: datetime

    class Config:
        from_attributes = True
