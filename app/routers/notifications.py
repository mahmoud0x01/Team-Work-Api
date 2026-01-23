
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List, Optional
from app.core.database import get_db
from app.core.dependencies import get_current_active_user
from app.models.user import User
from app.models.notification import Notification, NotificationType
from app.schemas.notification import NotificationResponse, NotificationListResponse

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get("/", response_model=NotificationListResponse)
def get_notifications(
    skip: int = 0,
    limit: int = 50,
    mark_as_read: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    Get notifications for current user.
    
    - mark_as_read: If true, marks all returned notifications as read (or deletes them)
      so frontend doesn't receive them twice on next fetch
    """
    # Get notifications for user
    notifications = db.query(Notification).filter(
        Notification.user_id == current_user.id
    ).order_by(Notification.created_at.desc()).offset(skip).limit(limit).all()
    
    # Get counts
    total_count = db.query(func.count(Notification.id)).filter(
        Notification.user_id == current_user.id
    ).scalar()
    
    unread_count = db.query(func.count(Notification.id)).filter(
        Notification.user_id == current_user.id,
        Notification.is_read == False
    ).scalar()
    
    # If mark_as_read is true, delete/mark the returned notifications
    if mark_as_read and notifications:
        notification_ids = [n.id for n in notifications]
        db.query(Notification).filter(
            Notification.id.in_(notification_ids)
        ).delete(synchronize_session=False)
        db.commit()
    
    return {
        "notifications": notifications,
        "total_count": total_count,
        "unread_count": unread_count
    }


@router.get("/unread-count")
def get_unread_count(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get count of unread notifications for current user"""
    unread_count = db.query(func.count(Notification.id)).filter(
        Notification.user_id == current_user.id,
        Notification.is_read == False
    ).scalar()
    
    return {"unread_count": unread_count}


@router.delete("/{notification_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_notification(
    notification_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Delete a specific notification"""
    notification = db.query(Notification).filter(
        Notification.id == notification_id,
        Notification.user_id == current_user.id
    ).first()
    
    if not notification:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found"
        )
    
    db.delete(notification)
    db.commit()
    
    return None


@router.delete("/", status_code=status.HTTP_204_NO_CONTENT)
def clear_all_notifications(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Clear all notifications for current user"""
    db.query(Notification).filter(
        Notification.user_id == current_user.id
    ).delete(synchronize_session=False)
    db.commit()
    
    return None


@router.patch("/{notification_id}/read", response_model=NotificationResponse)
def mark_notification_as_read(
    notification_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Mark a specific notification as read"""
    notification = db.query(Notification).filter(
        Notification.id == notification_id,
        Notification.user_id == current_user.id
    ).first()
    
    if not notification:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found"
        )
    
    notification.is_read = True
    db.commit()
    db.refresh(notification)
    
    return notification


# ==================== HELPER FUNCTION FOR CREATING NOTIFICATIONS ====================

def create_notification(
    db: Session,
    user_id: int,
    notification_type: NotificationType,
    message: str,
    task_id: Optional[int] = None
) -> Notification:
    """Helper function to create a notification"""
    notification = Notification(
        user_id=user_id,
        type=notification_type,
        message=message,
        task_id=task_id
    )
    db.add(notification)
    db.commit()
    db.refresh(notification)
    return notification
