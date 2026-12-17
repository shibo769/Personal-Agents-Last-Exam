"""Lossless, audited encoding of plain-text bodies at the Files MCP boundary."""
import base64
import binascii
from copy import deepcopy
import hashlib
import json


def function_schema(tool):
    schema = tool["inputSchema"]
    description = tool.get("description", "")
    if tool["name"] == "files.put":
        schema = deepcopy(schema)
        binary = schema["properties"]["file"]
        if (binary.get("additionalProperties") is not False
                or not {"filename", "mime_type", "base64", "sha256"} <= set(binary["required"])
                or "text/plain" not in binary["properties"]["mime_type"]["enum"]):
            raise RuntimeError("Unexpected native Files attachment schema")
        text = deepcopy(binary)
        for key in ("base64", "sha256"):
            del text["properties"][key]
            text["required"].remove(key)
        text["properties"]["mime_type"] = {"type": "string", "enum": ["text/plain"]}
        text["properties"]["text"] = {"type": "string", "description": "Literal UTF-8 text for the saved file."}
        text["required"].append("text")
        schema["properties"]["file"] = {"anyOf": [text, binary]}
        description = ("Create a file or append an immutable file version. For text/plain use file.text "
                       "with filename and mime_type. The client encodes the body and computes its SHA-256. "
                       "Alternatively supply file.base64 and file.sha256 together without file.text. "
                       "The optional source field is metadata only.")
    elif tool["name"] == "files.read":
        description += " Verified UTF-8 text/plain files also include file.text."
    return description, schema


def transport_arguments(tool, arguments):
    # Invalid or mixed forms are not repaired. The native schema disallows
    # file.text, so the service sees the attempted operation and rejects it.
    file = arguments.get("file")
    if (tool != "files.put" or not isinstance(file, dict) or file.get("mime_type") != "text/plain"
            or not isinstance(file.get("text"), str) or "base64" in file or "sha256" in file):
        return arguments
    try:
        raw = file["text"].encode("utf-8", "strict")
    except UnicodeEncodeError:
        return arguments
    encoded = {k: v for k, v in file.items() if k != "text"}
    encoded.update(base64=base64.b64encode(raw).decode("ascii"), sha256=hashlib.sha256(raw).hexdigest())
    # Preserve every other input field, including id, destination, expected
    # version, request id, filename, metadata and unknown fields for validation.
    return {**arguments, "file": encoded}


def function_output(tool, result):
    content = result.get("content")
    if isinstance(content, list) and len(content) == 1 and content[0].get("type") == "text":
        original = content[0]["text"]
    else:
        original = json.dumps(result, allow_nan=False, separators=(",", ":"))
    if tool != "files.read" or result.get("isError"):
        return original
    try:
        data = json.loads(original)
        if not isinstance(data, dict) or data.get("status") != "ok":
            return original
        file = data.get("file")
        if not isinstance(file, dict) or file.get("mime_type") != "text/plain":
            return original
        raw = base64.b64decode(file["base64"], validate=True)
        if hashlib.sha256(raw).hexdigest() != file["sha256"]:
            return original
        file["text"] = raw.decode("utf-8", "strict")
    except (KeyError, TypeError, ValueError, binascii.Error):
        return original
    return json.dumps(data, allow_nan=False, separators=(",", ":"))
