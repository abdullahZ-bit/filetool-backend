import os
import uuid
from PIL import Image
from io import BytesIO
#from io import BytesIO

from pypdf import PdfReader, PdfWriter

from docx import Document
from docx.shared import Pt
# import os
# import uuid

from pypdf import PdfReader

from fastapi import (
    APIRouter,
    Depends,
    UploadFile,
    File,
    HTTPException,
    status,
)

from fastapi.responses import FileResponse

from pypdf import PdfReader, PdfWriter

from dependencies import get_current_user


router = APIRouter(
    prefix="/pdf",
    tags=["PDF Tools"]
)


# ============================================================
# SETTINGS
# ============================================================

PDF_OUTPUT_DIR = "pdf_outputs"

os.makedirs(
    PDF_OUTPUT_DIR,
    exist_ok=True
)

MAX_FILE_SIZE = 50 * 1024 * 1024  # 50 MB


# ============================================================
# PDF VALIDATION
# ============================================================

async def read_pdf_file(
    file: UploadFile
):
    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Filename is required."
        )

    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF files are supported."
        )

    file_data = await file.read()

    if len(file_data) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="PDF size cannot exceed 50 MB."
        )

    if not file_data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The uploaded PDF is empty."
        )

    return file_data


# ============================================================
# PDF INFO
# ============================================================

@router.post("/info")
async def pdf_info(
    file: UploadFile = File(...),
    current_user=Depends(get_current_user)
):

    file_data = await read_pdf_file(file)

    temporary_filename = (
        f"{uuid.uuid4().hex}.pdf"
    )

    temporary_path = os.path.join(
        PDF_OUTPUT_DIR,
        temporary_filename
    )

    try:

        with open(
            temporary_path,
            "wb"
        ) as buffer:

            buffer.write(file_data)

        reader = PdfReader(
            temporary_path
        )

        return {
            "message": "PDF information retrieved successfully",
            "filename": file.filename,
            "size": len(file_data),
            "pages": len(reader.pages),
        }

    except Exception as error:

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unable to read PDF: {str(error)}"
        )

    finally:

        if os.path.exists(temporary_path):

            try:
                os.remove(temporary_path)

            except OSError:
                pass


# ============================================================
# PDF SPLIT
# ============================================================

@router.post("/split")
async def split_pdf(
    file: UploadFile = File(...),
    current_user=Depends(get_current_user)
):

    file_data = await read_pdf_file(file)

    input_filename = (
        f"{uuid.uuid4().hex}_input.pdf"
    )

    input_path = os.path.join(
        PDF_OUTPUT_DIR,
        input_filename
    )

    try:

        with open(
            input_path,
            "wb"
        ) as buffer:

            buffer.write(file_data)

        reader = PdfReader(
            input_path
        )

        if len(reader.pages) < 2:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="PDF must contain at least 2 pages to split."
            )

        output_filename = (
            f"{uuid.uuid4().hex}_split.pdf"
        )

        output_path = os.path.join(
            PDF_OUTPUT_DIR,
            output_filename
        )

        writer = PdfWriter()

        # For now, split after the first page.
        # We will make page selection configurable later.
        for page in reader.pages[1:]:
            writer.add_page(page)

        with open(
            output_path,
            "wb"
        ) as output_file:

            writer.write(output_file)

        return {
            "message": "PDF split successfully",
            "original_filename": file.filename,
            "output_filename": output_filename,
            "original_pages": len(reader.pages),
            "output_pages": len(writer.pages),
            "download_url": (
                f"/pdf/download/{output_filename}"
            ),
        }

    except HTTPException:
        raise

    except Exception as error:

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unable to split PDF: {str(error)}"
        )

    finally:

        if os.path.exists(input_path):

            try:
                os.remove(input_path)

            except OSError:
                pass


# ============================================================
# PDF MERGE
# ============================================================

@router.post("/merge")
async def merge_pdfs(
    files: list[UploadFile] = File(...),
    current_user=Depends(get_current_user)
):

    # --------------------------------------------------------
    # Validate number of files
    # --------------------------------------------------------

    if len(files) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please upload at least 2 PDF files to merge."
        )

    temporary_paths = []

    try:

        # ----------------------------------------------------
        # Create PDF writer
        # ----------------------------------------------------

        writer = PdfWriter()

        total_pages = 0

        # ----------------------------------------------------
        # Process each PDF
        # ----------------------------------------------------

        for file in files:

            file_data = await read_pdf_file(file)

            temporary_filename = (
                f"{uuid.uuid4().hex}_input.pdf"
            )

            temporary_path = os.path.join(
                PDF_OUTPUT_DIR,
                temporary_filename
            )

            temporary_paths.append(
                temporary_path
            )

            with open(
                temporary_path,
                "wb"
            ) as buffer:

                buffer.write(file_data)

            # -----------------------------------------------
            # Read PDF
            # -----------------------------------------------

            reader = PdfReader(
                temporary_path
            )

            # -----------------------------------------------
            # Add every page
            # -----------------------------------------------

            for page in reader.pages:

                writer.add_page(page)

                total_pages += 1

        # ----------------------------------------------------
        # Generate output filename
        # ----------------------------------------------------

        output_filename = (
            f"{uuid.uuid4().hex}_merged.pdf"
        )

        output_path = os.path.join(
            PDF_OUTPUT_DIR,
            output_filename
        )

        # ----------------------------------------------------
        # Write merged PDF
        # ----------------------------------------------------

        with open(
            output_path,
            "wb"
        ) as output_file:

            writer.write(
                output_file
            )

        return {

            "message":
                "PDFs merged successfully",

            "output_filename":
                output_filename,

            "total_files":
                len(files),

            "total_pages":
                total_pages,

            "download_url":
                f"/pdf/download/{output_filename}"
        }

    except HTTPException:
        raise

    except Exception as error:

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unable to merge PDFs: {str(error)}"
        )

    finally:

        # ----------------------------------------------------
        # Remove temporary input PDFs
        # ----------------------------------------------------

        for temporary_path in temporary_paths:

            if os.path.exists(
                temporary_path
            ):

                try:

                    os.remove(
                        temporary_path
                    )

                except OSError:

                    pass
# ============================================================
# DOWNLOAD PROCESSED PDF
# ============================================================

@router.get(
    "/download/{filename}"
)
def download_pdf(
    filename: str,
    current_user=Depends(get_current_user)
):

    # Prevent path traversal
    safe_filename = os.path.basename(
        filename
    )

    if safe_filename != filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid filename."
        )

    file_path = os.path.join(
        PDF_OUTPUT_DIR,
        safe_filename
    )

    if not os.path.exists(file_path):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Processed PDF not found."
        )

    return FileResponse(
        path=file_path,
        media_type="application/pdf",
        filename=safe_filename
    )

# ============================================================
# PDF → TXT
# ============================================================

@router.post("/to-text")
async def pdf_to_text(
    file: UploadFile = File(...),
    current_user=Depends(get_current_user)
):

    # --------------------------------------------------------
    # Validate and read PDF
    # --------------------------------------------------------

    file_data = await read_pdf_file(file)

    try:

        # ----------------------------------------------------
        # Read PDF directly from uploaded bytes
        # ----------------------------------------------------

        from io import BytesIO

        reader = PdfReader(
            BytesIO(file_data)
        )

        # ----------------------------------------------------
        # Extract text from every page
        # ----------------------------------------------------

        extracted_text = []

        for page in reader.pages:

            text = page.extract_text()

            if text:
                extracted_text.append(text)

        # ----------------------------------------------------
        # Combine extracted text
        # ----------------------------------------------------

        final_text = "\n\n".join(
            extracted_text
        )

        # ----------------------------------------------------
        # Generate output filename
        # ----------------------------------------------------

        output_filename = (
            f"{uuid.uuid4().hex}_converted.txt"
        )

        output_path = os.path.join(
            PDF_OUTPUT_DIR,
            output_filename
        )

        # ----------------------------------------------------
        # Save TXT file
        # ----------------------------------------------------

        with open(
            output_path,
            "w",
            encoding="utf-8"
        ) as text_file:

            text_file.write(final_text)

        # ----------------------------------------------------
        # Return response
        # ----------------------------------------------------

        return {
            "message": "PDF converted to TXT successfully",
            "original_filename": file.filename,
            "output_filename": output_filename,
            "download_url": (
                f"/pdf/download/{output_filename}"
            )
        }

    except Exception as e:

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unable to convert PDF to TXT: {str(e)}"
        )


# ============================================================
# TXT → PDF
# ============================================================

@router.post("/text-to-pdf")
async def text_to_pdf(
    file: UploadFile = File(...),
    current_user=Depends(get_current_user)
):

    # --------------------------------------------------------
    # Validate filename
    # --------------------------------------------------------

    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Filename is required."
        )

    # --------------------------------------------------------
    # Validate TXT file
    # --------------------------------------------------------

    if not file.filename.lower().endswith(".txt"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only TXT files are supported."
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
            detail="TXT file size cannot exceed 50 MB."
        )

    if not file_data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The TXT file is empty."
        )

    try:

        # ----------------------------------------------------
        # Decode text
        # ----------------------------------------------------

        text_content = file_data.decode(
            "utf-8"
        )

        # ----------------------------------------------------
        # Import ReportLab
        # ----------------------------------------------------

        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.platypus import (
            SimpleDocTemplate,
            Paragraph,
            Spacer,
        )
        from reportlab.lib.units import inch

        # ----------------------------------------------------
        # Generate output filename
        # ----------------------------------------------------

        output_filename = (
            f"{uuid.uuid4().hex}_converted.pdf"
        )

        output_path = os.path.join(
            PDF_OUTPUT_DIR,
            output_filename
        )

        # ----------------------------------------------------
        # Create PDF
        # ----------------------------------------------------

        document = SimpleDocTemplate(
            output_path,
            pagesize=A4,
            rightMargin=50,
            leftMargin=50,
            topMargin=50,
            bottomMargin=50,
        )

        styles = getSampleStyleSheet()

        story = []

        # ----------------------------------------------------
        # Preserve TXT lines
        # ----------------------------------------------------

        for line in text_content.splitlines():

            if line.strip():

                paragraph = Paragraph(
                    line.replace(
                        "&", "&amp;"
                    ).replace(
                        "<", "&lt;"
                    ).replace(
                        ">", "&gt;"
                    ),
                    styles["Normal"]
                )

                story.append(paragraph)

            else:

                story.append(
                    Spacer(
                        1,
                        0.15 * inch
                    )
                )

        # ----------------------------------------------------
        # Build PDF
        # ----------------------------------------------------

        document.build(story)

        # ----------------------------------------------------
        # Return response
        # ----------------------------------------------------

        return {
            "message": "TXT converted to PDF successfully",
            "original_filename": file.filename,
            "output_filename": output_filename,
            "download_url": (
                f"/pdf/download/{output_filename}"
            )
        }

    except UnicodeDecodeError:

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="TXT file must use UTF-8 encoding."
        )

    except Exception as e:

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unable to convert TXT to PDF: {str(e)}"
        )

# ============================================================
# IMAGE TO PDF
# ============================================================

from PIL import Image
from io import BytesIO


@router.post("/image-to-pdf")
async def image_to_pdf(
    file: UploadFile = File(...),
    current_user=Depends(get_current_user)
):

    # --------------------------------------------------------
    # Validate filename
    # --------------------------------------------------------

    if not file.filename:

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Filename is required."
        )

    # --------------------------------------------------------
    # Validate image type
    # --------------------------------------------------------

    allowed_image_types = {
        "image/jpeg",
        "image/png",
    }

    if file.content_type not in allowed_image_types:

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only JPEG and PNG images are supported."
        )

    # --------------------------------------------------------
    # Read image
    # --------------------------------------------------------

    image_data = await file.read()

    if not image_data:

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The uploaded image is empty."
        )

    # --------------------------------------------------------
    # Validate file size
    # --------------------------------------------------------

    if len(image_data) > MAX_FILE_SIZE:

        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Image size cannot exceed 50 MB."
        )

    # --------------------------------------------------------
    # Open image
    # --------------------------------------------------------

    try:

        image = Image.open(
            BytesIO(image_data)
        )

        image.load()

    except Exception:

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or corrupted image file."
        )

    # --------------------------------------------------------
    # Convert image to RGB
    # --------------------------------------------------------

    if image.mode in ("RGBA", "LA", "P"):

        background = Image.new(
            "RGB",
            image.size,
            "white"
        )

        if image.mode == "P":
            image = image.convert("RGBA")

        if image.mode in ("RGBA", "LA"):
            background.paste(
                image,
                mask=image.getchannel("A")
            )
        else:
            background.paste(image)

        image = background

    else:

        image = image.convert("RGB")

    # --------------------------------------------------------
    # Generate output filename
    # --------------------------------------------------------

    output_filename = (
        f"{uuid.uuid4().hex}_converted.pdf"
    )

    output_path = os.path.join(
        PDF_OUTPUT_DIR,
        output_filename
    )

    # --------------------------------------------------------
    # Save as PDF
    # --------------------------------------------------------

    try:

        image.save(
            output_path,
            "PDF",
            resolution=100.0
        )

    except Exception:

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to convert image to PDF."
        )

    # --------------------------------------------------------
    # Return response
    # --------------------------------------------------------

    return {
        "message": "Image converted to PDF successfully",
        "original_filename": file.filename,
        "output_filename": output_filename,
        "download_url": f"/pdf/download/{output_filename}"
    }        


# ============================================================
# PDF TO WORD
# ============================================================

@router.post("/to-word")
async def pdf_to_word(
    file: UploadFile = File(...),
    current_user=Depends(get_current_user)
):
    # --------------------------------------------------------
    # Validate filename
    # --------------------------------------------------------

    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Filename is required."
        )

    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF files are supported."
        )

    # --------------------------------------------------------
    # Read PDF
    # --------------------------------------------------------

    file_data = await file.read()

    if not file_data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The uploaded PDF is empty."
        )

    # --------------------------------------------------------
    # Validate file size
    # --------------------------------------------------------

    if len(file_data) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="PDF size cannot exceed 50 MB."
        )

    # --------------------------------------------------------
    # Read PDF
    # --------------------------------------------------------

    try:
        reader = PdfReader(BytesIO(file_data))
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or corrupted PDF file."
        )

    # --------------------------------------------------------
    # Create Word document
    # --------------------------------------------------------

    document = Document()

    # Add document title
    title = document.add_paragraph()

    run = title.add_run(
        os.path.splitext(file.filename)[0]
    )

    run.bold = True
    run.font.size = Pt(16)

    # --------------------------------------------------------
    # Extract text page by page
    # --------------------------------------------------------

    for page_number, page in enumerate(
        reader.pages,
        start=1
    ):
        text = page.extract_text()

        page_heading = document.add_paragraph()

        heading_run = page_heading.add_run(
            f"Page {page_number}"
        )

        heading_run.bold = True

        if text:
            for line in text.splitlines():
                document.add_paragraph(line)
        else:
            document.add_paragraph(
                "[No extractable text on this page]"
            )

    # --------------------------------------------------------
    # Generate output filename
    # --------------------------------------------------------

    output_filename = (
        f"{uuid.uuid4().hex}_converted.docx"
    )

    output_path = os.path.join(
        PDF_OUTPUT_DIR,
        output_filename
    )

    # --------------------------------------------------------
    # Save Word document
    # --------------------------------------------------------

    try:
        document.save(output_path)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create Word document."
        )

    # --------------------------------------------------------
    # Return response
    # --------------------------------------------------------

    return {
        "message": "PDF converted to Word successfully",
        "original_filename": file.filename,
        "output_filename": output_filename,
        "pages": len(reader.pages),
        "download_url": f"/pdf/download/{output_filename}"
    }

# ============================================================
# WORD TO PDF
# ============================================================

@router.post("/word-to-pdf")
async def word_to_pdf(
    file: UploadFile = File(...),
    current_user=Depends(get_current_user)
):
    # --------------------------------------------------------
    # Validate filename
    # --------------------------------------------------------

    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Filename is required."
        )

    if not file.filename.lower().endswith(".docx"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only DOCX files are supported."
        )

    # --------------------------------------------------------
    # Read Word file
    # --------------------------------------------------------

    file_data = await file.read()

    if not file_data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The uploaded Word file is empty."
        )

    # --------------------------------------------------------
    # Validate file size
    # --------------------------------------------------------

    if len(file_data) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Word file size cannot exceed 50 MB."
        )

    # --------------------------------------------------------
    # Load Word document
    # --------------------------------------------------------

    try:
        document = Document(BytesIO(file_data))
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or corrupted DOCX file."
        )

    # --------------------------------------------------------
    # Create PDF
    # --------------------------------------------------------

    output_filename = (
        f"{uuid.uuid4().hex}_converted.pdf"
    )

    output_path = os.path.join(
        PDF_OUTPUT_DIR,
        output_filename
    )

    try:
        from reportlab.lib.pagesizes import letter
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.platypus import (
            SimpleDocTemplate,
            Paragraph,
            Spacer
        )
        from reportlab.lib.units import inch

        styles = getSampleStyleSheet()

        pdf = SimpleDocTemplate(
            output_path,
            pagesize=letter,
            rightMargin=0.7 * inch,
            leftMargin=0.7 * inch,
            topMargin=0.7 * inch,
            bottomMargin=0.7 * inch
        )

        story = []

        # ----------------------------------------------------
        # Add paragraphs
        # ----------------------------------------------------

        for paragraph in document.paragraphs:

            text = paragraph.text.strip()

            if text:
                story.append(
                    Paragraph(
                        text,
                        styles["Normal"]
                    )
                )

                story.append(
                    Spacer(1, 8)
                )

        # ----------------------------------------------------
        # Handle empty documents
        # ----------------------------------------------------

        if not story:
            story.append(
                Paragraph(
                    "[Empty Word document]",
                    styles["Normal"]
                )
            )

        # ----------------------------------------------------
        # Generate PDF
        # ----------------------------------------------------

        pdf.build(story)

    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to convert Word document to PDF."
        )

    # --------------------------------------------------------
    # Return response
    # --------------------------------------------------------

    return {
        "message": "Word converted to PDF successfully",
        "original_filename": file.filename,
        "output_filename": output_filename,
        "download_url": f"/pdf/download/{output_filename}"
    }
