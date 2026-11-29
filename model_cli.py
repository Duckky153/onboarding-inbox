"""One call to the AI reader through the signed-in command line, kept apart from everything on this computer.
Sample data build.

Each call runs from a new empty folder, with no settings, no tools, no plugins and a minimal environment.
It refuses to run if any model API key is set (so nothing can be billed per call), checks the start event
before using a reply, logs every attempt's token use before the reply is used, and stops at the build's caps.
It imports no network module: the command line is the only way out.
"""
import json
import os
import pathlib
import shutil
import subprocess
import tempfile
import time

HERE = pathlib.Path(__file__).resolve().parent
S = json.loads((HERE / "settings.json").read_text())
LEDGER = HERE / "cache" / "model-usage.jsonl"


class Stop(RuntimeError):
    """The run must stop: a cap, a usage limit, an isolation breach or a refused setup."""


def used():
    calls = tokens = 0
    if LEDGER.exists():
        for line in LEDGER.read_text().splitlines():
            e = json.loads(line)
            calls += 1
            tokens += e.get("tokens", S["worst_tokens_per_read"])
    return calls, tokens


def room_for(n_calls):
    calls, tokens = used()
    if calls + n_calls > S["cap_calls"] or tokens + n_calls * S["worst_tokens_per_read"] > S["cap_tokens"]:
        raise Stop(f"cap: {calls} calls and {tokens} tokens used; {n_calls} more could pass the caps")


def preflight():
    for k in S["refuse_if_set"]:
        if os.environ.get(k):
            raise Stop(f"{k} is set; this build never uses a billed key")
    exe = shutil.which(S["command"])
    if not exe:
        raise Stop("the command line is not installed")
    out = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=30).stdout.strip()
    if out.split()[0] != S["command_version"]:
        raise Stop(f"command line version {out.split()[0]} is not the locked {S['command_version']}")
    return exe


def _env():
    return {k: os.environ[k] for k in S["env_keep"] if k in os.environ} | {S["output_env"]: str(S["max_output_tokens"])}


def call(system, user, tag, item, private_words=()):
    """Returns (reply text, usage dict). Raises Stop on anything that must end the run."""
    exe = preflight()
    room_for(1)
    work = pathlib.Path(tempfile.mkdtemp(prefix="obx-"))
    try:
        cmd = [exe, *S["flags"], "--model", S["model"], "--system-prompt", system]
        t0 = time.time()
        done = subprocess.run(cmd, input=user, capture_output=True, text=True, timeout=S["timeout_seconds"],
                              cwd=str(work), env=_env())
        events = []
        for line in done.stdout.splitlines():
            try:
                events.append(json.loads(line))
            except ValueError:
                continue
        init = next((e for e in events if e.get("type") == "system" and e.get("subtype") == "init"), None)
        result = next((e for e in reversed(events) if e.get("type") == "result"), None)
        usage = (result or {}).get("usage") or {}
        tokens = sum(int(usage.get(k) or 0) for k in ("input_tokens", "output_tokens", "cache_creation_input_tokens",
                                                       "cache_read_input_tokens"))
        entry = {"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "tag": tag, "item": item, "seconds": round(time.time() - t0, 1),
                 "tokens": tokens or S["worst_tokens_per_read"], "estimated": not tokens,
                 "list_price_equivalent_usd": (result or {}).get("total_cost_usd"),
                 "outcome": "ok" if result and not result.get("is_error") else "error"}
        LEDGER.parent.mkdir(parents=True, exist_ok=True)
        with LEDGER.open("a") as f:
            f.write(json.dumps(entry) + "\n")
        text = (result or {}).get("result") or ""
        if result is None or result.get("is_error"):
            low = (done.stdout + done.stderr).lower()
            if "limit" in low and ("usage" in low or "reached" in low):
                raise Stop("usage limit reached; resume later from saved answers")
            return None, entry
        problems = isolation_problems(init, str(work))
        if problems:
            raise Stop("isolation: " + "; ".join(problems))
        low = text.lower()
        for w in private_words:
            if w and w.lower() in low:
                raise Stop("a private word appeared in a reply")
        return text, entry
    finally:
        shutil.rmtree(work, ignore_errors=True)


def isolation_problems(init, cwd):
    if not init:
        return ["no start event"]
    p = []
    if init.get("model") != S["model"]:
        p.append(f"model {init.get('model')}")
    if init.get("tools"):
        p.append("tools present")
    if init.get("mcp_servers"):
        p.append("tool servers present")
    if init.get("cwd") and os.path.realpath(init["cwd"]) != os.path.realpath(cwd):
        p.append("not run from its empty folder")
    if init.get("skills"):
        p.append("skills present")
    plugins = [x for x in init.get("plugins") or [] if not str(x.get("path", "") if isinstance(x, dict) else x).startswith("builtin")]
    if plugins:
        p.append("plugins present")
    return p
