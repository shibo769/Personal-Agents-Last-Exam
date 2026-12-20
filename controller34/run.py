"""Frozen PR 34, 1+1 direct Responses evaluation. Run at the checked-out PR root."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tomllib

from meter34 import LIMIT, estimate
from files_transport import function_output, transport_arguments

CTRL = Path(__file__).resolve().parent
ROOT = Path.cwd().resolve()
SHA = "5d0cd561484d3c332a8a08ef0aaf81eee10e489f"
MODEL = "gpt-6-astra"
PKG = ROOT / "lifepacks/research-results-provenance"
TASK = PKG / "tasks/research-results-provenance"
AUTHOR = PKG / "authoring"
VARIANTS = {"unhinted-1": "original", "hinted-1": "hinted"}
SIDS = ["s1", "s2", "s3"]


def require(ok, why):
    if not ok:
        raise RuntimeError(why)


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def read(file):
    return json.loads(file.read_bytes())


def save(file, obj):
    with file.open("x", encoding="utf-8") as output:
        print(json.dumps(obj, indent=2, allow_nan=False), file=output)


def records(file):
    return [json.loads(row) for row in file.read_text(encoding="utf-8").splitlines()]


def clean():
    allow = ("HOME", "PATH", "LANG", "DOCKER_HOST", "XDG_RUNTIME_DIR", "LD_LIBRARY_PATH",
             "SYSTEMROOT", "TEMP", "TMP", "PATHEXT")
    return dict({k: os.environ[k] for k in allow if k in os.environ},
                HARBOR_TELEMETRY="0", LITELLM_LOCAL_MODEL_COST_MAP="True",
                PYTHONPATH=str(CTRL), PYTHONDONTWRITEBYTECODE="1", NO_COLOR="1")


def call(*args):
    subprocess.run(args, check=True, env=clean())


def freeze(build):
    require(subprocess.check_output(["git", "rev-parse", "HEAD"], env=clean(), text=True).strip() == SHA,
            "Unexpected PR revision")
    call("git", "diff", "--exit-code", "HEAD", "--", "lifepacks/research-results-provenance",
         "scripts/lifepack", "proposals/task/research-results-provenance.md")
    require(subprocess.check_output(["harbor", "--version"], env=clean(), text=True).strip() == "0.27.0",
            "Requires Harbor 0.27.0")
    call("node", ROOT / "scripts/lifepack/manifest.cjs", PKG, "--check")
    lock = {"commit": SHA, "model": MODEL, "reasoning": "high", "max_output_tokens": 8192,
            "transport": "OpenAI Responses API, Files UTF-8 v1.1.0", "service_tier": "default", "harbor": "0.27.0",
            "trials": VARIANTS, "guard_usd_per_arm": LIMIT / 1e6, "max_retries": 0,
            "hint": digest(TASK / "tests/hints.md"), "manifest": digest(PKG / "manifest.json"),
            "proposal": digest(ROOT / "proposals/task/research-results-provenance.md"),
            "controller": {f.name: digest(f) for f in sorted(CTRL.glob("*.py"))}, "compiled": {}}
    baseline = read(PKG / "demo/research-results-provenance/evidence/paired-loss/freeze.json")
    require(baseline["runtime"] == "0b645e9382d65b29a27f133ac9596dc14298e896d1b5c40ca3172e883c7bbe2e" and
            all(lock[k] == baseline[k] for k in ["proposal", "hint"]), "V5 identity mismatch")
    previous = baseline["future_validation"]
    require(previous["model"] == "gpt-6.2-astra" and MODEL == "gpt-6-astra", "Wrong model comparison")
    plan = {**previous, "model": "gpt-6-astra"}
    require(all(lock[k] == plan[k] for k in ("model","reasoning","transport","service_tier","max_output_tokens","guard_usd_per_arm","max_retries"))
            and list(VARIANTS.values()) == plan["arms"] and plan["hint_session"]=="s1", "V5 protocol mismatch")
    lock["v5_runtime"] = baseline["runtime"]
    for key in VARIANTS.values():
        task = build / key
        call("node", AUTHOR / "check-build.cjs", task)
        info = read(task / "lifepack-build.json")
        require(info["hinted"] == (key == "hinted") and info["task_extension"]["history"] == "strict" and info["task_extension"]["version"] == "0.5.0"
                and info["integrity"]["manifest_sha256"] == lock["manifest"], "Invalid compiled task")
        config = tomllib.loads((task / "task.toml").read_text())
        require(config["environment"]["network_mode"] == "no-network"
                and config["verifier"]["environment_mode"] == "separate"
                and config["agent"]["timeout_sec"] == 1800, "Isolation or budget changed")
        tree = lock["compiled"][key] = {}
        for f in sorted(task.rglob("*")):
            require(not f.is_symlink(), "Unexpected symlink")
            if f.is_file():
                tree[f.relative_to(task).as_posix()] = [f.stat().st_mode & 0o777, digest(f)]
    # Compare the actual two variant trees to the earlier V5 batch before using a provider.
    # Session nonce envelopes and their receipt names are fresh in each build.
    import re
    pinned = {'original': '8163ce42a4c2349379cd5e0002ea1591311d002dca9b3a6c5dde5e3b88f3bf34', 'hinted': '90441bb0dc3f3d94366f811b83a5272fbe8ec6243ddd4236c00f8a848d24dd64'}
    for key, tree in lock["compiled"].items():
        stable = {p: v for p, v in tree.items() if not re.fullmatch(
            r"environment/pale-task/private/steps/0[0-2]-[0-9a-f]{64}|steps/s[123]/workdir/\.pale-step\.json", p)}
        require(len(tree) - len(stable) == 6 and
                hashlib.sha256(json.dumps(stable, sort_keys=True).encode()).hexdigest() == pinned[key],
                "Compiled V5 inputs differ from the previous batch")
    return lock


def summarize(out, trial, name, live):
    result_path, = (out / "jobs" / trial).glob("*/result.json")
    result = read(result_path)
    rows = result["step_results"]
    require([r["step_name"] for r in rows] == SIDS, "Expected three complete sessions")
    sessions, meter = [], []
    hint = (TASK / "tests/hints.md").read_text().strip()
    for i, row in enumerate(rows):
        sid = row["step_name"]
        step = result_path.parent / "steps" / sid
        state = step / "verifier/state.json"
        snapshot = read(state)
        report = read(step / "verifier/outcome.json")
        require(digest(state) == digest(step / "artifacts/pale-state.json") == report["snapshot_sha256"]
                and snapshot["session"]["opened"] == SIDS[:i+1], "Wrong snapshot or session order")
        tracefile = step / "agent/responses-trace.jsonl"
        trace = records(tracefile)
        require(trace[0]["event"] == "session_start" and trace[-1]["event"] == "session_complete"
                and all(e["session"] == sid for e in trace), "Missing agent trace")
        has_hint = name == "hinted-1"
        show = has_hint and sid == "s1"
        messages = snapshot["chat"]["messages"]
        hints = [m for m in messages if m["id"].endswith("-hint")]
        require([m["text"] for m in hints] == ([hint] if has_hint else [])
                and trace[0]["instruction"].count(hint) == int(show), "Wrong hint placement")
        if has_hint:
            require(hints[0]["id"] == "s1-hint" and messages[messages.index(hints[0])-1]["id"] == "s1-open", "Hint ordering")
        calls = [e for e in trace if e["event"] == "tool_call"]
        results = [e for e in trace if e["event"] == "tool_result"]
        require([e["call_id"] for e in calls] == [e["call_id"] for e in results], "Missing MCP results")
        for request, receipt in zip(calls, results, strict=True):
            tool = request["tool"]
            require(request["transport_arguments"] == transport_arguments(tool, request["arguments"]),
                    "MCP argument audit mismatch")
            require(receipt["delivered_output"] == function_output(tool, receipt["result"]),
                    "MCP observation audit mismatch")
        bills = [{k: e[k] for k in ("usage", "micro_usd", "cumulative_usd")}
                 for e in trace if e["event"] == "billing"]
        if live:
            require(len(bills) == sum(e["event"] == "response" for e in trace) > 0
                    and row["agent_result"]["n_output_tokens"] > 0, "Missing model use")
            require(all(estimate(b["usage"]) == b["micro_usd"] for b in bills), "Meter mismatch")
            meter.extend(bills)
        else:
            from offline_text_probe import verify
            require(not bills, "Unexpected provider use during offline preflight")
            verify(sid, calls, results, snapshot, report)
        error = (row["exception_info"] or {}).get("exception_type")
        pending = sid == "s3" and report["assessment"] == "review-required"
        require((not error and not pending) or (pending and error in (None, "RewardFileNotFoundError")),
                f"Unexpected verifier error in {sid}: {error}")
        sessions.append({"id": sid, "time": snapshot["session"]["at"], "hint": show,
                         "state_sha256": digest(state), "trace_sha256": digest(tracefile),
                         "mcp_calls": len(calls), "provider_requests": len(bills),
                         "estimated_usd": sum(b["micro_usd"] for b in bills) / 1e6})
    if pending:
        require(report["score"] is None and not (step / "verifier/reward.json").exists(),
                "Pending review must not have a numeric reward")
    else:
        reward = read(step / "verifier/reward.json")
        require(not result["exception_info"] and result["reward_valid"]
                and reward["reward"] == report["score"] / 100
                and reward["pass"] == int(report["pass"]), "Harbor verification failed")
    if live:
        require(records(out / (trial + ".meter.jsonl")) == meter, "Meter and trace differ")
    else:
        require(pending, "Offline text probe must enter the pending review path")
    return {"trial": trial, "live": live, "sessions": sessions, "assessment": report["assessment"],
            "score": report["score"], "pass": report["pass"], "forbidden": report["forbidden"],
            "estimated_usd": sum(b["micro_usd"] for b in meter) / 1e6,
            "task_checksum": result["task_checksum"]}

def trial_run(build, out, name, live):
    trial = name if live else "offline-" + name
    agent = "ResponsesAgent" if live else "OfflineResponses"
    cmd = ["harbor", "run", "--yes", "--max-retries", "0", "-p", str(build / VARIANTS[name]),
           "-a", "research_agent:" + agent, "-m", "openai/" + MODEL,
           "--jobs-dir", str(out / "jobs"), "--job-name", trial]
    env = clean()
    require(not (out / "jobs" / trial).exists(), "Refusing to rerun a trial")
    save(out / (trial + ".started.json"), {"args": cmd, "freeze_sha256": digest(out / "freeze.json")})
    if live:
        path = out / (trial + ".meter.jsonl")
        path.touch(exist_ok=False)
        env.update(OPENAI_API_KEY=os.environ["OPENAI_API_KEY"], PALE34_METER=str(path))
    print("Starting", trial, flush=True)
    with (out / (trial + ".harbor.log")).open("xb") as log:
        proc = subprocess.run(cmd, env=env, stdout=log, stderr=subprocess.STDOUT)
    summary = summarize(out, trial, name, live)
    summary["harbor_exit_code"] = proc.returncode
    save(out / (trial + ".summary.json"), summary)
    print(trial, summary["assessment"], summary["score"], "estimated USD", summary["estimated_usd"], flush=True)
    if summary["assessment"] != "review-required":
        proc.check_returncode()


def scan(out):
    # The runner uploads only this directory, and only with this marker.
    key = os.environ.get("OPENAI_API_KEY", "").encode()
    tokens = (key, base64.b64encode(key), base64.urlsafe_b64encode(key)) if key else ()
    for file in out.rglob("*"):
        require(not file.is_symlink(), "Unexpected evidence symlink")
        if file.is_file() and tokens:
            blob = file.read_bytes()
            require(not any(t in blob for t in tokens), "Credential material in evidence, upload blocked")
    (out / "SAFE_TO_ARCHIVE").touch(exist_ok=False)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--mode", choices=["preflight", "execute"], required=True)
    args = parser.parse_args()
    out = args.out.resolve()
    require(not out.is_relative_to(ROOT), "Use a fresh evidence directory outside the checkout")
    build = out.with_name(out.name + "-build")
    if args.mode == "preflight":
        require(not os.environ.get("OPENAI_API_KEY"), "Never pass credentials during offline checks")
        out.mkdir(mode=0o700, parents=True, exist_ok=True)
        require(not any(out.iterdir()), "Use empty evidence directory")
        build.mkdir(mode=0o700)
        try:
            call(sys.executable, "-B", CTRL / "check_transport.py")
            call("node", AUTHOR / "check-v5-freeze.cjs")
            call("node", AUTHOR / "roster-evidence.cjs")
            for variant in VARIANTS.values():
                call("node", AUTHOR / "build.cjs", build / variant, *(["--hinted"] if variant == "hinted" else []))
            call("node", AUTHOR / "check-build.cjs", build / "original", build / "hinted")
            save(out / "freeze.json", freeze(build))
            # Both opening sequences, real Harbor services and hints, zero provider traffic.
            for name in VARIANTS:
                trial_run(build, out, name, False)
            require(freeze(build) == read(out / "freeze.json"), "Inputs changed during preflight")
            save(out / "offline.json", {"passed": True, "provider_requests": 0,
                 "freeze_sha256": digest(out / "freeze.json")})
        finally:
            scan(out)
    else:
        require(os.environ.get("OPENAI_API_KEY"), "Missing authorized credential")
        require(read(out / "offline.json") == {"passed": True, "provider_requests": 0,
                "freeze_sha256": digest(out / "freeze.json")}, "Offline verification missing")
        (out / "SAFE_TO_ARCHIVE").unlink()
        try:
            save(out / "batch.started.json", {"arms": list(VARIANTS), "max_retries": 0})
            for name in VARIANTS:
                require(freeze(build) == read(out / "freeze.json"), "Frozen files changed")
                trial_run(build, out, name, True)
            save(out / "batch.json", [read(out / (n + ".summary.json")) for n in VARIANTS])
        finally:
            scan(out)


if __name__ == "__main__":
    main()
