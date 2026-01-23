
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form
from sqlalchemy.orm import Session
from sqlalchemy import or_, and_, func
from typing import List, Optional
from app.core.database import get_db
from app.core.dependencies import get_current_active_user
from app.models.user import User
from app.models.task import Task, TaskComment, TaskAttachment, TaskRelationType, task_relationships
from app.models.team import TeamMember
from app.models.project import Project
from app.schemas.task import (
    TaskCreate, TaskResponse, TaskUpdate, TaskDetailResponse,
    TaskCommentCreate, TaskCommentResponse, TaskCommentUpdate,
    TaskAttachmentCreate, TaskAttachmentResponse,
    TaskRelationCreate, TaskRelationResponse
)
from app.models.timelog import TimeLog
from app.schemas.timelog import TimeLogCreate, TimeLogResponse
import os
import shutil
from uuid import uuid4
from datetime import datetime, timedelta
from io import BytesIO
from fastapi.responses import StreamingResponse, RedirectResponse
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter, landscape
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from app.models.notification import Notification, NotificationType
from app.routers.notifications import create_notification

router = APIRouter(prefix="/tasks", tags=["Tasks"])

# Create a directory for file uploads if it doesn't exist
UPLOAD_DIR = "uploads/task_attachments"
os.makedirs(UPLOAD_DIR, exist_ok=True)


def check_project_access(project_id: int, user_id: int, db: Session):
    """Helper function to check if user has access to a project"""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )
    
    is_member = db.query(TeamMember).filter(
        TeamMember.team_id == project.team_id,
        TeamMember.user_id == user_id
    ).first()
    
    if not is_member:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have access to this project"
        )
    
    return project


def _maybe_create_due_soon_notification(db: Session, task: Task):
    """
    Create a TASK_DUE_SOON notification for the assignee if:
    - The task has an assignee
    - The task has a due date within the next 24 hours
    - The task is not completed
    - A due-soon notification for this task/user doesn't already exist
    """
    if not task.assigned_to or not task.due_date:
        return

    now = datetime.utcnow()
    in_24h = now + timedelta(hours=24)

    # Assuming status is an Enum; treat 'done' as completed
    status_value = str(task.status.value) if hasattr(task.status, "value") else str(task.status or "").lower()
    if "done" in status_value:
        return

    if not (now <= task.due_date <= in_24h):
        return

    # Avoid duplicate due-soon notifications for the same task/user
    existing = db.query(Notification).filter(
        Notification.user_id == task.assigned_to,
        Notification.task_id == task.id,
        Notification.type == NotificationType.TASK_DUE_SOON
    ).first()

    if existing:
        return

    create_notification(
        db=db,
        user_id=task.assigned_to,
        notification_type=NotificationType.TASK_DUE_SOON,
        message=f"Task due soon: {task.title}",
        task_id=task.id
    )


def _get_task_relations_helper(task_id: int, db: Session):
    """Helper function to get all task relations organized by type"""
    # Get all relations where this task is the source
    source_relations = db.query(task_relationships).filter(
        task_relationships.c.source_task_id == task_id
    ).all()
    
    # Get all relations where this task is the target
    target_relations = db.query(task_relationships).filter(
        task_relationships.c.target_task_id == task_id
    ).all()
    
    relations = {
        'parent_tasks': [],
        'child_tasks': [],
        'blocking_tasks': [],
        'blocked_by_tasks': [],
        'related_tasks': []
    }
    
    # Process source relations (this task -> other tasks)
    for rel in source_relations:
        target_task = db.query(Task).filter(Task.id == rel.target_task_id).first()
        if target_task:
            if rel.relation_type == TaskRelationType.PARENT_CHILD:
                relations['child_tasks'].append(target_task)
            elif rel.relation_type == TaskRelationType.BLOCKING:
                relations['blocking_tasks'].append(target_task)
            elif rel.relation_type == TaskRelationType.RELATED:
                relations['related_tasks'].append(target_task)
    
    # Process target relations (other tasks -> this task)
    for rel in target_relations:
        source_task = db.query(Task).filter(Task.id == rel.source_task_id).first()
        if source_task:
            if rel.relation_type == TaskRelationType.PARENT_CHILD:
                relations['parent_tasks'].append(source_task)
            elif rel.relation_type == TaskRelationType.BLOCKING:
                relations['blocked_by_tasks'].append(source_task)
            elif rel.relation_type == TaskRelationType.RELATED:
                relations['related_tasks'].append(source_task)
    
    return relations


@router.post("/", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
def create_task(
    task_data: TaskCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Create a new task with title, description, assignee, priority, status, and due date"""
    # Check if user has access to the project
    project = check_project_access(task_data.project_id, current_user.id, db)
    
    # If assignee is specified, check if they exist and are team members
    if task_data.assigned_to:
        assignee = db.query(User).filter(User.id == task_data.assigned_to).first()
        if not assignee:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Assignee not found"
            )
        
        is_team_member = db.query(TeamMember).filter(
            TeamMember.team_id == project.team_id,
            TeamMember.user_id == task_data.assigned_to
        ).first()
        
        if not is_team_member:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Assignee must be a member of the project's team"
            )
    
    # Create new task
    new_task = Task(
        title=task_data.title,
        description=task_data.description,
        project_id=task_data.project_id,
        created_by=current_user.id,
        assigned_to=task_data.assigned_to,
        priority=task_data.priority,
        status=task_data.status,
        due_date=task_data.due_date
    )
    
    db.add(new_task)
    db.commit()
    db.refresh(new_task)
    
    # Create notification for assignee if task is assigned
    if new_task.assigned_to and new_task.assigned_to != current_user.id:
        create_notification(
            db=db,
            user_id=new_task.assigned_to,
            notification_type=NotificationType.TASK_ASSIGNED,
            message=f"You have been assigned to task: {new_task.title}",
            task_id=new_task.id
        )
    
    # Create "due soon" notification for assignee if task is near its deadline
    _maybe_create_due_soon_notification(db, new_task)
    
    return new_task


@router.get("/", response_model=List[TaskResponse])
def get_all_tasks(
    skip: int = 0,
    limit: int = 100,
    project_id: Optional[int] = None,
    status: Optional[str] = None,
    priority: Optional[str] = None,
    assigned_to: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get all tasks with optional filters"""
    # Get all teams where user is a member
    team_memberships = db.query(TeamMember).filter(
        TeamMember.user_id == current_user.id
    ).all()
    
    team_ids = [membership.team_id for membership in team_memberships]
    
    # Get projects from those teams
    projects = db.query(Project).filter(Project.team_id.in_(team_ids)).all()
    project_ids = [project.id for project in projects]
    
    # Build query
    query = db.query(Task).filter(Task.project_id.in_(project_ids))
    
    # Apply filters
    if project_id:
        if project_id not in project_ids:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You don't have access to this project"
            )
        query = query.filter(Task.project_id == project_id)
    
    if status:
        query = query.filter(Task.status == status)
    
    if priority:
        query = query.filter(Task.priority == priority)
    
    if assigned_to:
        query = query.filter(Task.assigned_to == assigned_to)
    
    tasks = query.offset(skip).limit(limit).all()
    return tasks


@router.get("/my-tasks", response_model=List[TaskResponse])
def get_my_tasks(
    status: Optional[str] = None,
    priority: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get all tasks assigned to the current user"""
    query = db.query(Task).filter(Task.assigned_to == current_user.id)
    
    if status:
        query = query.filter(Task.status == status)
    
    if priority:
        query = query.filter(Task.priority == priority)
    
    tasks = query.order_by(Task.due_date.asc()).offset(skip).limit(limit).all()
    return tasks


@router.get("/created-by-me", response_model=List[TaskResponse])
def get_tasks_created_by_me(
    status: Optional[str] = None,
    priority: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get all tasks created by the current user"""
    query = db.query(Task).filter(Task.created_by == current_user.id)
    
    if status:
        query = query.filter(Task.status == status)
    
    if priority:
        query = query.filter(Task.priority == priority)
    
    tasks = query.order_by(Task.created_at.desc()).offset(skip).limit(limit).all()
    return tasks


@router.get("/{task_id}", response_model=TaskDetailResponse)
def get_task_by_id(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get detailed task information including comments, attachments, and relations"""
    # Get task
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )
    
    # Check if user has access to the project
    check_project_access(task.project_id, current_user.id, db)
    
    # Get comments for the task
    comments = db.query(TaskComment).filter(TaskComment.task_id == task_id).order_by(TaskComment.created_at.desc()).all()
    
    # Get attachments for the task
    attachments = db.query(TaskAttachment).filter(TaskAttachment.task_id == task_id).order_by(TaskAttachment.uploaded_at.desc()).all()
    
    # Get relations for the task
    relations = _get_task_relations_helper(task_id, db)
    
    # Prepare response with detailed information
    task_dict = {
        "id": task.id,
        "title": task.title,
        "description": task.description,
        "project_id": task.project_id,
        "created_by": task.created_by,
        "assigned_to": task.assigned_to,
        "priority": task.priority,
        "status": task.status,
        "due_date": task.due_date,
        "created_at": task.created_at,
        "updated_at": task.updated_at,
        "comments": comments,
        "attachments": attachments,
        "parent_tasks": relations['parent_tasks'],
        "child_tasks": relations['child_tasks'],
        "blocking_tasks": relations['blocking_tasks'],
        "blocked_by_tasks": relations['blocked_by_tasks'],
        "related_tasks": relations['related_tasks']
    }
    
    return task_dict


@router.put("/{task_id}", response_model=TaskResponse)
def update_task(
    task_id: int,
    task_update: TaskUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Update task details including title, description, assignee, priority, status, and due date"""
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )
    
    # Check if user has access to the task's project
    project = check_project_access(task.project_id, current_user.id, db)
    
    # If assignee is being updated, validate
    if task_update.assigned_to is not None:
        if task_update.assigned_to != 0:  # 0 means unassign
            assignee = db.query(User).filter(User.id == task_update.assigned_to).first()
            if not assignee:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Assignee not found"
                )
            
            is_team_member = db.query(TeamMember).filter(
                TeamMember.team_id == project.team_id,
                TeamMember.user_id == task_update.assigned_to
            ).first()
            
            if not is_team_member:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Assignee must be a member of the project's team"
                )
    # Track original values for notification purposes
    original_assigned_to = task.assigned_to
    original_status = task.status
    
    # Update task fields
    update_data = task_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        if field == "assigned_to" and value == 0:
            setattr(task, field, None)
        else:
            setattr(task, field, value)
    
    db.commit()
    db.refresh(task)
    
    # Create notifications for relevant users
    # Notify new assignee if assignment changed
    if task.assigned_to and task.assigned_to != original_assigned_to and task.assigned_to != current_user.id:
        create_notification(
            db=db,
            user_id=task.assigned_to,
            notification_type=NotificationType.TASK_ASSIGNED,
            message=f"You have been assigned to task: {task.title}",
            task_id=task.id
        )
    
    # Notify assignee of task update (if not the one making the change)
    if task.assigned_to and task.assigned_to != current_user.id and task.assigned_to == original_assigned_to:
        create_notification(
            db=db,
            user_id=task.assigned_to,
            notification_type=NotificationType.TASK_UPDATED,
            message=f"Task updated: {task.title}",
            task_id=task.id
        )
    
    # Ensure "due soon" notification exists (if applicable) after updates to due date/status
    _maybe_create_due_soon_notification(db, task)
    
    return task


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Delete a task (only creator or admin)"""
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )
    
    # Check if user has access to the task's project
    check_project_access(task.project_id, current_user.id, db)
    
    # Only creator or admin can delete
    if task.created_by != current_user.id and current_user.role.value != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only task creator or admin can delete this task"
        )
    
    db.delete(task)
    db.commit()
    
    return None


# ==================== COMMENTS ENDPOINTS ====================

@router.post("/{task_id}/comments", response_model=TaskCommentResponse, status_code=status.HTTP_201_CREATED)
def add_comment_to_task(
    task_id: int,
    comment_data: TaskCommentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Add a comment/chat message to a task"""
    # Check if task exists and user has access
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )
    
    check_project_access(task.project_id, current_user.id, db)
    
    # Create new comment
    new_comment = TaskComment(
        task_id=task_id,
        user_id=current_user.id,
        content=comment_data.content
    )
    
    db.add(new_comment)
    db.commit()
    db.refresh(new_comment)
    
    # Create notifications about the new comment:
    # - Task assignee (if any and not the commenter)
    # - Task creator (if different from commenter and assignee)
    notified_user_ids = set()
    
    if task.assigned_to and task.assigned_to != current_user.id:
        create_notification(
            db=db,
            user_id=task.assigned_to,
            notification_type=NotificationType.COMMENT_ADDED,
            message=f"New comment on task: {task.title}",
            task_id=task.id
        )
        notified_user_ids.add(task.assigned_to)
    
    if task.created_by not in notified_user_ids and task.created_by != current_user.id:
        create_notification(
            db=db,
            user_id=task.created_by,
            notification_type=NotificationType.COMMENT_ADDED,
            message=f"New comment on task you created: {task.title}",
            task_id=task.id
        )
    
    return new_comment


@router.get("/{task_id}/comments", response_model=List[TaskCommentResponse])
def get_task_comments(
    task_id: int,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get all comments for a task"""
    # Check if task exists and user has access
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )
    
    check_project_access(task.project_id, current_user.id, db)
    
    comments = db.query(TaskComment).filter(
        TaskComment.task_id == task_id
    ).order_by(TaskComment.created_at.asc()).offset(skip).limit(limit).all()
    
    return comments


@router.put("/comments/{comment_id}", response_model=TaskCommentResponse)
def update_comment(
    comment_id: int,
    comment_update: TaskCommentUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Update a comment (only by comment author)"""
    comment = db.query(TaskComment).filter(TaskComment.id == comment_id).first()
    if not comment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Comment not found"
        )
    
    # Check if user is the comment author
    if comment.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only edit your own comments"
        )
    
    comment.content = comment_update.content
    db.commit()
    db.refresh(comment)
    
    return comment


@router.delete("/comments/{comment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_comment(
    comment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Delete a comment (only by comment author or admin)"""
    comment = db.query(TaskComment).filter(TaskComment.id == comment_id).first()
    if not comment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Comment not found"
        )
    
    # Check if user is the comment author or admin
    if comment.user_id != current_user.id and current_user.role.value != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only delete your own comments"
        )
    
    db.delete(comment)
    db.commit()
    
    return None


# ==================== ATTACHMENTS ENDPOINTS ====================

@router.post("/{task_id}/attachments/file", response_model=TaskAttachmentResponse, status_code=status.HTTP_201_CREATED)
def upload_file_attachment(
    task_id: int,
    file: UploadFile = File(...),
    description: str = Form(""),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Upload a file attachment to a task"""
    # Check if task exists and user has access
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )
    
    check_project_access(task.project_id, current_user.id, db)
    
    # Validate file size (max 10MB)
    max_file_size = 10 * 1024 * 1024  # 10MB
    file.file.seek(0, 2)  # Seek to end
    file_size = file.file.tell()
    file.file.seek(0)  # Reset to beginning
    
    if file_size > max_file_size:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File size exceeds 10MB limit"
        )
    
    # Generate unique filename
    file_extension = os.path.splitext(file.filename)[1]
    unique_filename = f"{uuid4()}{file_extension}"
    file_path = os.path.join(UPLOAD_DIR, unique_filename)
    
    # Save file
    try:
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to save file: {str(e)}"
        )
    
    # Create attachment record
    new_attachment = TaskAttachment(
        task_id=task_id,
        user_id=current_user.id,
        filename=unique_filename,
        original_name=file.filename,
        file_path=file_path,
        file_size=file_size,
        file_type="file",
        description=description,
        uploaded_at=datetime.utcnow()
    )
    
    db.add(new_attachment)
    db.commit()
    db.refresh(new_attachment)
    
    return new_attachment


@router.post("/{task_id}/attachments/link", response_model=TaskAttachmentResponse, status_code=status.HTTP_201_CREATED)
def add_link_attachment(
    task_id: int,
    attachment_data: TaskAttachmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Add a link/URL attachment to a task"""
    # Check if task exists and user has access
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )
    
    check_project_access(task.project_id, current_user.id, db)
    
    if not attachment_data.file_url:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="file_url is required for link attachments"
        )
    
    # Create attachment record
    new_attachment = TaskAttachment(
        task_id=task_id,
        user_id=current_user.id,
        filename="link",
        original_name=attachment_data.file_url,
        file_url=attachment_data.file_url,
        file_type="link",
        description=attachment_data.description,
        uploaded_at=datetime.utcnow()
    )
    
    db.add(new_attachment)
    db.commit()
    db.refresh(new_attachment)
    
    return new_attachment


@router.get("/{task_id}/attachments", response_model=List[TaskAttachmentResponse])
def get_task_attachments(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get all attachments (files and links) for a task"""
    # Check if task exists and user has access
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )
    
    check_project_access(task.project_id, current_user.id, db)
    
    attachments = db.query(TaskAttachment).filter(
        TaskAttachment.task_id == task_id
    ).order_by(TaskAttachment.uploaded_at.desc()).all()
    
    return attachments


@router.get("/attachments/{attachment_id}/download")
def download_attachment(
    attachment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Download an attachment file"""
    attachment = db.query(TaskAttachment).filter(TaskAttachment.id == attachment_id).first()
    if not attachment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Attachment not found"
        )
    
    # Check if user has access to the task's project
    task = db.query(Task).filter(Task.id == attachment.task_id).first()
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )
    
    check_project_access(task.project_id, current_user.id, db)
    
    # For link attachments, redirect to the URL
    if attachment.file_type == "link" and attachment.file_url:
        return RedirectResponse(url=attachment.file_url)
    
    # For file attachments, check if file exists
    if attachment.file_type == "file" and attachment.file_path:
        if not os.path.exists(attachment.file_path):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="File not found"
            )
        
        # Read file and return as streaming response
        def generate():
            with open(attachment.file_path, "rb") as f:
                while True:
                    chunk = f.read(8192)  # Read in 8KB chunks
                    if not chunk:
                        break
                    yield chunk
        
        filename = attachment.original_name or attachment.filename or "download"
        return StreamingResponse(
            generate(),
            media_type="application/octet-stream",
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )
    
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Invalid attachment type"
    )


@router.delete("/attachments/{attachment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_attachment(
    attachment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Delete an attachment (only by uploader or admin)"""
    attachment = db.query(TaskAttachment).filter(TaskAttachment.id == attachment_id).first()
    if not attachment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Attachment not found"
        )
    
    # Check if user is the uploader or admin
    if attachment.user_id != current_user.id and current_user.role.value != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only delete your own attachments"
        )
    
    # Delete physical file if it exists
    if attachment.file_type == "file" and attachment.file_path and os.path.exists(attachment.file_path):
        try:
            os.remove(attachment.file_path)
        except Exception as e:
            print(f"Failed to delete file: {str(e)}")
    
    db.delete(attachment)
    db.commit()
    
    return None


# ==================== TASK RELATIONS ENDPOINTS ====================

@router.post("/{task_id}/relations", response_model=TaskRelationResponse, status_code=status.HTTP_201_CREATED)
def create_task_relation(
    task_id: int,
    relation_data: TaskRelationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    Create a task relationship:
    - PARENT_CHILD: Create parent-child relationship (subtasks)
    - BLOCKING: This task blocks the target task
    - RELATED: Tasks are related by context
    """
    # Check if task exists and user has access
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )
    
    check_project_access(task.project_id, current_user.id, db)
    
    # Check if related task exists
    related_task = db.query(Task).filter(Task.id == relation_data.target_task_id).first()
    if not related_task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Target task not found"
        )
    
    # Check if both tasks belong to the same project
    if task.project_id != related_task.project_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Tasks must belong to the same project"
        )
    
    # Prevent self-referencing
    if task_id == relation_data.target_task_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A task cannot be related to itself"
        )
    
    # Check if relation already exists
    existing_relation = db.execute(
        task_relationships.select().where(
            and_(
                task_relationships.c.source_task_id == task_id,
                task_relationships.c.target_task_id == relation_data.target_task_id,
                task_relationships.c.relation_type == relation_data.relation_type
            )
        )
    ).first()
    
    if existing_relation:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This relation already exists"
        )
    
    # For PARENT_CHILD relations, check for circular dependencies
    if relation_data.relation_type == TaskRelationType.PARENT_CHILD:
        if is_circular_dependency(task_id, relation_data.target_task_id, db):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This would create a circular dependency"
            )
    
    # Create relation
    db.execute(
        task_relationships.insert().values(
            source_task_id=task_id,
            target_task_id=relation_data.target_task_id,
            relation_type=relation_data.relation_type
        )
    )
    db.commit()
    
    return {
        "source_task_id": task_id,
        "target_task_id": relation_data.target_task_id,
        "relation_type": relation_data.relation_type
    }


@router.get("/{task_id}/relations", response_model=dict)
def get_task_relations(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get all task relations organized by type"""
    # Check if task exists and user has access
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )
    
    check_project_access(task.project_id, current_user.id, db)
    
    relations = _get_task_relations_helper(task_id, db)
    
    return {
        "task_id": task_id,
        "parent_tasks": [{"id": t.id, "title": t.title, "status": t.status} for t in relations['parent_tasks']],
        "child_tasks": [{"id": t.id, "title": t.title, "status": t.status} for t in relations['child_tasks']],
        "blocking_tasks": [{"id": t.id, "title": t.title, "status": t.status} for t in relations['blocking_tasks']],
        "blocked_by_tasks": [{"id": t.id, "title": t.title, "status": t.status} for t in relations['blocked_by_tasks']],
        "related_tasks": [{"id": t.id, "title": t.title, "status": t.status} for t in relations['related_tasks']]
    }


@router.delete("/{task_id}/relations/{target_task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task_relation(
    task_id: int,
    target_task_id: int,
    relation_type: TaskRelationType,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Delete a specific task relation"""
    # Check if task exists and user has access
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )
    
    check_project_access(task.project_id, current_user.id, db)
    
    # Delete the relation
    result = db.execute(
        task_relationships.delete().where(
            and_(
                task_relationships.c.source_task_id == task_id,
                task_relationships.c.target_task_id == target_task_id,
                task_relationships.c.relation_type == relation_type
            )
        )
    )
    
    if result.rowcount == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Relation not found"
        )
    
    db.commit()
    return None


# ==================== HELPER FUNCTIONS ====================

def is_circular_dependency(source_id: int, target_id: int, db: Session, visited=None) -> bool:
    """Check if creating a parent-child relation would create a circular dependency"""
    if visited is None:
        visited = set()
    
    if source_id in visited:
        return True
    
    visited.add(source_id)
    
    # Get all children of the target task
    children = db.execute(
        task_relationships.select().where(
            and_(
                task_relationships.c.source_task_id == target_id,
                task_relationships.c.relation_type == TaskRelationType.PARENT_CHILD
            )
        )
    ).fetchall()
    
    for child in children:
        if child.target_task_id == source_id:
            return True
        if is_circular_dependency(source_id, child.target_task_id, db, visited):
            return True
    
    return False


# ==================== ADDITIONAL ENDPOINTS ====================

@router.get("/{task_id}/subtasks", response_model=List[TaskResponse])
def get_task_subtasks(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get all subtasks (children) of a task"""
    # Check if task exists and user has access
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )
    
    check_project_access(task.project_id, current_user.id, db)
    
    # Get all child tasks
    child_relations = db.execute(
        task_relationships.select().where(
            and_(
                task_relationships.c.source_task_id == task_id,
                task_relationships.c.relation_type == TaskRelationType.PARENT_CHILD
            )
        )
    ).fetchall()
    
    child_task_ids = [rel.target_task_id for rel in child_relations]
    subtasks = db.query(Task).filter(Task.id.in_(child_task_ids)).all()
    
    return subtasks


@router.get("/{task_id}/blocked-tasks", response_model=List[TaskResponse])
def get_blocked_tasks(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get all tasks that are blocked by this task"""
    # Check if task exists and user has access
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )
    
    check_project_access(task.project_id, current_user.id, db)
    
    # Get all tasks blocked by this task
    blocking_relations = db.execute(
        task_relationships.select().where(
            and_(
                task_relationships.c.source_task_id == task_id,
                task_relationships.c.relation_type == TaskRelationType.BLOCKING
            )
        )
    ).fetchall()
    
    blocked_task_ids = [rel.target_task_id for rel in blocking_relations]
    blocked_tasks = db.query(Task).filter(Task.id.in_(blocked_task_ids)).all()
    
    return blocked_tasks


@router.get("/{task_id}/dependencies", response_model=List[TaskResponse])
def get_task_dependencies(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get all tasks that this task depends on (is blocked by)"""
    # Check if task exists and user has access
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )
    
    check_project_access(task.project_id, current_user.id, db)
    
    # Get all tasks that block this task
    dependency_relations = db.execute(
        task_relationships.select().where(
            and_(
                task_relationships.c.target_task_id == task_id,
                task_relationships.c.relation_type == TaskRelationType.BLOCKING
            )
        )
    ).fetchall()
    
    dependency_task_ids = [rel.source_task_id for rel in dependency_relations]
    dependencies = db.query(Task).filter(Task.id.in_(dependency_task_ids)).all()
    
    return dependencies


# ==================== TIME LOGS ENDPOINTS ====================

@router.post("/{task_id}/time-logs", response_model=TimeLogResponse, status_code=status.HTTP_201_CREATED)
def create_time_log(
    task_id: int,
    time_log_data: TimeLogCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Log time spent on a task"""
    # Check if task exists and user has access
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )
    
    check_project_access(task.project_id, current_user.id, db)
    
    # Create time log
    new_time_log = TimeLog(
        task_id=task_id,
        user_id=current_user.id,
        hours=time_log_data.hours,
        description=time_log_data.description,
        logged_at=time_log_data.logged_at or datetime.utcnow()
    )
    
    db.add(new_time_log)
    db.commit()
    db.refresh(new_time_log)
    
    return new_time_log


@router.get("/{task_id}/time-logs", response_model=List[TimeLogResponse])
def get_task_time_logs(
    task_id: int,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get all time logs for a task"""
    # Check if task exists and user has access
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )
    
    check_project_access(task.project_id, current_user.id, db)
    
    time_logs = db.query(TimeLog).filter(
        TimeLog.task_id == task_id
    ).order_by(TimeLog.logged_at.desc()).offset(skip).limit(limit).all()
    
    return time_logs


@router.delete("/time-logs/{time_log_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_time_log(
    time_log_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Delete a time log (only by creator or admin)"""
    time_log = db.query(TimeLog).filter(TimeLog.id == time_log_id).first()
    if not time_log:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Time log not found"
        )
    
    # Check if user is the creator or admin
    if time_log.user_id != current_user.id and current_user.role.value != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only delete your own time logs"
        )
    
    db.delete(time_log)
    db.commit()
    
    return None


# ==================== MEMBER TASK COUNT ENDPOINT ====================

@router.get("/member/{user_id}/count")
def get_member_task_count(
    user_id: int,
    status_filter: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get count of tasks assigned to a specific member"""
    # Check if user exists
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    # Build query
    query = db.query(func.count(Task.id)).filter(Task.assigned_to == user_id)
    
    # Apply status filter if provided
    if status_filter:
        query = query.filter(Task.status == status_filter)
    
    count = query.scalar()
    
    # Get breakdown by status
    status_breakdown = db.query(
        Task.status,
        func.count(Task.id).label('count')
    ).filter(
        Task.assigned_to == user_id
    ).group_by(Task.status).all()
    
    return {
        "user_id": user_id,
        "total_tasks": count,
        "by_status": {str(s.status.value): s.count for s in status_breakdown}
    }


# ==================== EXPORT ENDPOINTS ====================

@router.get("/export/excel")
def export_tasks_to_excel(
    project_id: Optional[int] = None,
    status_filter: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Export tasks to Excel file (streaming response, no storage)"""
    # Get all teams where user is a member
    team_memberships = db.query(TeamMember).filter(
        TeamMember.user_id == current_user.id
    ).all()
    
    team_ids = [membership.team_id for membership in team_memberships]
    
    # Get projects from those teams
    projects = db.query(Project).filter(Project.team_id.in_(team_ids)).all()
    project_ids = [project.id for project in projects]
    
    # Build query
    query = db.query(Task).filter(Task.project_id.in_(project_ids))
    
    # Apply filters
    if project_id:
        if project_id not in project_ids:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You don't have access to this project"
            )
        query = query.filter(Task.project_id == project_id)
    
    if status_filter:
        query = query.filter(Task.status == status_filter)
    
    tasks = query.all()
    
    # Get time logs for each task
    task_time_logs = {}
    for task in tasks:
        total_hours = db.query(func.sum(TimeLog.hours)).filter(
            TimeLog.task_id == task.id
        ).scalar() or 0
        task_time_logs[task.id] = total_hours
    
    # Create DataFrame
    data = []
    for task in tasks:
        assignee = db.query(User).filter(User.id == task.assigned_to).first() if task.assigned_to else None
        project = db.query(Project).filter(Project.id == task.project_id).first()
        data.append({
            "Task ID": task.id,
            "Title": task.title,
            "Description": task.description or "",
            "Project": project.name if project else "",
            "Status": task.status.value,
            "Priority": task.priority.value,
            "Assignee": assignee.username if assignee else "Unassigned",
            "Due Date": task.due_date.strftime("%Y-%m-%d") if task.due_date else "",
            "Time Logged (hrs)": task_time_logs.get(task.id, 0),
            "Created At": task.created_at.strftime("%Y-%m-%d %H:%M") if task.created_at else ""
        })
    
    df = pd.DataFrame(data)
    
    # Create Excel file in memory
    output = BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, sheet_name='Tasks', index=False)
    output.seek(0)
    
    # Return streaming response
    filename = f"tasks_export_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.xlsx"
    return StreamingResponse(
        output,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


@router.get("/export/pdf")
def export_tasks_to_pdf(
    project_id: Optional[int] = None,
    status_filter: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Export tasks to PDF file (streaming response, no storage)"""
    # Get all teams where user is a member
    team_memberships = db.query(TeamMember).filter(
        TeamMember.user_id == current_user.id
    ).all()
    
    team_ids = [membership.team_id for membership in team_memberships]
    
    # Get projects from those teams
    projects = db.query(Project).filter(Project.team_id.in_(team_ids)).all()
    project_ids = [project.id for project in projects]
    
    # Build query
    query = db.query(Task).filter(Task.project_id.in_(project_ids))
    
    # Apply filters
    if project_id:
        if project_id not in project_ids:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You don't have access to this project"
            )
        query = query.filter(Task.project_id == project_id)
    
    if status_filter:
        query = query.filter(Task.status == status_filter)
    
    tasks = query.all()
    
    # Get time logs for each task
    task_time_logs = {}
    for task in tasks:
        total_hours = db.query(func.sum(TimeLog.hours)).filter(
            TimeLog.task_id == task.id
        ).scalar() or 0
        task_time_logs[task.id] = total_hours
    
    # Create PDF in memory
    output = BytesIO()
    doc = SimpleDocTemplate(output, pagesize=landscape(letter))
    elements = []
    styles = getSampleStyleSheet()
    
    # Title
    title = Paragraph("Tasks Export Report", styles['Title'])
    elements.append(title)
    elements.append(Spacer(1, 20))
    
    # Subtitle with date
    subtitle = Paragraph(f"Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}", styles['Normal'])
    elements.append(subtitle)
    elements.append(Spacer(1, 20))
    
    # Table header
    table_data = [["ID", "Title", "Status", "Priority", "Assignee", "Due Date", "Hours"]]
    
    for task in tasks:
        assignee = db.query(User).filter(User.id == task.assigned_to).first() if task.assigned_to else None
        table_data.append([
            str(task.id),
            task.title[:30] + "..." if len(task.title) > 30 else task.title,
            task.status.value,
            task.priority.value,
            assignee.username if assignee else "Unassigned",
            task.due_date.strftime("%Y-%m-%d") if task.due_date else "-",
            str(task_time_logs.get(task.id, 0))
        ])
    
    # Create table with styling
    table = Table(table_data, repeatRows=1)
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('TEXTCOLOR', (0, 1), (-1, -1), colors.black),
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ]))
    elements.append(table)
    
    # Build PDF
    doc.build(elements)
    output.seek(0)
    
    # Return streaming response
    filename = f"tasks_export_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.pdf"
    return StreamingResponse(
        output,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )
