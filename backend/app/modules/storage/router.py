"""Authenticated complaint-image upload, retrieval and deletion endpoints."""

from typing import List

from fastapi import APIRouter, Depends, File, Query, UploadFile
from pydantic import BaseModel, Field

from app.core.security import get_current_admin, get_current_user
from app.db.sql_models import User
from app.modules.storage.service import (
    delete_upload,
    get_upload_url,
    save_uploads,
)

router = APIRouter(prefix="/api/storage", tags=["Storage"])

_MAX_FILES = 4


class ImageReference(BaseModel):
    """A stored image URL or object key."""

    url: str = Field(..., min_length=1, max_length=2048)


@router.post("/upload")
async def upload_images(
    files: List[UploadFile] = File(...),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Upload up to four validated images and return their URLs."""
    urls = await save_uploads(files, max_files=_MAX_FILES)
    return {"urls": urls}


@router.get("/url")
async def resolve_image_url(
    key: str = Query(..., min_length=1, max_length=2048),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Return a fresh public or signed URL for an existing image."""
    return {"url": await get_upload_url(key)}


@router.delete("/upload")
async def delete_image(
    payload: ImageReference,
    current_user: User = Depends(get_current_admin),
) -> dict:
    """Delete one complaint image. Administrators only."""
    return {"deleted": await delete_upload(payload.url)}
