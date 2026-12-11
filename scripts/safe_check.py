import ast, sys

BLOCKED = {"os", "subprocess", "shutil", "socket", "requests", "urllib", "pathlib"}

def check(path):
    with open(path) as f:
        tree = ast.parse(f.read(), path)
    errors = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for n in node.names:
                if n.name.split(".")[0] in BLOCKED:
                    errors.append(f"Blocked import: {n.name} (line {node.lineno})")
        if isinstance(node, ast.ImportFrom) and node.module:
            if node.module.split(".")[0] in BLOCKED:
                errors.append(f"Blocked import: {node.module} (line {node.lineno})")
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id in {"eval", "exec", "__import__"}:
                errors.append(f"Blocked call: {node.func.id} (line {node.lineno})")
    return errors

if __name__ == "__main__":
    errs = check(sys.argv[1])
    if errs:
        print("\n".join(errs)); sys.exit(1)
    print("OK: script is safe to run")
