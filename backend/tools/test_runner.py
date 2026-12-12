import json
import re

from backend.tools.base import Tool, ToolContext, ToolError
from backend.tools.code import MAX_CODE_LENGTH, MAX_OUTPUT, execute

MAX_CASES = 50
MARKER = "__AGENTOS_TEST_RESULTS__"

# Runs inside the sandbox. The solution is loaded with __name__ = "solution", so an
# `if __name__ == "__main__":` block that waits for input() does not run.
_HARNESS = '''
import json, time
_code, _name, _cases = json.loads(%s)
_ns = {"__name__": "solution"}
exec(compile(_code, "solution.py", "exec"), _ns)
_fn = _ns.get(_name)
if not callable(_fn):
    raise SystemExit("Function '%%s' was not found in the code." %% _name)

def _same(a, b):
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        return abs(a - b) <= 1e-6 * max(1.0, abs(b))
    return a == b

_out = []
for _case in _cases:
    _args = _case.get("args", [])
    if not isinstance(_args, list):
        _args = [_args]
    _start = time.perf_counter()
    try:
        _got = _fn(*_args, **(_case.get("kwargs") or {}))
        _got = json.loads(json.dumps(_got, default=repr))
        _row = {"passed": _same(_got, _case.get("expected")), "got": _got}
    except Exception as _e:
        _row = {"passed": False, "error": type(_e).__name__ + ": " + str(_e)[:300]}
    _row["ms"] = round((time.perf_counter() - _start) * 1000, 3)
    _out.append(_row)
print("%s" + json.dumps(_out))
'''


def _cases(raw) -> list[dict]:
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            raise ToolError("'cases' must be a list like [{\"args\": [2, 3], \"expected\": 5}].")
    if not isinstance(raw, list) or not raw:
        raise ToolError("Give test cases in 'cases', e.g. [{\"args\": [2, 3], \"expected\": 5}].")
    if len(raw) > MAX_CASES:
        raise ToolError(f"At most {MAX_CASES} test cases.")
    cases = []
    for i, case in enumerate(raw, 1):
        if not isinstance(case, dict) or "expected" not in case:
            raise ToolError(f"Test case {i} needs 'args' and 'expected'.")
        cases.append({"args": case.get("args", []), "kwargs": case.get("kwargs") or {},
                      "expected": case["expected"]})
    return cases


def run(args: dict, ctx: ToolContext):
    code = str(args.get("code") or "")
    name = str(args.get("function") or "").strip()
    if not code.strip():
        raise ToolError("Give the solution's Python code in 'code'.")
    if len(code) > MAX_CODE_LENGTH:
        raise ToolError("Code is too long.")
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
        raise ToolError("Give the name of the function to test in 'function'.")
    cases = _cases(args.get("cases"))
    payload = json.dumps(json.dumps([code, name, cases]))
    done = execute(_HARNESS % (payload, MARKER))
    lines = [ln for ln in done.stdout.splitlines() if ln.startswith(MARKER)]
    if done.returncode != 0 or not lines:
        error = (done.stderr or done.stdout).strip()[-MAX_OUTPUT:] or "unknown error"
        raise ToolError(f"The code could not be tested: {error}")
    rows = json.loads(lines[-1][len(MARKER):])
    results = []
    for i, (case, row) in enumerate(zip(cases, rows), 1):
        results.append({"case": i, "args": case["args"], "expected": case["expected"], **row})
    passed = sum(r["passed"] for r in results)
    printed = "\n".join(ln for ln in done.stdout.splitlines() if not ln.startswith(MARKER)).strip()
    return {"passed": passed, "total": len(results), "all_passed": passed == len(results),
            "results": results, "printed": printed[:MAX_OUTPUT] or None}


TOOL = Tool(
    name="test_runner",
    description="Run a Python solution against test cases (like a coding round) and report which pass, "
                "with the output and time of each. Runs in the same sandbox as the code tool "
                "(10 seconds, 256 MB, empty folder).",
    args={"code": "Python code that defines the function",
          "function": "name of the function to call",
          "cases": "list of cases, e.g. [{\"args\": [[2, 7, 11], 9], \"expected\": [0, 1]}]"},
    run=run,
)
