import os
import google.generativeai as genai
from dotenv import load_dotenv

load_dotenv()

# Default model must match a model your API key can call (see https://ai.google.dev/gemini-api/docs/models).
# gemini-1.5-flash is deprecated/removed for many keys; gemini-2.0-flash is widely available.
_DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")


class AIDocGenerator:
    def __init__(self):
        api_key = os.getenv("GOOGLE_API_KEY")
        if api_key:
            genai.configure(api_key=api_key)
            self.model = genai.GenerativeModel(_DEFAULT_MODEL)
        else:
            self.model = None

    async def _generate(self, prompt: str) -> str:
        if not self.model:
            return "AI Provider not configured. Please set GOOGLE_API_KEY."
        try:
            response = await self.model.generate_content_async(prompt)
            return response.text.strip()
        except Exception as e:
            return f"Error generating content: {str(e)}"

    async def generate_smart_readme(self, project_name: str, tech_stack: list, folder_structure: str, features: list):
        prompt = f"""
        Generate a professional, high-quality GitHub README.md for a project named '{project_name}'.
        
        Tech Stack: {', '.join(tech_stack)}
        Key Features: {', '.join(features)}
        
        Folder Structure:
        {folder_structure}
        
        The README should include:
        1. Project Title & Description
        2. Professional Badges (placeholders)
        3. Features List (with emojis)
        4. Tech Stack section with icons (placeholders)
        5. Detailed Installation Instructions
        6. Folder Structure Visualization
        7. Contribution Guidelines
        8. License section (MIT default)
        
        Output only the Markdown content.
        """
        return await self._generate(prompt)

    async def generate_api_docs(self, file_metadata: list):
        """Generates detailed API documentation for classes and functions."""
        metadata_str = "\n".join([str(m) for m in file_metadata])
        prompt = f"""
        Generate comprehensive technical API documentation based on the following code metadata:
        {metadata_str}
        
        For each file, include:
        - Overview of the file's purpose
        - Tables for Classes and their methods
        - Tables for Functions, their parameters, and return types
        
        Format it beautifully in Markdown.
        """
        return await self._generate(prompt)

    async def generate_architecture_mermaid(self, module_relationships: list):
        """Generates a Mermaid.js diagram for the project architecture."""
        relations = "\n".join(module_relationships)
        prompt = f"""
        Based on these module relationships, generate a valid Mermaid.js 'graph TD' diagram.
        Relationships:
        {relations}
        
        Only return the Mermaid code block.
        """
        mermaid_code = await self._generate(prompt)
        return f"```mermaid\n{mermaid_code}\n```"