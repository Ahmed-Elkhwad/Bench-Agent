"""Day 1 setup checker. Standard library only, so it runs before `uv sync`.

Usage:
    python3 scripts/check_setup.py                 # check everything, test all Ollama models
    python3 scripts/check_setup.py qwen3:4b        # only test the named model(s)

What it checks:
  1. Python >= 3.11, git, uv on PATH.
  2. ngspice: simulates a 5 V / 10k / 10k divider and reads v(out) back (expect 2.5 V).
  3. Ollama: for each model, measures generation speed (tokens/sec) and whether the model
     returns a proper tool call through the OpenAI-compatible endpoint (3 tries).
Paste the printed summary into docs/decisions.md (D-004).
"""

from __future__ import annotations

import json
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

OLLAMA = "http://localhost:11434"

DIVIDER = """* 5V divider, two 10k resistors
V1 in 0 DC 5
R1 in out 10k
R2 out 0 10k
.control
op
print v(out)
.endc
.end
"""

TOOL = {
    "type": "function",
    "function": {
        "name": "measure_voltage",
        "description": "Measure the DC voltage at a circuit node, in volts.",
        "parameters": {
            "type": "object",
            "properties": {"node": {"type": "string", "description": "Node name, e.g. 'out'"}},
            "required": ["node"],
        },
    },
}


def ok(msg: str) -> None:
    print(f"  [ OK ] {msg}")


def bad(msg: str) -> None:
    print(f"  [FAIL] {msg}")


def post(path: str, body: dict, timeout: float = 300) -> dict:
    req = urllib.request.Request(
        OLLAMA + path, json.dumps(body).encode(), {"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def check_tools() -> None:
    print("\n1. Basic tools")
    v = sys.version_info
    (ok if v >= (3, 11) else bad)(f"python3 {v.major}.{v.minor} (repo venv uses .python-version)")
    for exe in ("git", "uv"):
        path = shutil.which(exe)
        (ok if path else bad)(f"{exe}: {path or 'not found on PATH'}")


def check_ngspice() -> None:
    print("\n2. ngspice")
    exe = shutil.which("ngspice")
    if not exe:
        bad("ngspice not found. macOS: `brew install ngspice`")
        return
    with tempfile.TemporaryDirectory() as d:
        cir = Path(d) / "divider.cir"
        cir.write_text(DIVIDER)
        out = subprocess.run([exe, "-b", str(cir)], capture_output=True, text=True, timeout=30)
    m = re.search(r"v\(out\)\s*=\s*([-+0-9.eE]+)", out.stdout)
    if m and abs(float(m.group(1)) - 2.5) < 1e-6:
        ok(f"{exe}: divider v(out) = {float(m.group(1))} V (expected 2.5)")
    else:
        bad("could not read v(out). Raw output below:\n" + out.stdout[-800:] + out.stderr[-800:])


def ollama_models() -> list[str]:
    with urllib.request.urlopen(OLLAMA + "/api/tags", timeout=5) as r:
        return [m["name"] for m in json.loads(r.read())["models"]]


def speed(model: str) -> float:
    """Generation tokens/sec from Ollama's own timers (excludes model load time)."""
    post("/api/generate", {"model": model, "prompt": "hi", "stream": False})  # warm-up / load
    r = post(
        "/api/generate",
        {"model": model, "prompt": "Explain Ohm's law in about 100 words.", "stream": False},
    )
    return r["eval_count"] / (r["eval_duration"] / 1e9)


def tool_call_ok(model: str) -> tuple[bool, float]:
    """One request via the OpenAI-compatible endpoint our agent loop will use (D-001)."""
    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": "You debug circuits. Use tools to take measurements."},
            {"role": "user", "content": "What is the voltage at node 'out'? Measure it."},
        ],
        "tools": [TOOL],
    }
    t0 = time.time()
    r = post("/v1/chat/completions", body)
    dt = time.time() - t0
    calls = r["choices"][0]["message"].get("tool_calls") or []
    for c in calls:
        if c["function"]["name"] == "measure_voltage":
            args = json.loads(c["function"]["arguments"] or "{}")
            if str(args.get("node", "")).lower().strip("'\" ") == "out":
                return True, dt
    return False, dt


def check_ollama(only: list[str]) -> list[str]:
    print("\n3. Ollama")
    try:
        models = ollama_models()
    except OSError:
        bad("Ollama not reachable at localhost:11434. Is the Ollama app running?")
        return []
    ok(f"server up, models: {', '.join(models) or '(none pulled yet)'}")
    rows = []
    for model in only or models:
        print(f"  testing {model} (first run loads the model; can take a minute)...")
        try:
            tps = speed(model)
            results = [tool_call_ok(model) for _ in range(3)]
        except OSError as e:
            bad(f"{model}: {e}")
            continue
        n_ok = sum(r[0] for r in results)
        avg = sum(r[1] for r in results) / 3
        line = f"{model}: {tps:.1f} tok/s, tool calls {n_ok}/3 correct, {avg:.1f} s/call"
        (ok if n_ok == 3 and tps >= 10 else bad)(line)
        rows.append(line)
    return rows


def hardware() -> str:
    info = f"{platform.system()} {platform.machine()}"
    if platform.system() == "Darwin":
        q = ["sysctl", "-n", "machdep.cpu.brand_string", "hw.memsize"]
        cpu, mem = subprocess.run(q, capture_output=True, text=True).stdout.split("\n")[:2]
        info += f", {cpu}, {int(mem) / 2**30:.0f} GB RAM"
    return info


def main() -> None:
    hw = hardware()
    print(f"Hardware: {hw}")
    check_tools()
    check_ngspice()
    rows = check_ollama(sys.argv[1:])
    print("\n--- paste into docs/decisions.md, D-004 ---")
    print(f"- Hardware: {hw}")
    for r in rows:
        print(f"- {r}")


if __name__ == "__main__":
    main()
