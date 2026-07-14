from fastapi import Depends, FastAPI, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app.database import Base, engine, get_db

app = FastAPI(title="Inspectra API")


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
