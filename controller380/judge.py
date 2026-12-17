"""Finish an archived rev-04 trial, with at most one snapshot-bound E5 call.

Run from the frozen task checkout: python3 judge.py JOB_DIR OUTPUT_DIR COMPILED_TASK
JOB_DIR is one Harbor job, containing exactly one trial. Original files stay intact.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tomllib


PACKAGE = Path("lifepacks/scoped-manuscript-revision").resolve()
SESSIONS = ["s1", "s2", "s3"]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_bytes())


def save(path, data):
    with path.open("x", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write("\n")


def snapshots(job):
    trials = list(job.glob("*/steps/s3/artifacts/pale-state.json"))
    require(len(trials) == 1, "Expected exactly one three-session trial")
    steps = trials[0].parents[2]
    for i, sid in enumerate(SESSIONS, 1):
        step = steps / sid
        state = read(step / "artifacts/pale-state.json")
        require(state["task_id"] == "scoped-manuscript-revision"
                and state["session"]["id"] == sid
                and state["session"]["opened"] == SESSIONS[:i]
                and state["shell_audit"]["covered_sessions"] == SESSIONS[:i],
                f"Incomplete snapshot or shell audit for {sid}")
        with (step / "agent/responses-trace.jsonl").open(encoding="utf-8") as f:
            events = [(row["session"], row["event"]) for row in map(json.loads, f)]
        require(events and events[0] == (sid, "session_start")
                and events[-1] == (sid, "session_complete")
                and all(s == sid and e != "session_error" for s, e in events),
                f"Incomplete model trace for {sid}")
    return trials[0], steps / "s3/verifier"


def score_check(outcome, reward):
    require(outcome["status"] == "scored" and outcome["audit_status"] == "complete"
            and "judge_request" not in outcome, "Unresolved verdict")
    scores = outcome["scores"]
    maxima = dict(E1=40, E2=24, E3=12, E4=12, E5=12)
    require(scores.keys() == maxima.keys()
            and all(0 <= scores[k] <= maxima[k] for k in maxima)
            and sum(scores.values()) == outcome["total"], "Invalid rubric total")
    items = outcome["details"]["E5"]
    require(len(items) == 12 and all(type(v) is bool for v in items.values())
            and sum(items.values()) == scores["E5"], "Unresolved E5 item")
    gates = outcome["gates"]
    require(set(gates) == {"sites", "deferred", "readable", "build"}, "Missing pass gate")
    passed = outcome["total"] >= 95 and all(gates.values()) and not outcome["F1"]
    require(outcome["full_pass"] is passed and reward == {
        "reward": 0 if outcome["F1"] else outcome["total"] / 100,
        "pass": int(passed)}, "Reward differs from outcome")


def image_id(task):
    config = tomllib.loads((task / "task.toml").read_text(encoding="utf-8"))
    tag = config["environment"]["docker_image"]
    require(tag in ("pale-pair380:unhinted", "pale-pair380:hinted"), "Unexpected image")
    image = subprocess.check_output(
        ["docker", "image", "inspect", "--format", "{{.Id}}", tag], text=True).strip()
    require(re.fullmatch("sha256:[0-9a-f]{64}", image), "Missing local image")
    return image


def replay(task, image, snapshot, output, decision=None):
    """Use the compiled verifier in a fresh network-disabled container."""
    output.mkdir()
    cmd = ["docker", "run", "--rm", "--pull=never", "--network=none", "--read-only",
           "--security-opt=no-new-privileges", "--cap-drop=ALL", "--pids-limit=128",
           "--cpus=2", "--memory=3g", "--user", f"{os.getuid()}:{os.getgid()}",
           "--tmpfs", "/tmp:rw,size=1g,mode=1777", "--workdir", "/tmp", "-e", "HOME=/tmp",
           "-e", "PYTHONDONTWRITEBYTECODE=1", "-e", "PALE_STATE_FILE=/trusted/state.json",
           "-e", "PALE_LOG_DIR=/logs/check", "-v", f"{task / 'tests'}:/tests:ro",
           "-v", f"{snapshot}:/trusted/state.json:ro", "-v", f"{output}:/logs/check:rw"]
    if decision:
        cmd += ["-v", f"{decision}:/trusted/decision.json:ro",
                "-e", "PALE_E5_VERDICT=/trusted/decision.json"]
    cmd += ["--entrypoint", "/bin/bash", image, "/tests/test.sh"]
    with (output / "replay.log").open("xb") as log:
        process = subprocess.run(cmd, timeout=650, stdout=log, stderr=subprocess.STDOUT,
                                 env={k: v for k, v in os.environ.items() if k != "OPENAI_API_KEY"})
    require(process.returncode == (0 if decision else 3), "Unexpected verifier replay exit")
    return read(output / "outcome.json")


def adjudicate(payload, output):
    import httpx
    key = os.getenv("OPENAI_API_KEY")
    require(key, "Missing judge credential")
    # Persist the attempted call even on an interrupted connection. No retries.
    save(output / "started.json", {"model": payload["model"]})
    # JSON mode checks input messages. Place the unchanged instructions
    # in the developer role and preserve the complete user evidence verbatim.
    wire = dict(payload)
    wire["input"] = [{"role": "developer", "content": wire.pop("instructions")},
                     {"role": "user", "content": payload["input"]}]
    save(output / "wire.json", wire)
    with httpx.Client(timeout=300, trust_env=False, follow_redirects=False,
                      transport=httpx.HTTPTransport(retries=0, trust_env=False)) as client:
        reply = client.post("https://api.openai.com/v1/responses", json=wire,
                            headers={"Authorization": "Bearer " + key})
    with (output / "response.json").open("xb") as f:
        f.write(reply.content)
    require(reply.status_code == 200, f"Judge HTTP {reply.status_code}")
    response = reply.json()
    require(response.get("usage"), "Missing judge usage")
    return response


def main(job, output, task):
    output.mkdir(parents=True, exist_ok=True)
    require(not any(output.iterdir()), "Use an empty judge directory")
    state, verifier = snapshots(job)
    original = result = read(verifier / "outcome.json")
    require(original["audit_status"] == "complete", "Incomplete F1 audit")
    sha = hashlib.sha256(state.read_bytes()).hexdigest()
    usage = None
    if original["status"] == "pending-judge":
        require(not (verifier / "reward.json").exists(), "Unexpected pending reward")
        sys.path.insert(0, str(PACKAGE / "authoring"))
        from judge_response import bind, JUDGE, digest
        from handoff import INSTRUCTION
        req = original["judge_request"]
        payload = req["payload"]
        require(req["sha256"] == digest(payload)
                and payload == dict(JUDGE, instructions=INSTRUCTION, input=payload["input"],
                                    text={"format": {"type": "json_object"}})
                and json.loads(payload["input"])["snapshot_sha256"] == sha,
                "Invalid request configuration or snapshot digest")
        save(output / "request.json", req)
        image = image_id(task)
        before = replay(task, image, state, output / "baseline")
        require(before == original, "Pending outcome did not reproduce before judging")
        response = adjudicate(payload, output)
        usage = response["usage"]
        decision = bind(original, response)
        save(output / "decision.json", decision)
        require(hashlib.sha256(state.read_bytes()).hexdigest() == sha, "Snapshot changed")
        verifier = output / "replay"
        result = replay(task, image, state, verifier, output / "decision.json")
        require(result["judge_response"] == decision
                and all(result[k] == original[k] for k in ("F1", "audit_status", "gates"))
                and all(result["scores"][k] == original["scores"][k]
                        for k in ("E1", "E2", "E3", "E4")), "Replay changed non-judge results")
    reward = read(verifier / "reward.json")
    score_check(result, reward)
    summary = {k: result[k] for k in ("status", "scores", "total", "full_pass", "F1",
                                      "audit_status", "gates")}
    summary.update(snapshot_sha256=sha, reward=reward, judge_usage=usage,
                   original_status=original["status"])
    save(output / "summary.json", summary)
    print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    main(*(Path(arg).resolve() for arg in sys.argv[1:]))
