import re
from pathlib import Path

# Mock extractor PATTERNS for Go
PATTERNS = {
    'Go': {
        'class': r'type\s+([a-zA-Z0-9_]+)\s+struct',
        'function': r'func\s+(?:\(.*?\)\s+)?([a-zA-Z0-9_]+)\s*\(',
        'comment': r'/\*(.*?)\*/|//(.*)'
    }
}

def test_extract(content, language):
    patterns = PATTERNS.get(language, {})
    results = {'classes': [], 'functions': []}
    
    if 'class' in patterns:
        results['classes'] = re.findall(patterns['class'], content)
    
    if 'function' in patterns:
        functions = re.findall(patterns['function'], content)
        for f in functions:
            if isinstance(f, tuple):
                name = next((group for group in f if group), None)
                if name:
                    results['functions'].append(name)
            elif f:
                results['functions'].append(f)
    return results

go_content = """
type User struct {
    Name string
}

func (u *User) GetName() string {
    return u.Name
}

func Main() {
    fmt.Println("Hello")
}
"""

res = test_extract(go_content, 'Go')
print(f"Extracted: {res}")
assert 'User' in res['classes']
assert 'GetName' in res['functions']
assert 'Main' in res['functions']
print("Go extractor test passed!")
