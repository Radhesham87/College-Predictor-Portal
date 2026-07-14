from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from io import BytesIO
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..db import Prediction, Setting, User, get_db
from ..config import settings
from ..pdf import build_pdf
from ..predictor import dataset_stats, facets, predict
from ..schemas import PredictIn

router = APIRouter(prefix="/api", tags=["predict"])


def _margins(db: Session):
    def val(key, default):
        row = db.query(Setting).filter(Setting.key == key).first()
        return float(row.value) if row else default
    return (val("safe_margin", settings.DEFAULT_SAFE_MARGIN),
            val("dream_buffer", settings.DEFAULT_DREAM_BUFFER))


@router.get("/facets")
def get_facets():
    return {**facets(), "stats": dataset_stats()}


def _run(payload: PredictIn, db: Session):
    safe_margin, dream_buffer = _margins(db)
    return predict(
        mode=payload.mode, value=payload.value,
        category=payload.category, gender=payload.gender,
        degrees=payload.degrees, statuses=payload.statuses,
        include_open=payload.include_open,
        safe_margin=safe_margin, dream_buffer=dream_buffer,
    )


@router.post("/predict")
def make_prediction(payload: PredictIn, db: Session = Depends(get_db),
                    user: User = Depends(get_current_user)):
    results = _run(payload, db)
    rec = Prediction(
        user_id=user.id, mode=payload.mode, value=payload.value,
        category=payload.category, gender=payload.gender,
        degrees=",".join(payload.degrees), statuses=",".join(payload.statuses),
        result_count=len(results),
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    summary = {"Safe": 0, "Target": 0, "Dream": 0}
    for r in results:
        summary[r["chance"]] += 1
    return {"prediction_id": rec.id, "count": len(results),
            "summary": summary, "results": results}


@router.post("/predict/pdf")
def prediction_pdf(payload: PredictIn, db: Session = Depends(get_db),
                   user: User = Depends(get_current_user)):
    results = _run(payload, db)
    if not results:
        raise HTTPException(status_code=404, detail="No eligible colleges for these inputs")
    pdf_bytes = build_pdf(
        student={"name": user.full_name},
        query=payload.model_dump(),
        results=results,
    )
    return StreamingResponse(
        BytesIO(pdf_bytes), media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=college_prediction.pdf"},
    )


@router.get("/history")
def history(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = (db.query(Prediction).filter(Prediction.user_id == user.id)
            .order_by(Prediction.created_at.desc()).limit(50).all())
    return [{
        "id": r.id, "mode": r.mode, "value": r.value, "category": r.category,
        "gender": r.gender, "degrees": r.degrees, "statuses": r.statuses,
        "result_count": r.result_count,
        "created_at": r.created_at.isoformat() if r.created_at else None,
    } for r in rows]
