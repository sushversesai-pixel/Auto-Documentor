from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv
import os

# Load environment variables with absolute path
base_dir = os.path.dirname(os.path.abspath(__file__))
dotenv_path = os.path.join(base_dir, ".env")
load_dotenv(dotenv_path)

print(f"DEBUG: Current Working Directory: {os.getcwd()}")
print(f"DEBUG: Loading .env from: {dotenv_path}")
print(f"DEBUG: .env exists: {os.path.exists(dotenv_path)}")
print(f"DEBUG: GITHUB_CLIENT_ID: {os.getenv('GITHUB_CLIENT_ID')[:5] if os.getenv('GITHUB_CLIENT_ID') else 'None'}")

from api.routes import router as api_router
from api.auth import router as auth_router
from models.database import engine, ensure_schema
from models import models

# Initialize database
models.Base.metadata.create_all(bind=engine)
ensure_schema()

app = FastAPI(
    title="Auto-Documenter API",
    description="API for the AI-Powered Code Documentation System",
    version="1.0.0",
)

# Configure CORS for the frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify the frontend URL
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix="/api")
app.include_router(auth_router, prefix="/api/auth")

# Serve generated documentation sites
docs_path = os.path.join(base_dir, "generated-docs")
os.makedirs(docs_path, exist_ok=True)
# html=True: directory URLs like .../site/ serve site/index.html (MkDocs output)
app.mount(
    "/docs/sites",
    StaticFiles(directory=docs_path, html=True),
    name="generated_docs",
)

@app.get("/")
def read_root():
    return {"message": "Welcome to Auto-Documenter API"}
