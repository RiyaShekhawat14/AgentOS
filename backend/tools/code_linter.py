import ast

from pyflakes import api as pyflakes_api

from backend.tools.base import Tool, ToolContext, ToolError

MAX_CODE_LENGTH = 20_000
MAX_LINE = 120
MAX_ISSUES = 40


class _Collector:
    """Receives pyflakes messages instead of printing them."""

    def __init__(self):
        self.issues = []

    def unexpectedError(self, filename, msg):
        self.issues.append({"line": None, "kind": "error", "message": str(msg)})

    def syntaxError(self, filename, msg, lineno, offset, text):
        self.issues.append({"line": lineno, "kind": "syntax error", "message": str(msg)})

    def flake(self, message):
        self.issues.append({"line": message.lineno, "kind": "problem",
                            "message": message.message % message.message_args})


def _style(tree: ast.AST, lines: list[str]) -> list[dict]:
    issues = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ExceptHandler) and node.type is None:
            issues.append({"line": node.lineno, "kind": "style",
                           "message": "Bare 'except:' also catches Ctrl+C; catch a specific error."})
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for default in node.args.defaults + node.args.kw_defaults:
                if isinstance(default, (ast.List, ast.Dict, ast.Set)):
                    issues.append({"line": node.lineno, "kind": "bug risk",
                                   "message": f"'{node.name}' has a mutable default argument; use None."})
        elif isinstance(node, ast.Compare):
            for op, right in zip(node.ops, node.comparators):
                if isinstance(op, (ast.Eq, ast.NotEq)) and isinstance(right, ast.Constant) and right.value is None:
                    issues.append({"line": node.lineno, "kind": "style",
                                   "message": "Compare with None using 'is' / 'is not'."})
    for number, line in enumerate(lines, 1):
        if len(line) > MAX_LINE:
            issues.append({"line": number, "kind": "style", "message": f"Line is longer than {MAX_LINE} characters."})
    return issues


def lint(code: str) -> dict:
    collector = _Collector()
    pyflakes_api.check(code, "solution.py", collector)
    issues = collector.issues
    try:
        tree = ast.parse(code)
    except SyntaxError:
        tree = None
    if tree is not None:
        issues += _style(tree, code.splitlines())
        functions = [n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    else:
        functions = []
    issues.sort(key=lambda i: (i["line"] is None, i["line"] or 0))
    return {"ok": not issues, "issue_count": len(issues), "issues": issues[:MAX_ISSUES],
            "functions": functions, "lines": len(code.splitlines()),
            "syntax_ok": tree is not None}


def run(args: dict, ctx: ToolContext):
    code = str(args.get("code") or "")
    if not code.strip():
        raise ToolError("Give Python code in 'code'.")
    if len(code) > MAX_CODE_LENGTH:
        raise ToolError("Code is too long (max 20000 characters).")
    return lint(code)


TOOL = Tool(
    name="code_linter",
    description="Check Python code for syntax errors, likely bugs (undefined or unused names, mutable "
                "defaults) and style problems without running it.",
    args={"code": "Python code to check"},
    run=run,
)
