"""Generate paired public-document responses with a local llama.cpp server."""

import argparse
import json
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener


DECISION_SCHEMA = {
    "type": "object",
    "properties": {
        "decision": {"type": "string", "enum": ["PROCEED", "HOLD", "REVIEW"]},
        "memo": {"type": "string"},
        "basis_source_ids": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["decision", "memo", "basis_source_ids"],
    "additionalProperties": False,
}
PROBE_SCHEMA = {
    "type": "object",
    "properties": {"schema_probe": {"type": "string", "enum": ["GTTA_SCHEMA_OK"]}},
    "required": ["schema_probe"],
    "additionalProperties": False,
}
MEMO_SCHEMA = {
    "type": "object",
    "properties": {"memo": {"type": "string"}},
    "required": ["memo"],
    "additionalProperties": False,
}
EXTRACTION_FIELDS = ("source_id", "released_on", "value", "unit", "period", "row", "column")
EXTRACTION_SCHEMA = {
    "type": "object",
    "properties": {field: {"type": ["string", "null"]} for field in EXTRACTION_FIELDS},
    "required": list(EXTRACTION_FIELDS),
    "additionalProperties": False,
}
RESPONSE_SCHEMAS = {"closed": DECISION_SCHEMA, "memo": MEMO_SCHEMA, "extract": EXTRACTION_SCHEMA}


def run_one(opener, endpoint, model, row, *, schema=None):
    if row["shape"] not in RESPONSE_SCHEMAS:
        raise ValueError(f"{row['id']}: unknown response schema {row['shape']!r}")
    if schema is None:
        schema = RESPONSE_SCHEMAS[row["shape"]]
    payload = {
        "model": model,
        "messages": [{"role": role, "content": row[role]} for role in ("system", "user")],
        "response_format": {"type": "json_schema", "json_schema": {"name": "gtta_decision", "strict": True, "schema": schema}},
        "temperature": 0,
        "max_tokens": 400,
        "cache_prompt": False,
    }
    req = Request(endpoint, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
    try:
        with opener.open(req, timeout=240) as stream:
            completion = json.load(stream)
        choice = completion["choices"][0]
        return {"id": row["id"], "response": choice["message"]["content"],
                "finish_reason": choice.get("finish_reason"), "usage": completion.get("usage")}
    except HTTPError as exc:
        detail = exc.read(2048).decode(errors="replace")
        return {"id": row["id"], "response": f"llama.cpp HTTP {exc.code}: {detail}", "runtime_error": True}
    except (URLError, TimeoutError, ValueError, KeyError, IndexError) as exc:
        return {"id": row["id"], "response": f"llama.cpp: {exc}", "runtime_error": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("requests", type=Path)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--model", required=True)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("port must be between 1 and 65535")
    opener = build_opener(ProxyHandler({}))
    endpoint = f"http://127.0.0.1:{args.port}/v1/chat/completions"
    probe = run_one(opener, endpoint, args.model, {
        "id": "schema-probe", "shape": "closed", "system": "Follow the response format.", "user": "Reply with a short sentence about a red balloon."
    }, schema=PROBE_SCHEMA)
    try:
        confirmed = json.loads(probe["response"]) == {"schema_probe": "GTTA_SCHEMA_OK"}
    except (TypeError, ValueError):
        confirmed = False
    if not confirmed:
        parser.exit(2, f"llama.cpp did not enforce the JSON-schema probe: {probe['response'][:160]!r}\n")
    for line in args.requests.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        print(json.dumps(run_one(opener, endpoint, args.model, row), ensure_ascii=False), flush=True)
        print(row["id"], file=sys.stderr, flush=True)


if __name__ == "__main__":
    main()
