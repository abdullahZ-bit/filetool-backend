from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware

from routers.auth import router as auth_router
from routers.pdf import router as file_router
from routers.audio import router as audio_router
import os
from routers.image import router as image_router
from routers.audio import router as audio_router
from routers.pdf_tools import router as pdf_tools_router
from dotenv import load_dotenv

load_dotenv()


app = FastAPI(
    title="FileTools API",
    version="0.1.0"
)


# ============================================================
# SESSION MIDDLEWARE
# Required by Authlib for Google OAuth
# ============================================================

app.add_middleware(
    SessionMiddleware,
    secret_key=os.getenv("SESSION_SECRET_KEY")
)


# ============================================================
# CORS
# ============================================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================
# ROUTERS
# ============================================================

app.include_router(auth_router)
app.include_router(file_router)
app.include_router(image_router)
app.include_router(audio_router)
app.include_router(pdf_tools_router)
# app.include_router(auth_router)
# app.include_router(file_router)


# ============================================================
# ROOT
# ============================================================

@app.get("/")
def root():
    return {
        "message": "FileTools API is running"
    }
