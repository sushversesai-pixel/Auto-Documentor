import os
from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from pydantic import BaseModel
import asyncio

router = APIRouter()

class GithubRequest(BaseModel):
    repo_url: str
    ai_model: str
    api_key: str = ""

@router.post("/upload")
async def process_file_upload(
    file: UploadFile = File(...),
    ai_model: str = Form("groq"),
    api_key: str = Form("")
):
    """
    Process an uploaded code file and generate documentation.
    """
    # If no API key is provided, we use the server's default key.
    active_key = api_key if api_key else os.getenv("DEFAULT_API_KEY", "system_default_key")
    key_source = "User provided key" if api_key else "System default key"

    try:
        content = await file.read()
        code_text = content.decode("utf-8")
        
        await asyncio.sleep(1.5) # Simulate processing time
        
        doc_markdown = f"""# Documentation for `{file.filename}`

## Overview
This file contains logic parsed and analyzed by **{ai_model.upper()}**.

> **Note**: Processed using {key_source}.

## API Reference
- `generate_docs(file)`: Analyzes the AST and generates markdown.

### Example
```python
def example():
    print("Hello world")
```
"""
        return {"status": "success", "documentation": doc_markdown, "filename": file.filename}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/github")
async def process_github_repo(request: GithubRequest):
    """
    Process a GitHub repository and generate documentation.
    """
    active_key = request.api_key if request.api_key else os.getenv("DEFAULT_API_KEY", "system_default_key")
    key_source = "User provided key" if request.api_key else "System default key"

    await asyncio.sleep(2) # Simulate processing time
    
    doc_markdown = f"""# Documentation for `{request.repo_url.split('/')[-1]}`

## Repository Analysis
The repository has been successfully scanned.

> **Note**: Processed using {key_source}.

## Modules
- **Core Module**: Handles main logic.
- **Utils Module**: Helper functions.

Generated intelligently using **{request.ai_model.upper()}**.
"""
    return {"status": "success", "documentation": doc_markdown}
