import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI

from api import db

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = REPO_ROOT / "data" / "routes.db"


def db_path() -> Path:
    """Where the database lives: $ROUTES_DB if set, otherwise data/routes.db in the repo."""
    return Path(os.environ.get("ROUTES_DB", DEFAULT_DB_PATH))


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Runs once at server startup (before `yield`) and once at shutdown (after it)."""
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)

    conn = db.connect(path)
    try:
        db.init_schema(conn)  # creates the file and tables on first run; no-op afterwards
    finally:
        conn.close()

    app.state.db_path = path  # routes open their own short-lived connection to this
    yield


app = FastAPI(
    title="Route Visualiser",
    description="Paris-style traceroute history as a graph",
    lifespan=lifespan,
)


@app.get("/")
async def root():
    return {"message": "Hello World"}
