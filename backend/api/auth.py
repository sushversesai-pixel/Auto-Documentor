import os
import requests
from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session
from typing import Optional
from models.database import get_db
# In a real app, you'd use a more robust session/JWT system
# For this product, we'll implement the core exchange logic

router = APIRouter()

@router.get("/login")
async def github_login():
    client_id = os.getenv("GITHUB_CLIENT_ID")
    redirect_uri = os.getenv("GITHUB_REDIRECT_URI", "http://localhost:8000/api/auth/callback")
    
    if not client_id:
        raise HTTPException(status_code=500, detail="GITHUB_CLIENT_ID not configured")
    
    github_url = f"https://github.com/login/oauth/authorize?client_id={client_id}&redirect_uri={redirect_uri}&scope=repo,user"
    return RedirectResponse(github_url)

@router.get("/callback")
async def github_callback(
    code: Optional[str] = None, 
    error: Optional[str] = None,
    error_description: Optional[str] = None,
    db: Session = Depends(get_db)
):
    if error:
        # User likely cancelled or some other OAuth error
        return RedirectResponse(url=f"http://localhost:3000/dashboard?error={error_description or error}")

    if not code:
        raise HTTPException(status_code=400, detail="No authorization code provided")

    client_id = os.getenv("GITHUB_CLIENT_ID")
    client_secret = os.getenv("GITHUB_CLIENT_SECRET")
    redirect_uri = os.getenv("GITHUB_REDIRECT_URI", "http://localhost:8000/api/auth/callback")

    if not client_id or not client_secret:
        raise HTTPException(status_code=500, detail="GitHub OAuth credentials not configured")

    # Exchange code for access token
    token_url = "https://github.com/login/oauth/access_token"
    headers = {"Accept": "application/json"}
    data = {
        "client_id": client_id,
        "client_secret": client_secret,
        "code": code,
        "redirect_uri": redirect_uri
    }

    response = requests.post(token_url, headers=headers, data=data)
    token_data = response.json()

    if "access_token" not in token_data:
        raise HTTPException(status_code=400, detail=f"Failed to get access token: {token_data.get('error_description', 'Unknown error')}")

    access_token = token_data["access_token"]
    
    # Redirect back to frontend dashboard with token (simplified for this product)
    # In production, use HttpOnly cookies or a more secure transfer
    return RedirectResponse(url=f"http://localhost:3000/dashboard?token={access_token}")
