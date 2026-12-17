"""Meter the frozen agent's unmodified API requests before starting another turn."""
import json
import os
from pathlib import Path

from adapter import ResponsesAgent

LIMIT = 97_500_000  # $9.75 in 0.1 microdollars, before a separate E5 judgment

def price(usage):
    n, m = usage["input_tokens"], usage["output_tokens"]
    details = usage["input_tokens_details"]
    cache = details["cached_tokens"]
    writes = details.get("cache_write_tokens", details.get("cache_write_input_tokens", 0))
    ttl = details.get("cache_write_tokens_details") or {}
    short = ttl.get("ttl_30m_tokens", 0)
    long = ttl.get("ttl_12h_tokens", writes - short)
    fresh = n - cache - writes
    if min(fresh, short, long, cache, m) < 0 or short + long != writes or n + m != usage["total_tokens"]:
        raise ValueError("Incomplete pricing data")
    cost = fresh * 80 + cache * 4 + short * 100 + long * 200
    return 2 * cost + m * 600 if n > 272000 else cost + m * 400

class MeteredResponses(ResponsesAgent):
    async def request(self, payload):
        meter = Path(os.environ["TRIAL_LEDGER"])
        rows = [json.loads(line) for line in meter.read_text().splitlines()] if meter.exists() else []
        previous = sum(r["usd_times_10m"] for r in rows)
        if previous >= LIMIT or len(rows) >= 220:
            raise RuntimeError("Trial spending guard reached")
        if payload["model"] != "gpt-6.2-astra" or payload["reasoning"]["effort"] != "high":
            raise RuntimeError("Unexpected model configuration")
        result = await super().request(payload)
        units = price(result["usage"])
        with meter.open("a", encoding="utf8") as f:
            print(json.dumps(dict(response=result["id"], model=result["model"], usage=result["usage"],
                                  usd_times_10m=units)), file=f, flush=True)
        print(f"Turn {len(rows)+1}. Estimated trial cost USD {(previous+units)/1e7:.4f}", flush=True)
        return result
