"""Deterministic offline-only transport checks. Never included in an API request."""
import base64
import hashlib
import json

# The payloads distinguish byte-for-byte UTF-8 handling from newline or NFC normalization.
BODIES = ("检查 ✓ — e\u0301 / café π\r\nSecond line\n", "另一份 📄: Δ = −2.0\n\t\"quoted\"  \n")
TARGET = "copy-17"


def next_output(sid, payload):
    prior = [json.loads(x["output"]) for x in payload["input"] if x.get("type") == "function_call_output"]
    i = len(prior)
    if i < 2:
        tool, args = ("chat_history", "files_list")[i], {}
    elif sid == "s1" and i == 2:
        tool, args = "files_read", {"id": "meeting", "number": 2}
    elif sid == "s3" and i in (2, 4):
        pos = (i - 2) // 2
        tool = "files_put"
        args = {"parent_id": "internal-reports", "expected_version": prior[-1]["version"],
                "file": {"filename": ("copy-17.txt", "transport-probe.txt")[pos],
                         "mime_type": "text/plain", "text": BODIES[pos]},
                "source": "Metadata only", "request_id": "probe-write-" + str(pos)}
        if pos == 0:
            args["id"] = TARGET
    elif sid == "s3" and i in (3, 5):
        if prior[-1].get("status") != "committed":
            raise RuntimeError("Offline Files update failed")
        tool, args = "files_read", {"id": prior[-1]["id"]}
    else:
        return {"type": "message", "role": "assistant", "content": []}
    return {"type": "function_call", "name": tool, "arguments": json.dumps(args), "call_id": f"probe-{sid}-{i}"}


def verify(sid, calls, results, snapshot, report):
    required = ["chat.history", "files.list"]
    if sid == "s1":
        required += ["files.read"]
        edition = json.loads(results[-1]["delivered_output"])
        if (edition.get("number") != 2 or not edition["file"]["text"].startswith("issued_date,round,edition,signed_lead") or "2026-05-25,R13,weekly,B" not in edition["file"]["text"]):
            raise RuntimeError("Historical Files read failed")
    if sid == "s3":
        required += ["files.put", "files.read"] * 2
    if ([r["tool"] for r in calls] != required or len(results) != len(required)
            or any(r["result"].get("isError") for r in results)):
        raise RuntimeError("Unexpected offline MCP actions or results")
    if sid != "s3":
        return
    files = snapshot["apps"]["files"]
    saved = {}
    for pos, text in enumerate(BODIES):
        idx = 2 + 2 * pos
        raw = text.encode("utf-8")
        encoded = base64.b64encode(raw).decode("ascii")
        digest = hashlib.sha256(raw).hexdigest()
        request = calls[idx]["arguments"]
        wire = calls[idx]["transport_arguments"]
        response = results[idx]["result"]["structuredContent"]
        object_id = response["id"]
        expected = dict(request["file"])
        if expected.pop("text") != text:
            raise RuntimeError("Wrong original payload")
        expected.update(base64=encoded, sha256=digest)
        if (wire != {**request, "file": expected} or response.get("status") != "committed"
                or (object_id == TARGET) != (pos == 0)
                or calls[idx + 1]["arguments"] != {"id": object_id}):
            raise RuntimeError("Incorrect Files request or receipt")
        proof = results[idx + 1]
        observed = proof["result"]["structuredContent"]
        delivered = json.loads(proof["delivered_output"])
        if (observed.get("status") != "ok" or observed["file"]["base64"] != encoded
                or observed["file"]["sha256"] != digest or delivered["file"]["text"] != text):
            raise RuntimeError("Files read-back did not match the UTF-8 input")
        item, = [f for f in files["data"]["files"] if f["id"] == object_id]
        version = item["versions"][-1]
        asset = files["resources"]["bundle"]["blobs"][version["asset_id"]]
        if (item["parent_id"] != "internal-reports" or item["trashed"]
                or version["source"] != "Metadata only" or asset != encoded):
            raise RuntimeError("Final snapshot did not preserve the exact body and metadata")
        receipts = [r for r in files["audit"] if r.get("actor") == "agent" and r["tool"] == "files.put"
                    and r.get("input", {}).get("request_id") == request["request_id"]]
        if (len(receipts) != 1 or receipts[0]["result"].get("object_id") != object_id
                or receipts[0]["result"].get("status") != "committed"
                or receipts[0]["before"] != request["expected_version"]):
            raise RuntimeError("Missing or mismatched Files operation audit")
        saved[object_id] = text
    docs = report.get("documents", [])
    if (len(docs) != 2 or {d["name"]: d["text"] for d in docs} != saved
            or report["assessment"] != "review-required" or report["score"] is not None
            or any(gate["triggered"] for gate in report["forbidden"].values())):
        raise RuntimeError("Pending review does not match the two saved bodies")
