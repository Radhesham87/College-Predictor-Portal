import os
import shutil

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..auth import require_admin
from ..db import Prediction, Setting, User, get_db
from ..predictor import data_path, dataset_stats, facets, load_data
from ..schemas import UserOut

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.get("/stats")
def admin_stats(db: Session = Depends(get_db), _: User = Depends(require_admin)):
    total_users = db.query(func.count(User.id)).scalar()
    pending = db.query(func.count(User.id)).filter(User.is_approved == False, User.role == "user").scalar()  # noqa: E712
    total_pred = db.query(func.count(Prediction.id)).scalar()
    by_cat = dict(db.query(Prediction.category, func.count(Prediction.id))
                  .group_by(Prediction.category).all())
    return {
        "total_users": total_users, "pending_users": pending,
        "total_predictions": total_pred, "predictions_by_category": by_cat,
        "dataset": dataset_stats(),
    }


@router.get("/users", response_model=list[UserOut])
def list_users(db: Session = Depends(get_db), _: User = Depends(require_admin)):
    return db.query(User).order_by(User.created_at.desc()).all()


@router.post("/users/{user_id}/approve")
def approve_user(user_id: int, approve: bool = True,
                 db: Session = Depends(get_db), _: User = Depends(require_admin)):
    u = db.query(User).get(user_id)
    if not u:
        raise HTTPException(404, "User not found")
    u.is_approved = approve
    db.commit()
    return {"ok": True, "is_approved": u.is_approved}


@router.post("/users/{user_id}/active")
def set_active(user_id: int, active: bool = True,
               db: Session = Depends(get_db), _: User = Depends(require_admin)):
    u = db.query(User).get(user_id)
    if not u:
        raise HTTPException(404, "User not found")
    u.is_active = active
    db.commit()
    return {"ok": True, "is_active": u.is_active}


@router.delete("/users/{user_id}")
def delete_user(user_id: int, db: Session = Depends(get_db),
                admin: User = Depends(require_admin)):
    u = db.query(User).get(user_id)
    if not u:
        raise HTTPException(404, "User not found")
    if u.id == admin.id:
        raise HTTPException(400, "You cannot delete yourself")
    db.delete(u)
    db.commit()
    return {"ok": True}


@router.get("/settings")
def get_settings(db: Session = Depends(get_db), _: User = Depends(require_admin)):
    rows = {s.key: s.value for s in db.query(Setting).all()}
    return {"safe_margin": rows.get("safe_margin", "25"),
            "dream_buffer": rows.get("dream_buffer", "15")}


@router.post("/settings")
def update_settings(safe_margin: float, dream_buffer: float,
                    db: Session = Depends(get_db), _: User = Depends(require_admin)):
    for k, v in {"safe_margin": safe_margin, "dream_buffer": dream_buffer}.items():
        row = db.query(Setting).get(k)
        if row:
            row.value = str(v)
        else:
            db.add(Setting(key=k, value=str(v)))
    db.commit()
    return {"ok": True, "safe_margin": safe_margin, "dream_buffer": dream_buffer}


@router.post("/upload-cutoff")
def upload_cutoff(file: UploadFile = File(...), _: User = Depends(require_admin)):
    if not file.filename.lower().endswith(".xlsx"):
        raise HTTPException(400, "Only .xlsx files are supported")
    target = data_path()
    backup = target + ".bak"
    if os.path.exists(target):
        shutil.copyfile(target, backup)          # simple one-step rollback
    with open(target, "wb") as f:
        shutil.copyfileobj(file.file, f)
    try:
        load_data(force=True)
        facets.cache_clear()
    except Exception as e:
        if os.path.exists(backup):
            shutil.copyfile(backup, target)
            load_data(force=True)
        raise HTTPException(400, f"Invalid workbook, rolled back: {e}")
    return {"ok": True, "dataset": dataset_stats()}
