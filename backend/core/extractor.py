import re
from pathlib import Path

class CodeExtractor:
    """Extracts classes, functions, and metadata from source code using regex."""
    
    PATTERNS = {
        'Python': {
            'class': r'class\s+([a-zA-Z0-9_]+)',
            'function': r'def\s+([a-zA-Z0-9_]+)\s*\((.*?)\)',
            'comment': r'"""(.*?)"""|\'\'\'(.*?)\'\'\'|#(.*)',
            'import': r'(?:from\s+([a-zA-Z0-9_\.]+)\s+import)|(?:import\s+([a-zA-Z0-9_\.,\s]+))'
        },
        'JavaScript': {
            'class': r'class\s+([a-zA-Z0-9_]+)',
            'function': r'function\s+([a-zA-Z0-9_]+)|const\s+([a-zA-Z0-9_]+)\s*=\s*\(.*?\)\s*=>',
            'comment': r'/\*(.*?)\*/|//(.*)'
        },
        'TypeScript': {
            'class': r'class\s+([a-zA-Z0-9_]+)',
            'function': r'function\s+([a-zA-Z0-9_]+)|const\s+([a-zA-Z0-9_]+)\s*=\s*\(.*?\)\s*=>',
            'comment': r'/\*(.*?)\*/|//(.*)'
        },
        'Java': {
            'class': r'(?:public|private|protected|static|\s)+class\s+([a-zA-Z0-9_]+)',
            'function': r'(?:public|private|protected|static|\s)+[a-zA-Z0-9_<>]+\s+([a-zA-Z0-9_]+)\s*\((.*?)\)',
            'comment': r'/\*(.*?)\*/|//(.*)'
        },
        'C++': {
            'class': r'class\s+([a-zA-Z0-9_]+)|struct\s+([a-zA-Z0-9_]+)',
            'function': r'[a-zA-Z0-9_<>]+\s+([a-zA-Z0-9_]+)\s*\((.*?)\)',
            'comment': r'/\*(.*?)\*/|//(.*)'
        },
        'Go': {
            'class': r'type\s+([a-zA-Z0-9_]+)\s+struct',
            'function': r'func\s+(?:\(.*?\)\s+)?([a-zA-Z0-9_]+)\s*\(',
            'comment': r'/\*(.*?)\*/|//(.*)'
        },
        'Rust': {
            'class': r'struct\s+([a-zA-Z0-9_]+)|enum\s+([a-zA-Z0-9_]+)',
            'function': r'fn\s+([a-zA-Z0-9_]+)\s*\(',
            'comment': r'/\*(.*?)\*/|//(.*)'
        },
        'Ruby': {
            'class': r'class\s+([a-zA-Z0-9_]+)',
            'function': r'def\s+([a-zA-Z0-9_]+)',
            'comment': r'#(.*)'
        },
        'PHP': {
            'class': r'class\s+([a-zA-Z0-9_]+)',
            'function': r'function\s+([a-zA-Z0-9_]+)',
            'comment': r'/\*(.*?)\*/|//(.*)'
        },
        'C#': {
            'class': r'class\s+([a-zA-Z0-9_]+)',
            'function': r'(?:public|private|protected|static|\s)+[a-zA-Z0-9_<>]+\s+([a-zA-Z0-9_]+)\s*\((.*?)\)',
            'comment': r'/\*(.*?)\*/|//(.*)'
        }
    }

    def extract(self, file_path: Path, language: str):
        content = file_path.read_text(errors='ignore')
        patterns = self.PATTERNS.get(language, {})
        
        results = {
            'classes': [],
            'functions': [],
            'imports': [],
            'file_name': file_path.name,
            'language': language
        }

        if 'class' in patterns:
            results['classes'] = re.findall(patterns['class'], content)
        
        if 'import' in patterns:
            raw_imports = re.findall(patterns['import'], content)
            for imp in raw_imports:
                # Handle both 'from ... import' and 'import ...'
                module = next((group for group in imp if group), None)
                if module:
                    # Clean up comma-separated imports
                    for m in module.split(','):
                        results['imports'].append(m.strip())

        if 'function' in patterns:
            # Extract the first non-empty group from each match tuple
            functions = re.findall(patterns['function'], content)
            results['functions'] = []
            for f in functions:
                if isinstance(f, tuple):
                    # Take the first non-empty group (for OR patterns)
                    name = next((group for group in f if group), None)
                    if name:
                        results['functions'].append(name)
                elif f:
                    results['functions'].append(f)

        return results
