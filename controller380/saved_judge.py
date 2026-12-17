"""Process only the saved E5 request whose original HTTP 400 carried no verdict."""
import os, base64, gzip, hashlib, json, sys
from pathlib import Path
from judge import PACKAGE, adjudicate, save

sys.path.insert(0, str(PACKAGE / "authoring"))
from judge_response import bind, digest
data = gzip.decompress(base64.b64decode(os.environ.pop("SAVED_REQUEST"), validate=True))
if hashlib.sha256(data).hexdigest() != "1fcc0ca28d434978f25efa97a212977998fa6579a9d0dbc5f39081913bd9d423":
    raise ValueError("Wrong snapshot request")
req = json.loads(data)
if req["sha256"] != digest(req["payload"]):
    raise ValueError("Request digest mismatch")
out = Path(os.environ["RUNNER_TEMP"]) / "evidence/saved-judge"
out.mkdir()
(out/"request.json").write_bytes(data)
response = adjudicate(req["payload"], out)
decision = bind(dict(status="pending-judge", judge_request=req), response)
save(out/"decision.json", decision)
print("Saved one snapshot-bound E5 verdict. Token usage", response["usage"]["total_tokens"])
