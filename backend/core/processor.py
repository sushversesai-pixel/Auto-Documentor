import os
from pathlib import Path
from .scanner import RepoScanner
from .extractor import CodeExtractor
from .generator import AIDocGenerator
from .parser import CodeParser
from .builder import MkDocsBuilder

class DocProcessor:
    def __init__(self, repo_path: str):
        self.repo_path = repo_path
        self.scanner = RepoScanner(repo_path)
        self.extractor = CodeExtractor()
        self.parser = CodeParser()
        self.generator = AIDocGenerator()
        self.builder = MkDocsBuilder(output_base_dir="generated-docs")

    async def process_project(self):
        # 1. Scan
        files, total_files = self.scanner.scan()
        lang_stats, total_supported = self.scanner.get_stats(files)
        
        # 2. Extract Metadata
        all_metadata = []
        for file_path in files:
            lang = self.scanner.supported_extensions.get(file_path.suffix)
            if lang == 'Python':
                # Use AST-based parser for Python
                metadata = self.parser.extract(file_path)
            else:
                # Fallback to regex for other languages
                metadata = self.extractor.extract(file_path, lang)
            all_metadata.append(metadata)
            
        # 3. Generate Docs
        structure = self._get_structure_tree()
        
        # Smart README
        tech_stack = list(lang_stats.keys())
        features = ["Automated Documentation", "AI-Powered Analysis", "CI/CD Integration"]
        readme_md = await self.generator.generate_smart_readme(
            project_name=os.path.basename(self.repo_path),
            tech_stack=tech_stack,
            folder_structure=structure,
            features=features
        )
        
        # API Docs
        api_docs_md = await self.generator.generate_api_docs(all_metadata[:50])
        
        # Architecture Mermaid
        relationships = []
        for m in all_metadata:
            for imp in m.get('imports', []):
                relationships.append(f"{m['file_name']} -> {imp}")
        
        arch_mermaid = await self.generator.generate_architecture_mermaid(relationships[:30])
        
        docs_content = {
            "readme": readme_md,
            "api_docs": api_docs_md,
            "architecture": arch_mermaid,
            "stats": {
                "total_files": total_files,
                "supported_files": total_supported,
                "languages": lang_stats,
                "coverage": round((total_supported / total_files) * 100, 2) if total_files > 0 else 0
            }
        }

        # 4. Build Documentation Site
        project_name = os.path.basename(self.repo_path)
        success, site_info = self.builder.build(project_name, docs_content)
        
        return {
            **docs_content,
            "build_status": "success" if success else "failed",
            "site_path": site_info if success else None,
            "build_error": site_info if not success else None
        }

    def _get_structure_tree(self):
        # Simple tree representation
        tree = []
        for root, dirs, files in os.walk(self.repo_path):
            level = root.replace(self.repo_path, '').count(os.sep)
            indent = ' ' * 4 * (level)
            tree.append(f'{indent}{os.path.basename(root)}/')
            subindent = ' ' * 4 * (level + 1)
            for f in files[:5]: # Limit output
                tree.append(f'{subindent}{f}')
        return "\n".join(tree[:20])
