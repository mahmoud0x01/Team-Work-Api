
from pydantic import BaseModel
from typing import Optional
from datetime import datetime
from app.schemas.user import UserResponse


class TeamBase(BaseModel):
    name: str
    description: Optional[str] = None


class TeamCreate(TeamBase):
    pass


class TeamResponse(TeamBase):
    id: int
    created_by: int
    invite_code: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class JoinTeamRequest(BaseModel):
    team_id: int


class TeamMemberResponse(BaseModel):
    id: int
    team_id: int
    user_id: int
    role: Optional[str] = "member"
    joined_at: datetime
    user: Optional[UserResponse] = None

    class Config:
        from_attributes = True
