import ast
from pathlib import Path

# Mock CodeParser from current codebase
class CodeParser(ast.NodeVisitor):
    def __init__(self):
        self.symbols = []
        self.current_class = None
        self.dependencies = set()

    def visit_ClassDef(self, node: ast.ClassDef):
        class_info = {'type': 'class', 'name': node.name, 'methods': []}
        self.symbols.append(class_info)
        self.current_class = class_info
        self.generic_visit(node)
        self.current_class = None

    def visit_FunctionDef(self, node: ast.FunctionDef):
        function_info = {'type': 'function', 'name': node.name}
        if self.current_class:
            function_info['type'] = 'method'
            self.current_class['methods'].append(function_info)
        else:
            self.symbols.append(function_info)

    def extract(self, file_path: Path):
        content = file_path.read_text(errors='ignore')
        tree = ast.parse(content)
        self.visit(tree)
        return {
            'classes': [s['name'] for s in self.symbols if s['type'] == 'class'],
            'functions': [s['name'] for s in self.symbols if s['type'] == 'function'],
            'file_name': file_path.name,
            'language': 'Python'
        }

# Test content
test_py = """
class MyClass:
    def method_one(self): pass
    def method_two(self): pass

def standalone_func(): pass
"""

test_path = Path("test_ast.py")
test_path.write_text(test_py)

parser = CodeParser()
res = parser.extract(test_path)
print(f"Extracted: {res}")
expected_classes = ['MyClass']
expected_funcs = ['standalone_func']
assert res['classes'] == expected_classes
assert res['functions'] == expected_funcs
print("AST Parser test passed!")

test_path.unlink()
