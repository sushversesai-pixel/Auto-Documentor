import os
import subprocess
from jinja2 import Template
from pathlib import Path

class MkDocsBuilder:
    def __init__(self, output_base_dir: str):
        self.output_base_dir = Path(output_base_dir)
        base_path = Path(__file__).parent.parent
        self.template_path = base_path / "templates" / "mkdocs_template.yml"

    def build(self, project_name: str, docs_content: dict):
        # 1. Create project docs directory
        project_docs_dir = self.output_base_dir / project_name
        docs_dir = project_docs_dir / "docs"
        docs_dir.mkdir(parents=True, exist_ok=True)

        # 2. Write Markdown files
        (docs_dir / "index.md").write_text(docs_content.get("readme", "# Welcome"), encoding="utf-8")
        (docs_dir / "api_reference.md").write_text(docs_content.get("api_docs", "# API"), encoding="utf-8")
        (docs_dir / "architecture.md").write_text(docs_content.get("architecture", "# Architecture\n\nNo diagram generated."), encoding="utf-8")
        
        # Create analytics page
        stats = docs_content.get("stats", {})
        analytics_md = f"""# Project Analytics
        
## Documentation Coverage
- **Total Files Scanned:** {stats.get('total_files', 0)}
- **Supported Files:** {stats.get('supported_files', 0)}
- **Coverage:** {stats.get('coverage', 0)}%

## Language Statistics
"""
        for lang, perc in stats.get('languages', {}).items():
            analytics_md += f"- **{lang}:** {perc}%\n"
            
        (docs_dir / "analytics.md").write_text(analytics_md, encoding="utf-8")

        # 3. Generate mkdocs.yml from template
        template_str = self.template_path.read_text()
        template = Template(template_str)
        config_content = template.render(project_name=project_name)
        
        config_path = project_docs_dir / "mkdocs.yml"
        config_path.write_text(config_content, encoding="utf-8")

        # 4. Build site (Optional, can be done on demand or CI)
        try:
            subprocess.run(
                ["mkdocs", "build"],
                cwd=project_docs_dir,
                check=True,
                capture_output=True
            )
            return True, str(project_docs_dir / "site")
        except Exception as e:
            return False, str(e)
