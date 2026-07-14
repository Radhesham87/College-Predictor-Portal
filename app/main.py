import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .auth import hash_password
from .config import settings
from .db import SessionLocal, User, init_db
from .predictor import load_data
from .routers import admin_router, auth_router, predict_router

app = FastAPI(title=settings.APP_NAME, version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_credentials=True,
    allow_methods=["*"], allow_headers=["*"],
)

app.include_router(auth_router.router)
app.include_router(predict_router.router)
app.include_router(admin_router.router)


@app.on_event("startup")
def startup():
    init_db()
    # Seed first admin if none exists
    db = SessionLocal()
    try:
        if not db.query(User).filter(User.role == "admin").first():
            db.add(User(
                full_name="Administrator",
                email=settings.ADMIN_EMAIL,
                hashed_password=hash_password(settings.ADMIN_PASSWORD),
                role="admin", is_active=True, is_approved=True,
            ))
            db.commit()
    finally:
        db.close()
    # Warm the cutoff data cache
    try:
        load_data()
    except Exception as e:
        print(f"[warn] could not preload cutoff data: {e}")


@app.get("/api/health")
def health():
    return {"status": "ok", "app": settings.APP_NAME}


# ---- Serve the static single-page frontend ----
STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
def index():
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))
