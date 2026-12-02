"""Authenticated multipart upload endpoint."""

from typing import List

from fastapi import APIRouter, Depends, File, UploadFile

from app.core.security import get_current_user
from app.db.sql_models import User
from app.modules.storage.service import save_uploads

router = APIRouter(prefix="/api/storage", tags=["Storage"])

_MAX_FILES = 4


@router.post("/upload")
async def upload_images(
    files: List[UploadFile] = File(...),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Upload up to four validated images and return their public URLs."""
    urls = await save_uploads(files, max_files=_MAX_FILES)
    return {"urls": urls}
