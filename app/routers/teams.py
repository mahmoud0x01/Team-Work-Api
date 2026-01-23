
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
import secrets
from app.core.database import get_db
from app.core.dependencies import get_current_active_user
from app.models.user import User
from app.models.team import Team, TeamMember
from app.schemas.team import TeamCreate, TeamResponse, JoinTeamRequest, TeamMemberResponse

router = APIRouter(prefix="/teams", tags=["Teams"])

@router.post("/", response_model=TeamResponse, status_code=status.HTTP_201_CREATED)
def create_team(
    team_data: TeamCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    # Check if team name already exists
    existing_team = db.query(Team).filter(Team.name == team_data.name).first()
    if existing_team:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Team name already exists"
        )
    
    # Generate invite code
    invite_code = secrets.token_urlsafe(8)
    
    # Create new team
    new_team = Team(
        name=team_data.name,
        description=team_data.description,
        invite_code=invite_code,
        created_by=current_user.id
    )
    
    db.add(new_team)
    db.commit()
    db.refresh(new_team)
    
    # Automatically add creator as team admin
    team_member = TeamMember(
        team_id=new_team.id,
        user_id=current_user.id,
        role="admin"  # Creator is admin by default
    )
    db.add(team_member)
    db.commit()
    
    return new_team

@router.get("/", response_model=List[TeamResponse])
def get_all_teams(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    teams = db.query(Team).offset(skip).limit(limit).all()
    return teams

@router.get("/my-teams", response_model=List[TeamResponse])
def get_my_teams(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    # Get all teams where current user is a member
    team_memberships = db.query(TeamMember).filter(
        TeamMember.user_id == current_user.id
    ).all()
    
    team_ids = [membership.team_id for membership in team_memberships]
    teams = db.query(Team).filter(Team.id.in_(team_ids)).all()
    
    return teams

@router.get("/{team_id}", response_model=TeamResponse)
def get_team_by_id(
    team_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    team = db.query(Team).filter(Team.id == team_id).first()
    if not team:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Team not found"
        )
    return team

@router.post("/join", response_model=TeamMemberResponse, status_code=status.HTTP_201_CREATED)
def join_team(
    join_request: JoinTeamRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    # Check if team exists
    team = db.query(Team).filter(Team.id == join_request.team_id).first()
    if not team:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Team not found"
        )
    
    # Check if user is already a member
    existing_member = db.query(TeamMember).filter(
        TeamMember.team_id == join_request.team_id,
        TeamMember.user_id == current_user.id
    ).first()
    
    if existing_member:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You are already a member of this team"
        )
    
    # Add user to team as member
    team_member = TeamMember(
        team_id=join_request.team_id,
        user_id=current_user.id,
        role="member"
    )
    
    db.add(team_member)
    db.commit()
    db.refresh(team_member)
    
    return team_member


@router.post("/join-by-code", response_model=TeamMemberResponse, status_code=status.HTTP_201_CREATED)
def join_team_by_code(
    invite_code: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    # Find team by invite code
    team = db.query(Team).filter(Team.invite_code == invite_code).first()
    if not team:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invalid invite code"
        )
    
    # Check if user is already a member
    existing_member = db.query(TeamMember).filter(
        TeamMember.team_id == team.id,
        TeamMember.user_id == current_user.id
    ).first()
    
    if existing_member:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You are already a member of this team"
        )
    
    # Add user to team as member
    team_member = TeamMember(
        team_id=team.id,
        user_id=current_user.id,
        role="member"
    )
    
    db.add(team_member)
    db.commit()
    db.refresh(team_member)
    
    return team_member

@router.get("/{team_id}/members", response_model=List[TeamMemberResponse])
def get_team_members(
    team_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    # Check if team exists
    team = db.query(Team).filter(Team.id == team_id).first()
    if not team:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Team not found"
        )
    
    # Eagerly load user data for role display
    from sqlalchemy.orm import joinedload
    members = db.query(TeamMember).options(
        joinedload(TeamMember.user)
    ).filter(TeamMember.team_id == team_id).all()
    return members


@router.post("/{team_id}/regenerate-invite")
def regenerate_invite_code(
    team_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    Regenerate the invite code for a team.
    Only the team creator or team admins are allowed to perform this action.
    """
    team = db.query(Team).filter(Team.id == team_id).first()
    if not team:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Team not found"
        )

    # Check if current user is admin of this team or the creator
    current_membership = db.query(TeamMember).filter(
        TeamMember.team_id == team_id,
        TeamMember.user_id == current_user.id
    ).first()

    is_admin = current_membership and current_membership.role == "admin"
    is_creator = team.created_by == current_user.id

    if not is_admin and not is_creator:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admins can regenerate the invite link"
        )

    # Generate and save a new invite code
    new_invite_code = secrets.token_urlsafe(8)
    team.invite_code = new_invite_code
    db.commit()
    db.refresh(team)

    return {"invite_code": new_invite_code}


@router.patch("/{team_id}/members/{user_id}/role")
def update_member_role(
    team_id: int,
    user_id: int,
    role: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    # Check if team exists
    team = db.query(Team).filter(Team.id == team_id).first()
    if not team:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Team not found"
        )
    
    # Check if current user is admin of this team or the creator
    current_membership = db.query(TeamMember).filter(
        TeamMember.team_id == team_id,
        TeamMember.user_id == current_user.id
    ).first()
    
    is_admin = current_membership and current_membership.role == "admin"
    is_creator = team.created_by == current_user.id
    
    if not is_admin and not is_creator:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admins can change member roles"
        )
    
    # Validate role
    valid_roles = ["admin", "manager", "member"]
    if role not in valid_roles:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid role. Must be one of: {', '.join(valid_roles)}"
        )
    
    # Find the team member
    member = db.query(TeamMember).filter(
        TeamMember.team_id == team_id,
        TeamMember.user_id == user_id
    ).first()
    
    if not member:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Member not found in this team"
        )
    
    # Update role
    member.role = role
    db.commit()
    db.refresh(member)
    
    return {"message": "Role updated successfully", "role": role}
