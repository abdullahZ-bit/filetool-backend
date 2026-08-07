# import os
# import uuid
# from datetime import datetime, timezone, timedelta

# from fastapi import (
#     APIRouter,
#     Depends,
#     UploadFile,
#     File,
#     HTTPException,
#     status,
# )
# from fastapi.responses import FileResponse
# from bson import ObjectId

# from dependencies import get_current_user
# from models import files_collection
# from schemas import FileResponse as FileResponseSchema


# router = APIRouter(
#     prefix="/files",
#     tags=["Files"]
# )


# # ============================================================
# # TEMPORARY STORAGE
# # ============================================================

# TEMP_UPLOAD_DIR = "temp_uploads"

# os.makedirs(TEMP_UPLOAD_DIR, exist_ok=True)


# # Files automatically expire after 1 hour
# FILE_EXPIRATION_HOURS = 1


# # ============================================================
# # ALLOWED FILE TYPES
# # ============================================================

# ALLOWED_TYPES = {
#     "application/pdf",
#     "image/jpeg",
#     "image/png",
#     "image/webp",
#     "audio/mpeg",
#     "audio/wav",
#     "audio/x-wav",
#     "video/mp4",
#     "video/webm",
#     "video/quicktime",
# }


# # ============================================================
# # MAX FILE SIZE
# # ============================================================

# MAX_FILE_SIZE = 50 * 1024 * 1024  # 50 MB


# # ============================================================
# # CLEANUP EXPIRED FILES
# # ============================================================

# def cleanup_expired_files():

#     now = datetime.now(timezone.utc)

#     expired_files = files_collection.find({
#         "expires_at": {
#             "$lte": now
#         }
#     })

#     for file_document in expired_files:

#         file_path = file_document.get("file_path")

#         # Delete physical file
#         if file_path and os.path.exists(file_path):
#             try:
#                 os.remove(file_path)
#             except OSError:
#                 pass

#         # Delete MongoDB metadata
#         files_collection.delete_one({
#             "_id": file_document["_id"]
#         })


# # ============================================================
# # UPLOAD FILE
# # ============================================================

# @router.post(
#     "/upload",
#     response_model=FileResponseSchema,
#     status_code=status.HTTP_201_CREATED
# )
# async def upload_file(
#     file: UploadFile = File(...),
#     current_user: dict = Depends(get_current_user)
# ):

#     # Clean expired files before processing new upload
#     cleanup_expired_files()

#     # Validate file type
#     if file.content_type not in ALLOWED_TYPES:
#         raise HTTPException(
#             status_code=status.HTTP_400_BAD_REQUEST,
#             detail="File type is not supported"
#         )

#     # Read file
#     file_data = await file.read()

#     # Validate file size
#     if len(file_data) > MAX_FILE_SIZE:
#         raise HTTPException(
#             status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
#             detail="File size cannot exceed 50 MB"
#         )

#     # Generate unique filename
#     file_extension = os.path.splitext(
#         file.filename
#     )[1]

#     stored_filename = (
#         f"{uuid.uuid4().hex}{file_extension}"
#     )

#     file_path = os.path.join(
#         TEMP_UPLOAD_DIR,
#         stored_filename
#     )

#     # Save physical file
#     with open(file_path, "wb") as buffer:
#         buffer.write(file_data)

#     # Calculate expiration
#     uploaded_at = datetime.now(timezone.utc)

#     expires_at = (
#         uploaded_at
#         + timedelta(hours=FILE_EXPIRATION_HOURS)
#     )

#     # Create metadata
#     file_document = {
#         "user_id": current_user["_id"],
#         "original_filename": file.filename,
#         "stored_filename": stored_filename,
#         "content_type": file.content_type,
#         "size": len(file_data),
#         "file_path": file_path,
#         "uploaded_at": uploaded_at,
#         "expires_at": expires_at,
#     }

#     # Save metadata to MongoDB
#     result = files_collection.insert_one(
#         file_document
#     )

#     return {
#         "id": str(result.inserted_id),
#         "original_filename": file.filename,
#         "stored_filename": stored_filename,
#         "content_type": file.content_type,
#         "size": len(file_data),
#         "uploaded_at": uploaded_at.isoformat(),
#         "expires_at": expires_at.isoformat(),
#     }


# # ============================================================
# # LIST CURRENT USER'S FILES
# # ============================================================

# @router.get("/")
# def get_my_files(
#     current_user: dict = Depends(get_current_user)
# ):

#     # Remove expired files first
#     cleanup_expired_files()

#     files = files_collection.find({
#         "user_id": current_user["_id"]
#     })

#     result = []

#     for file in files:

#         result.append({
#             "id": str(file["_id"]),
#             "original_filename": file["original_filename"],
#             "stored_filename": file["stored_filename"],
#             "content_type": file["content_type"],
#             "size": file["size"],
#             "uploaded_at": file["uploaded_at"].isoformat(),
#             "expires_at": file["expires_at"].isoformat(),
#         })

#     return result


# # ============================================================
# # DOWNLOAD FILE
# # ============================================================

# @router.get("/{file_id}/download")
# def download_file(
#     file_id: str,
#     current_user: dict = Depends(get_current_user)
# ):

#     # Clean expired files first
#     cleanup_expired_files()

#     # Validate MongoDB ObjectId
#     if not ObjectId.is_valid(file_id):
#         raise HTTPException(
#             status_code=status.HTTP_404_NOT_FOUND,
#             detail="File not found"
#         )

#     # Find file AND verify ownership
#     file_document = files_collection.find_one({
#         "_id": ObjectId(file_id),
#         "user_id": current_user["_id"]
#     })

#     if not file_document:
#         raise HTTPException(
#             status_code=status.HTTP_404_NOT_FOUND,
#             detail="File not found"
#         )

#     file_path = file_document["file_path"]

#     # Make sure physical file still exists
#     if not os.path.exists(file_path):
#         raise HTTPException(
#             status_code=status.HTTP_404_NOT_FOUND,
#             detail="Physical file not found"
#         )

#     return FileResponse(
#         path=file_path,
#         media_type=file_document["content_type"],
#         filename=file_document["original_filename"]
#     )
import os
import uuid

from datetime import datetime, timezone, timedelta

from fastapi import (
    APIRouter,
    Depends,
    UploadFile,
    File,
    HTTPException,
    status,
)

from fastapi.responses import FileResponse

from sqlalchemy.orm import Session

import models

from database import get_db

from dependencies import get_current_user

from schemas import FileResponse as FileResponseSchema


router = APIRouter(
    prefix="/files",
    tags=["Files"]
)


# ============================================================
# TEMPORARY STORAGE
# ============================================================

TEMP_UPLOAD_DIR = "temp_uploads"

os.makedirs(
    TEMP_UPLOAD_DIR,
    exist_ok=True
)


# Files automatically expire after 1 hour
FILE_EXPIRATION_HOURS = 1


# ============================================================
# ALLOWED FILE TYPES
# ============================================================

ALLOWED_TYPES = {
    "application/pdf",
    "image/jpeg",
    "image/png",
    "image/webp",
    "audio/mpeg",
    "audio/wav",
    "audio/x-wav",
    "video/mp4",
    "video/webm",
    "video/quicktime",
}


# ============================================================
# MAX FILE SIZE
# ============================================================

MAX_FILE_SIZE = 50 * 1024 * 1024  # 50 MB


# ============================================================
# CLEANUP EXPIRED FILES
# ============================================================

def cleanup_expired_files(
    db: Session
):

    now = datetime.now(timezone.utc)

    expired_files = (
        db.query(models.File)
        .filter(models.File.expires_at <= now)
        .all()
    )

    for file_record in expired_files:

        file_path = file_record.file_path

        # Delete physical file
        if file_path and os.path.exists(file_path):

            try:
                os.remove(file_path)

            except OSError:
                pass

        # Delete SQLite metadata
        db.delete(file_record)

    db.commit()


# ============================================================
# UPLOAD FILE
# ============================================================

@router.post(
    "/upload",
    response_model=FileResponseSchema,
    status_code=status.HTTP_201_CREATED
)
async def upload_file(
    file: UploadFile = File(...),

    current_user: models.User = Depends(
        get_current_user
    ),

    db: Session = Depends(get_db)
):

    # Clean expired files
    cleanup_expired_files(db)

    # Validate file type
    if file.content_type not in ALLOWED_TYPES:

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File type is not supported"
        )

    # Validate filename
    if not file.filename:

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Filename is required"
        )

    # Read file
    file_data = await file.read()

    # Validate file size
    if len(file_data) > MAX_FILE_SIZE:

        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="File size cannot exceed 50 MB"
        )

    # Generate unique filename
    file_extension = os.path.splitext(
        file.filename
    )[1]

    stored_filename = (
        f"{uuid.uuid4().hex}{file_extension}"
    )

    file_path = os.path.join(
        TEMP_UPLOAD_DIR,
        stored_filename
    )

    # Save physical file
    with open(
        file_path,
        "wb"
    ) as buffer:

        buffer.write(file_data)

    # Calculate timestamps
    uploaded_at = datetime.now(timezone.utc)

    expires_at = (
        uploaded_at
        + timedelta(
            hours=FILE_EXPIRATION_HOURS
        )
    )

    # Create SQLite record
    file_record = models.File(

        original_filename=file.filename,

        stored_filename=stored_filename,

        content_type=file.content_type,

        size=len(file_data),

        file_path=file_path,

        uploaded_at=uploaded_at,

        expires_at=expires_at,

        user_id=current_user.id
    )

    db.add(file_record)

    db.commit()

    db.refresh(file_record)

    return {
        "id": file_record.id,

        "original_filename":
            file_record.original_filename,

        "stored_filename":
            file_record.stored_filename,

        "content_type":
            file_record.content_type,

        "size":
            file_record.size,

        "uploaded_at":
            file_record.uploaded_at.isoformat(),

        "expires_at":
            file_record.expires_at.isoformat(),
    }


# ============================================================
# LIST CURRENT USER'S FILES
# ============================================================

@router.get(
    "/",
    response_model=list[FileResponseSchema]
)
def get_my_files(

    current_user: models.User = Depends(
        get_current_user
    ),

    db: Session = Depends(get_db)
):

    # Remove expired files
    cleanup_expired_files(db)

    files = (
        db.query(models.File)
        .filter(
            models.File.user_id == current_user.id
        )
        .all()
    )

    result = []

    for file_record in files:

        result.append({

            "id": file_record.id,

            "original_filename":
                file_record.original_filename,

            "stored_filename":
                file_record.stored_filename,

            "content_type":
                file_record.content_type,

            "size":
                file_record.size,

            "uploaded_at":
                file_record.uploaded_at.isoformat(),

            "expires_at":
                file_record.expires_at.isoformat(),
        })

    return result


# ============================================================
# DOWNLOAD FILE
# ============================================================

@router.get(
    "/{file_id}/download"
)
def download_file(

    file_id: int,

    current_user: models.User = Depends(
        get_current_user
    ),

    db: Session = Depends(get_db)
):

    # Clean expired files
    cleanup_expired_files(db)

    # Find file and verify ownership
    file_record = (
        db.query(models.File)
        .filter(
            models.File.id == file_id,
            models.File.user_id == current_user.id
        )
        .first()
    )

    if not file_record:

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="File not found"
        )

    file_path = file_record.file_path

    # Make sure physical file exists
    if not os.path.exists(file_path):

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Physical file not found"
        )

    return FileResponse(

        path=file_path,

        media_type=file_record.content_type,

        filename=file_record.original_filename
    )