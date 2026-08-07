import os
import secrets

from fastapi import APIRouter, Depends, HTTPException, status, Request
from fastapi.responses import RedirectResponse
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from authlib.integrations.starlette_client import OAuth

import models
import schemas
from dotenv import load_dotenv



from database import get_db

from security import (
    hash_password,
    verify_password,
    create_access_token
)

from dependencies import get_current_user


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)

load_dotenv()
# ============================================================
# GOOGLE OAUTH CONFIGURATION
# ============================================================

oauth = OAuth()

GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID")
GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET")
GOOGLE_REDIRECT_URI = os.getenv(
    "GOOGLE_REDIRECT_URI",
    "http://127.0.0.1:8000/auth/google/callback"
)

if GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET:

    oauth.register(
        name="google",
        client_id=GOOGLE_CLIENT_ID,
        client_secret=GOOGLE_CLIENT_SECRET,
        server_metadata_url=(
            "https://accounts.google.com/.well-known/"
            "openid-configuration"
        ),
        client_kwargs={
            "scope": "openid email profile"
        }
    )


# ============================================================
# NORMAL REGISTRATION
# ============================================================

@router.post(
    "/register",
    response_model=schemas.UserResponse
)
def register_user(
    user: schemas.UserCreate,
    db: Session = Depends(get_db)
):

    existing_email = (
        db.query(models.User)
        .filter(models.User.email == user.email)
        .first()
    )

    if existing_email:
        raise HTTPException(
            status_code=400,
            detail="Email already registered"
        )

    existing_username = (
        db.query(models.User)
        .filter(models.User.username == user.username)
        .first()
    )

    if existing_username:
        raise HTTPException(
            status_code=400,
            detail="Username already registered"
        )

    new_user = models.User(
        username=user.username,
        email=user.email,
        password=hash_password(user.password)
    )

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    return new_user


# ============================================================
# NORMAL LOGIN
# ============================================================

@router.post(
    "/login",
    response_model=schemas.TokenResponse
)
def login_user(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db)
):

    existing_user = (
        db.query(models.User)
        .filter(models.User.email == form_data.username)
        .first()
    )

    if not existing_user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
        )

    if not verify_password(
        form_data.password,
        existing_user.password
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
        )

    access_token = create_access_token(
        data={"sub": existing_user.email}
    )

    return {
        "access_token": access_token,
        "token_type": "bearer"
    }


# ============================================================
# GOOGLE LOGIN
# ============================================================

@router.get("/google")
async def google_login(request: Request):

    if not GOOGLE_CLIENT_ID or not GOOGLE_CLIENT_SECRET:
        raise HTTPException(
            status_code=500,
            detail="Google OAuth is not configured"
        )

    redirect_uri = GOOGLE_REDIRECT_URI

    return await oauth.google.authorize_redirect(
        request,
        redirect_uri
    )


# ============================================================
# GOOGLE CALLBACK
# ============================================================

@router.get("/google/callback")
async def google_callback(
    request: Request,
    db: Session = Depends(get_db)
):

    if not GOOGLE_CLIENT_ID or not GOOGLE_CLIENT_SECRET:
        raise HTTPException(
            status_code=500,
            detail="Google OAuth is not configured"
        )

    try:

        token = await oauth.google.authorize_access_token(
            request
        )

        user_info = token.get("userinfo")

        if not user_info:
            raise HTTPException(
                status_code=400,
                detail="Unable to retrieve Google user information"
            )

        google_email = user_info.get("email")
        google_name = user_info.get("name")
        email_verified = user_info.get("email_verified", False)

        if not google_email:
            raise HTTPException(
                status_code=400,
                detail="Google account email not available"
            )

        if not email_verified:
            raise HTTPException(
                status_code=400,
                detail="Google email is not verified"
            )

        # ----------------------------------------------------
        # Find existing user
        # ----------------------------------------------------

        existing_user = (
            db.query(models.User)
            .filter(models.User.email == google_email)
            .first()
        )

        # ----------------------------------------------------
        # Create new user if necessary
        # ----------------------------------------------------

        if not existing_user:

            username_base = (
                google_name
                or google_email.split("@")[0]
            )

            username_base = (
                username_base
                .lower()
                .replace(" ", "_")
            )

            username = username_base

            counter = 1

            while (
                db.query(models.User)
                .filter(models.User.username == username)
                .first()
            ):
                username = (
                    f"{username_base}_{counter}"
                )
                counter += 1

            # Random password because Google users
            # authenticate through Google.
            random_password = secrets.token_urlsafe(32)

            existing_user = models.User(
                username=username,
                email=google_email,
                password=hash_password(random_password)
            )

            db.add(existing_user)
            db.commit()
            db.refresh(existing_user)

        # ----------------------------------------------------
        # Create our normal JWT
        # ----------------------------------------------------

        access_token = create_access_token(
            data={"sub": existing_user.email}
        )

        # ----------------------------------------------------
        # Redirect to Next.js
        # ----------------------------------------------------

        frontend_url = "http://localhost:3000"

        return RedirectResponse(
            url=(
                f"{frontend_url}/auth/callback"
                f"?token={access_token}"
            )
        )

    except Exception as e:

        print("Google OAuth error:", repr(e))

        raise HTTPException(
            status_code=400,
            detail="Google authentication failed"
        )


# ============================================================
# CURRENT USER
# ============================================================

@router.get(
    "/me",
    response_model=schemas.UserResponse
)
def get_me(
    current_user: models.User = Depends(get_current_user)
):
    return current_user

