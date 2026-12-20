"""One serial Harbor trial. Refuse the next request after the observed spend reaches $3."""
import json
import os
from pathlib import Path

LIMIT = 3_000_000  # micro-USD, aggregated across the three sessions of one arm


def remaining():
    path = Path(os.environ["PALE34_METER"])
    used = sum(json.loads(line)["micro_usd"] for line in path.read_text().splitlines())
    if used >= LIMIT:
        raise RuntimeError("Reached the USD 3 trial guard, no additional request allowed")
    return LIMIT - used


def estimate(usage):
    # https://developers.openai.com/api/docs/models/gpt-6-astra
    if not isinstance(usage, dict):
        raise RuntimeError("No provider usage available")
    inputs = usage.get("input_tokens")
    outputs = usage.get("output_tokens")
    detail = usage.get("input_tokens_details") or {}
    hits = detail.get("cached_tokens", 0)
    writes = detail.get("cache_write_tokens", detail.get("cache_write_input_tokens", 0))
    if not all(type(x) is int and x >= 0 for x in (inputs, outputs, hits, writes)) or hits + writes > inputs:
        raise RuntimeError("Malformed provider usage")
    long = inputs > 272_000
    # 30-minute writes are $12.50/M vs ordinary $10/M. No extended retention.
    tenths = (100 * (inputs - hits - writes) + 10 * hits + 125 * writes) * (2 if long else 1)
    tenths += (750 if long else 500) * outputs
    return (tenths + 9) // 10


def charge(usage):
    before = remaining()
    cost = estimate(usage)
    record = {"usage": usage, "micro_usd": cost, "cumulative_usd": (LIMIT - before + cost) / 1_000_000}
    with Path(os.environ["PALE34_METER"]).open("a", encoding="utf-8") as stream:
        print(json.dumps(record, allow_nan=False), file=stream)
    return record
