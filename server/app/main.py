from fastapi import Depends, FastAPI, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app.database import Base, engine, get_db
from routes.auth_routes import app as auth_app
from routes.analysis_routes import app as analysis_app
from routes.github_routes import app as github_app
from routes.report_routes import app as report_app
from routes.repository_routes import app as repository_app

app = FastAPI(title="Inspectra API")
app.mount("/auth", auth_app)
app.mount("/repositories", repository_app)
app.mount("/github", github_app)
app.mount("/analysis", analysis_app)
app.mount("/reports", report_app)


@app.on_event("startup")
def startup_event():
    try:
        Base.metadata.create_all(engine)
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except OperationalError as exc:
        raise RuntimeError(
            "Database connectivity failed. Check DATABASE_URL and database availability."
        ) from exc


@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.get("/db-test")
def db_test(db=Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        return {"database": "connected"}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
