
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List, Optional
from app.core.database import get_db
from app.core.dependencies import get_current_active_user
from app.models.user import User
from app.models.team import Team, TeamMember
from app.models.project import Project
from app.models.task import Task
from app.schemas.project import ProjectCreate, ProjectResponse, ProjectUpdate
from io import BytesIO
from fastapi.responses import StreamingResponse
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter, landscape
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from datetime import datetime

router = APIRouter(prefix="/projects", tags=["Projects"])

@router.post("/", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
def create_project(
    project_data: ProjectCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    # Check if team exists
    team = db.query(Team).filter(Team.id == project_data.team_id).first()
    if not team:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Team not found"
        )
    
    # Check if user is a member of the team
    is_member = db.query(TeamMember).filter(
        TeamMember.team_id == project_data.team_id,
        TeamMember.user_id == current_user.id
    ).first()
    
    if not is_member:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You must be a member of the team to create a project"
        )
    
    # Create new project
    new_project = Project(
        name=project_data.name,
        description=project_data.description,
        team_id=project_data.team_id,
        created_by=current_user.id
    )
    
    db.add(new_project)
    db.commit()
    db.refresh(new_project)
    
    return new_project

@router.get("/", response_model=List[ProjectResponse])
def get_all_projects(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    # Get all teams where user is a member
    team_memberships = db.query(TeamMember).filter(
        TeamMember.user_id == current_user.id
    ).all()
    
    team_ids = [membership.team_id for membership in team_memberships]
    
    # Get projects from those teams
    projects = db.query(Project).filter(
        Project.team_id.in_(team_ids)
    ).offset(skip).limit(limit).all()
    
    return projects

@router.get("/{project_id}", response_model=ProjectResponse)
def get_project_by_id(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )
    
    # Check if user is a member of the project's team
    is_member = db.query(TeamMember).filter(
        TeamMember.team_id == project.team_id,
        TeamMember.user_id == current_user.id
    ).first()
    
    if not is_member:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have access to this project"
        )
    
    return project


@router.patch("/{project_id}", response_model=ProjectResponse)
def update_project(
    project_id: int,
    project_update: ProjectUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Update project details including name, description, and status"""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )
    
    # Check if user is a member of the project's team
    is_member = db.query(TeamMember).filter(
        TeamMember.team_id == project.team_id,
        TeamMember.user_id == current_user.id
    ).first()
    
    if not is_member:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have access to this project"
        )
    
    # Update fields if provided
    update_data = project_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(project, field, value)
    
    db.commit()
    db.refresh(project)
    
    return project


# ==================== EXPORT ENDPOINTS ====================

@router.get("/export/excel")
def export_projects_to_excel(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Export projects to Excel file"""
    # Get all teams where user is a member
    team_memberships = db.query(TeamMember).filter(
        TeamMember.user_id == current_user.id
    ).all()
    
    team_ids = [membership.team_id for membership in team_memberships]
    
    # Get projects from those teams
    projects = db.query(Project).filter(
        Project.team_id.in_(team_ids)
    ).all()
    
    # Get task counts for each project
    project_task_counts = {}
    for project in projects:
        task_count = db.query(func.count(Task.id)).filter(
            Task.project_id == project.id
        ).scalar() or 0
        project_task_counts[project.id] = task_count
    
    # Get team names
    teams = db.query(Team).filter(Team.id.in_(team_ids)).all()
    team_map = {team.id: team.name for team in teams}
    
    # Create DataFrame
    data = []
    for project in projects:
        creator = db.query(User).filter(User.id == project.created_by).first()
        data.append({
            "Project ID": project.id,
            "Name": project.name,
            "Description": project.description or "",
            "Team": team_map.get(project.team_id, "Unknown"),
            "Status": project.status.value if project.status else "active",
            "Total Tasks": project_task_counts.get(project.id, 0),
            "Created By": creator.username if creator else "Unknown",
            "Created At": project.created_at.strftime("%Y-%m-%d %H:%M") if project.created_at else ""
        })
    
    df = pd.DataFrame(data)
    
    # Create Excel file in memory
    output = BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, sheet_name='Projects', index=False)
    output.seek(0)
    
    # Return streaming response
    filename = f"projects_export_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.xlsx"
    return StreamingResponse(
        output,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


@router.get("/export/pdf")
def export_projects_to_pdf(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Export projects to PDF file"""
    # Get all teams where user is a member
    team_memberships = db.query(TeamMember).filter(
        TeamMember.user_id == current_user.id
    ).all()
    
    team_ids = [membership.team_id for membership in team_memberships]
    
    # Get projects from those teams
    projects = db.query(Project).filter(
        Project.team_id.in_(team_ids)
    ).all()
    
    # Get task counts for each project
    project_task_counts = {}
    for project in projects:
        task_count = db.query(func.count(Task.id)).filter(
            Task.project_id == project.id
        ).scalar() or 0
        project_task_counts[project.id] = task_count
    
    # Get team names
    teams = db.query(Team).filter(Team.id.in_(team_ids)).all()
    team_map = {team.id: team.name for team in teams}
    
    # Create PDF in memory
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=landscape(letter))
    elements = []
    
    styles = getSampleStyleSheet()
    title = Paragraph("Projects Export", styles['Title'])
    elements.append(title)
    elements.append(Spacer(1, 12))
    
    # Create table data
    table_data = [['ID', 'Name', 'Team', 'Status', 'Tasks', 'Created At']]
    
    for project in projects:
        creator = db.query(User).filter(User.id == project.created_by).first()
        table_data.append([
            str(project.id),
            project.name[:30] + '...' if len(project.name) > 30 else project.name,
            team_map.get(project.team_id, "Unknown")[:20],
            project.status.value if project.status else "active",
            str(project_task_counts.get(project.id, 0)),
            project.created_at.strftime("%Y-%m-%d") if project.created_at else ""
        ])
    
    # Create table
    table = Table(table_data)
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('FONTSIZE', (0, 1), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 1, colors.black)
    ]))
    
    elements.append(table)
    doc.build(elements)
    buffer.seek(0)
    
    # Return streaming response
    filename = f"projects_export_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.pdf"
    return StreamingResponse(
        buffer,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )
