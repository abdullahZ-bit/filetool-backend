import os
import uuid

from PIL import Image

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


router = APIRouter(
    prefix="/image",
    tags=["Image Tools"]
)


# ============================================================
# SETTINGS
# ============================================================

IMAGE_OUTPUT_DIR = "image_outputs"

os.makedirs(
    IMAGE_OUTPUT_DIR,
    exist_ok=True
)


MAX_FILE_SIZE = 50 * 1024 * 1024  # 50 MB


ALLOWED_IMAGE_TYPES = {
    "image/jpeg",
    "image/png",
    "image/webp",
}


# ============================================================
# IMAGE COMPRESSION
# ============================================================

@router.post("/compress")
async def compress_image(
    file: UploadFile = File(...),

    current_user: models.User = Depends(
        get_current_user
    ),

    db: Session = Depends(get_db)
):

    # --------------------------------------------------------
    # Validate file type
    # --------------------------------------------------------

    if file.content_type not in ALLOWED_IMAGE_TYPES:

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only JPG, PNG and WEBP images are supported."
        )


    # --------------------------------------------------------
    # Validate filename
    # --------------------------------------------------------

    if not file.filename:

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Filename is required."
        )


    # --------------------------------------------------------
    # Read file
    # --------------------------------------------------------

    file_data = await file.read()


    # --------------------------------------------------------
    # Validate size
    # --------------------------------------------------------

    if len(file_data) > MAX_FILE_SIZE:

        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Image size cannot exceed 50 MB."
        )


    # --------------------------------------------------------
    # Generate temporary input file
    # --------------------------------------------------------

    input_filename = (
        f"{uuid.uuid4().hex}_{file.filename}"
    )

    input_path = os.path.join(
        IMAGE_OUTPUT_DIR,
        input_filename
    )


    # --------------------------------------------------------
    # Save input temporarily
    # --------------------------------------------------------

    with open(
        input_path,
        "wb"
    ) as buffer:

        buffer.write(file_data)


    try:

        # ----------------------------------------------------
        # Open image
        # ----------------------------------------------------

        image = Image.open(input_path)


        # ----------------------------------------------------
        # Convert image to RGB
        #
        # Required when saving PNG/WebP as JPEG
        # ----------------------------------------------------

        if image.mode in (
            "RGBA",
            "LA",
            "P",
        ):

            background = Image.new(
                "RGB",
                image.size,
                "white"
            )

            if image.mode == "P":

                image = image.convert("RGBA")

            background.paste(
                image,
                mask=image.getchannel("A")
                if image.mode == "RGBA"
                else None
            )

            image = background

        else:

            image = image.convert("RGB")


        # ----------------------------------------------------
        # Output filename
        # ----------------------------------------------------

        output_filename = (
            f"{uuid.uuid4().hex}_compressed.jpg"
        )

        output_path = os.path.join(
            IMAGE_OUTPUT_DIR,
            output_filename
        )


        # ----------------------------------------------------
        # Compress
        # ----------------------------------------------------

        image.save(
            output_path,
            format="JPEG",
            quality=70,
            optimize=True
        )


        # ----------------------------------------------------
        # File sizes
        # ----------------------------------------------------

        original_size = len(file_data)

        compressed_size = os.path.getsize(
            output_path
        )


        # ----------------------------------------------------
        # Calculate compression percentage
        # ----------------------------------------------------

        if original_size > 0:

            compression_percentage = round(
                (
                    1
                    - (
                        compressed_size
                        / original_size
                    )
                )
                * 100,
                2
            )

        else:

            compression_percentage = 0


        return {

            "message": "Image compressed successfully",

            "original_filename":
                file.filename,

            "output_filename":
                output_filename,

            "original_size":
                original_size,

            "compressed_size":
                compressed_size,

            "compression_percentage":
                compression_percentage,

            "download_url":
                f"/image/download/{output_filename}"
        }


    except Exception as error:

        # Remove failed input
        if os.path.exists(input_path):

            os.remove(input_path)


        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unable to process image: {str(error)}"
        )


    finally:

        # Remove temporary input
        if os.path.exists(input_path):

            try:

                os.remove(input_path)

            except OSError:

                pass


# ============================================================
# DOWNLOAD COMPRESSED IMAGE
# ============================================================

@router.get(
    "/download/{filename}"
)
def download_compressed_image(
    filename: str,

    current_user: models.User = Depends(
        get_current_user
    )
):

    file_path = os.path.join(
        IMAGE_OUTPUT_DIR,
        filename
    )


    # --------------------------------------------------------
    # Security check
    # --------------------------------------------------------

    if not os.path.abspath(file_path).startswith(
        os.path.abspath(IMAGE_OUTPUT_DIR)
    ):

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid filename."
        )


    # --------------------------------------------------------
    # Check file
    # --------------------------------------------------------

    if not os.path.exists(file_path):

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Compressed image not found."
        )


    return FileResponse(

        path=file_path,

        media_type="image/jpeg",

        filename=filename
    )