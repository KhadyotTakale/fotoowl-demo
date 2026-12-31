"""API endpoints."""

from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="AI Wedding Album Maker")


class Health(BaseModel):
    status: Literal["ok"] = "ok"


@app.get("/health")
def health() -> Health:
    """Tell the frontend that the backend is running."""
    return Health()
