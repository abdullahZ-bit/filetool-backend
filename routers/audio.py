import os
import uuid
import shutil
import subprocess
FFMPEG_PATH = r"D:\Freelancing\trash]\ffmpeg-9.0-essentials_build\ffmpeg-9.0-essentials_build\bin\ffmpeg.exe"
from fastapi import (
    APIRouter,
    Depends,
    UploadFile,
    File,
    HTTPException,
    status,
)

from fastapi.responses import FileResponse

import models
from dependencies import get_current_user


router = APIRouter(
    prefix="/audio",
    tags=["Audio Tools"]
)


# ============================================================
# SETTINGS
# ============================================================

AUDIO_OUTPUT_DIR = "audio_outputs"

os.makedirs(
    AUDIO_OUTPUT_DIR,
    exist_ok=True
)


MAX_FILE_SIZE = 50 * 1024 * 1024  # 50 MB


ALLOWED_AUDIO_TYPES = {
    "audio/mpeg",
    "audio/wav",
    "audio/x-wav",
    "audio/mp4",
    "audio/aac",
    "audio/ogg",
    "audio/flac",
}


# ============================================================
# AUDIO COMPRESSION
# ============================================================

@router.post("/compress")
async def compress_audio(
    file: UploadFile = File(...),

    current_user: models.User = Depends(
        get_current_user
    )
):

    # --------------------------------------------------------
    # Validate file type
    # --------------------------------------------------------

    if file.content_type not in ALLOWED_AUDIO_TYPES:

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Only MP3, WAV, M4A, AAC, OGG and FLAC "
                "audio files are supported."
            )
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
            detail="Audio file size cannot exceed 50 MB."
        )


    # --------------------------------------------------------
    # Check FFmpeg
    # --------------------------------------------------------

    FFMPEG_PATH = r"D:\Freelancing\trash]\ffmpeg-9.0-essentials_build\ffmpeg-9.0-essentials_build\bin\ffmpeg.exe"

    # --------------------------------------------------------
    # Temporary input filename
    # --------------------------------------------------------

    input_filename = (
        f"{uuid.uuid4().hex}_{file.filename}"
    )

    input_path = os.path.join(
        AUDIO_OUTPUT_DIR,
        input_filename
    )


    # --------------------------------------------------------
    # Output filename
    # --------------------------------------------------------

    output_filename = (
        f"{uuid.uuid4().hex}_compressed.mp3"
    )

    output_path = os.path.join(
        AUDIO_OUTPUT_DIR,
        output_filename
    )


    # --------------------------------------------------------
    # Save input
    # --------------------------------------------------------

    with open(
        input_path,
        "wb"
    ) as buffer:

        buffer.write(file_data)


    try:

        # ----------------------------------------------------
        # FFmpeg compression
        # ----------------------------------------------------

        command = [
            FFMPEG_PATH,

            "-y",

            "-i",
            input_path,

            "-vn",

            "-codec:a",
            "libmp3lame",

            "-b:a",
            "96k",

            output_path,
        ]


        result = subprocess.run(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=300
        )


        # ----------------------------------------------------
        # Check FFmpeg result
        # ----------------------------------------------------

        if result.returncode != 0:

            error_message = (
                result.stderr[-1000:]
                if result.stderr
                else "Unknown FFmpeg error."
            )

            raise RuntimeError(
                f"FFmpeg failed: {error_message}"
            )


        # ----------------------------------------------------
        # Verify output
        # ----------------------------------------------------

        if not os.path.exists(output_path):

            raise RuntimeError(
                "FFmpeg did not create the compressed audio file."
            )


        compressed_size = os.path.getsize(
            output_path
        )

        original_size = len(file_data)


        if compressed_size == 0:

            raise RuntimeError(
                "The compressed audio file is empty."
            )


        # ----------------------------------------------------
        # Calculate compression percentage
        # ----------------------------------------------------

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


        return {

            "message":
                "Audio compressed successfully",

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
                f"/audio/download/{output_filename}"
        }


    except subprocess.TimeoutExpired:

        raise HTTPException(
            status_code=status.HTTP_408_REQUEST_TIMEOUT,
            detail="Audio compression timed out."
        )


    except Exception as error:

        # Remove failed output
        if os.path.exists(output_path):

            try:
                os.remove(output_path)

            except OSError:
                pass


        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unable to compress audio: {str(error)}"
        )


    finally:

        # Remove temporary input
        if os.path.exists(input_path):

            try:
                os.remove(input_path)

            except OSError:
                pass


# ============================================================
# DOWNLOAD COMPRESSED AUDIO
# ============================================================

@router.get(
    "/download/{filename}"
)
def download_compressed_audio(

    filename: str,

    current_user: models.User = Depends(
        get_current_user
    )
):

    file_path = os.path.join(
        AUDIO_OUTPUT_DIR,
        filename
    )


    # --------------------------------------------------------
    # Security check
    # --------------------------------------------------------

    output_directory = os.path.abspath(
        AUDIO_OUTPUT_DIR
    )

    absolute_file_path = os.path.abspath(
        file_path
    )


    if not absolute_file_path.startswith(
        output_directory + os.sep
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
            detail="Compressed audio not found."
        )


    return FileResponse(

        path=file_path,

        media_type="audio/mpeg",

        filename=filename
    )