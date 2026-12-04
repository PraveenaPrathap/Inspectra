from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Notification, User
from services.auth_service import get_current_user, utc_now

router = APIRouter()


def response(item: Notification) -> dict:
    return {"notification_id": str(item.id), "type": item.notification_type, "title": item.title, "message": item.message, "link": item.link, "read_at": item.read_at, "created_at": item.created_at}


@router.get("")
def list_notifications(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    items = db.query(Notification).filter(Notification.user_id == current_user.user_id).order_by(Notification.created_at.desc()).limit(100).all()
    return {"items": [response(item) for item in items]}


@router.post("/{notification_id}/read")
def mark_read(notification_id: UUID, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    item = db.query(Notification).filter(Notification.id == notification_id, Notification.user_id == current_user.user_id).first()
    if not item: raise HTTPException(status_code=404, detail="Notification not found")
    item.read_at = item.read_at or utc_now(); db.commit(); db.refresh(item)
    return response(item)
