import os
from pathlib import Path

class RepoScanner:
    def __init__(self, repo_path: str):
        self.repo_path = Path(repo_path)
        self.ignore_list = [
            'node_modules', '.git', '__pycache__', 'venv', '.venv',
            'build', 'dist', 'bin', 'obj', '.DS_Store', 'legacy',
            'generated-docs', 'site'
        ]
        self.supported_extensions = {
            '.py': 'Python',
            '.js': 'JavaScript',
            '.ts': 'TypeScript',
            '.tsx': 'TypeScript',
            '.jsx': 'JavaScript',
            '.java': 'Java',
            '.cpp': 'C++',
            '.h': 'C++',
            '.hpp': 'C++',
            '.go': 'Go',
            '.rs': 'Rust',
            '.rb': 'Ruby',
            '.php': 'PHP',
            '.cs': 'C#'
        }

    def scan(self):
        """Recursively scan the repository and return a list of supported files."""
        supported_files = []
        all_files_count = 0
        
        for root, dirs, filenames in os.walk(self.repo_path):
            # Filter directories in-place
            dirs[:] = [d for d in dirs if d not in self.ignore_list and not d.startswith('.')]
            
            for f in filenames:
                all_files_count += 1
                filepath = Path(root) / f
                if filepath.suffix in self.supported_extensions:
                    supported_files.append(filepath)
                    
        return supported_files, all_files_count

    def get_stats(self, files):
        """Calculate language statistics and coverage metrics."""
        stats = {}
        for f in files:
            lang = self.supported_extensions.get(f.suffix)
            if lang:
                stats[lang] = stats.get(lang, 0) + 1
        
        # Convert to percentages for analytics
        total = sum(stats.values())
        if total > 0:
            lang_percentages = {lang: round((count / total) * 100, 2) for lang, count in stats.items()}
        else:
            lang_percentages = {}
            
        return lang_percentages, total
