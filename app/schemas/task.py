
from typing import Optional, List
from pydantic import BaseModel, HttpUrl, validator, Field
from app.models.task import TaskStatus, TaskPriority, TaskRelationType
from datetime import datetime

# Base schemas
class TaskBase(BaseModel):
    title: str = Field(..., description="Task title", example="Implement login feature")
    description: Optional[str] = Field(None, description="Task description", example="Add OAuth2 authentication")
    project_id: int = Field(..., description="ID of the project this task belongs to", example=1)
    assigned_to: Optional[int] = Field(None, description="User ID of the assignee", example=2)
    priority: Optional[TaskPriority] = Field(TaskPriority.MEDIUM, description="Task priority level")
    status: Optional[TaskStatus] = Field(TaskStatus.NEW, description="Current task status")
    due_date: Optional[datetime] = Field(None, description="Due date for the task", example="2025-12-31T23:59:59")

class TaskCreate(TaskBase):
    """Create a new task"""
    pass

class TaskUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    assigned_to: Optional[int] = None
    priority: Optional[TaskPriority] = None
    status: Optional[TaskStatus] = None
    due_date: Optional[datetime] = None

class TaskResponse(TaskBase):
    id: int
    created_by: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True

# Comment schemas
class TaskCommentBase(BaseModel):
    content: str

class TaskCommentCreate(TaskCommentBase):
    pass

class TaskCommentUpdate(BaseModel):
    content: str

class TaskCommentResponse(TaskCommentBase):
    id: int
    task_id: int
    user_id: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True

# Attachment schemas
class TaskAttachmentBase(BaseModel):
    description: Optional[str] = None

class TaskAttachmentCreate(TaskAttachmentBase):
    file_url: Optional[str] = None  # For links

class TaskAttachmentResponse(TaskAttachmentBase):
    id: int
    task_id: int
    user_id: int
    filename: str
    original_name: str
    file_path: Optional[str] = None
    file_url: Optional[str] = None
    file_size: Optional[int] = None
    file_type: Optional[str] = None
    uploaded_at: datetime

    class Config:
        from_attributes = True

# Task Relation schemas
class TaskRelationCreate(BaseModel):
    """Create a relationship between two tasks"""
    target_task_id: int = Field(..., description="ID of the related task", example=2)
    relation_type: TaskRelationType = Field(..., description="Type of relation: parent_child, blocking, or related")

class TaskRelationResponse(BaseModel):
    source_task_id: int
    target_task_id: int
    relation_type: TaskRelationType

    class Config:
        from_attributes = True

# Detailed task response with all related data
class TaskDetailResponse(TaskResponse):
    comments: List[TaskCommentResponse] = []
    attachments: List[TaskAttachmentResponse] = []
    parent_tasks: List[TaskResponse] = []
    child_tasks: List[TaskResponse] = []
    blocking_tasks: List[TaskResponse] = []
    blocked_by_tasks: List[TaskResponse] = []
    related_tasks: List[TaskResponse] = []

    class Config:
        from_attributes = True
