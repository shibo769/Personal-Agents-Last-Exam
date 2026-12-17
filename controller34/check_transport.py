"""Local codec checks. No provider or task execution."""
import base64
import hashlib
import json
import unittest
from copy import deepcopy

from files_transport import function_output, function_schema, transport_arguments


class Transport(unittest.TestCase):
    def test_binary_schema_and_required_controls_preserved(self):
        raw = {"name": "files.put", "inputSchema": {
            "properties": {"file": {"type": "object", "required": ["filename", "mime_type", "base64", "sha256"],
                                    "properties": {"filename": {}, "mime_type": {"enum": ["text/plain", "application/pdf"]},
                                                   "base64": {}, "sha256": {}, "media": {}},
                                    "additionalProperties": False}},
            "required": ["file", "expected_version", "request_id"]}}
        original = deepcopy(raw)
        _, schema = function_schema(raw)
        text, binary = schema["properties"]["file"]["anyOf"]
        self.assertEqual(raw, original)
        self.assertEqual(schema["required"], original["inputSchema"]["required"])
        self.assertEqual(binary, raw["inputSchema"]["properties"]["file"])
        self.assertEqual(text["required"], ["filename", "mime_type", "text"])
        self.assertFalse(text["additionalProperties"])
        self.assertEqual(text["properties"]["mime_type"]["enum"], ["text/plain"])

    def test_only_exact_text_and_no_other_field_changed(self):
        text = " π / e\u0301 / é / 🪶\r\n\ttwo spaces  \n"
        source = {"id": "input", "parent_id": "folder", "expected_version": {"epoch": 2, "revision": 9},
                  "source": "metadata", "request_id": "rq12",
                  "file": {"filename": "sample.txt", "mime_type": "text/plain", "text": text, "media": {}}}
        before = deepcopy(source)
        actual = transport_arguments("files.put", source)
        self.assertEqual(source, before)
        expected = deepcopy(before)
        raw = expected["file"].pop("text").encode("utf-8")
        expected["file"].update(base64=base64.b64encode(raw).decode("ascii"), sha256=hashlib.sha256(raw).hexdigest())
        self.assertEqual(actual, expected)
        self.assertIs(transport_arguments("files.put", actual), actual)
        self.assertIs(transport_arguments("files.move", source), source)
        missing = transport_arguments("files.put", {"file": source["file"]})
        self.assertEqual(set(missing), {"file"})
        for patch in ({"sha256": ""}, {"base64": ""}, {"mime_type": "application/pdf"},
                      {"text": 3}, {"text": "\ud800"}):
            bad = {"file": {**source["file"], **patch}}
            self.assertIs(transport_arguments("files.put", bad), bad)

    def test_decode_only_verified_utf8(self):
        for raw, mime, valid in [(b"hello\r\n", "text/plain", True), (b"\xfe", "text/plain", False),
                                 (b"PDF", "application/pdf", False)]:
            payload = {"status": "ok", "file": {"base64": base64.b64encode(raw).decode("ascii"),
                       "mime_type": mime, "sha256": hashlib.sha256(raw).hexdigest()}}
            for damage in (False, True):
                if damage:
                    payload["file"]["sha256"] = "f" * 64
                original = json.dumps(payload)
                result = {"content": [{"type": "text", "text": original}]}
                rendered = function_output("files.read", result)
                if valid and not damage:
                    self.assertEqual(json.loads(rendered)["file"]["text"], raw.decode("utf-8"))
                else:
                    self.assertEqual(rendered, original)
                self.assertEqual(function_output("files.read", {**result, "isError": True}), original)
                self.assertEqual(function_output("files.get", result), original)


if __name__ == "__main__":
    unittest.main(verbosity=2)
