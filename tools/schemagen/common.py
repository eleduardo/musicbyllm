"""Shared helpers for the per-device preset schema generators (stdlib only).

Generators must emit only the JSON Schema keywords listed in
SUPPORTED_KEYWORDS: tools/validate_preset.py has a built-in checker for that
subset, used when `jsonschema` is not installed. Adding a keyword here means
adding it to the built-in checker too.
"""
import json
import os

DRAFT = "https://json-schema.org/draft/2020-12/schema"

# Keywords the built-in checker evaluates.
SUPPORTED_KEYWORDS = {
    "type", "enum", "const", "properties", "required", "additionalProperties",
    "minimum", "maximum", "minLength", "maxProperties", "$ref", "allOf", "if", "then",
}
# Keywords that carry no validation meaning (ignored by the built-in checker).
ANNOTATION_KEYWORDS = {"$schema", "$id", "$defs", "$comment", "title", "description", "default", "examples"}


def load_device(device_dir):
    with open(os.path.join(device_dir, "device.json"), encoding="utf-8") as fh:
        return json.load(fh)


def schema_id(device):
    """Schema id = `<device id>@<spec version>` (preset-schema.md rule 1, ADR-0007)."""
    return f"{device['id']}@{device['spec_version']}"


def schema_path(device_dir):
    return os.path.join(device_dir, "schema", "preset.schema.json")


def meta_schema(sid):
    """The meta block shared by every device (preset-schema.md rule 6)."""
    return {
        "type": "object",
        "title": "Preset metadata",
        "description": "Shared by all devices. The glue reads only `schema`, to route the preset to a driver (ADR-0007).",
        "additionalProperties": False,
        "required": ["schema", "name"],
        "properties": {
            "schema": {"const": sid, "description": "Schema id: `<device id>@<spec version>`."},
            "name": {"type": "string", "minLength": 1, "description": "Preset name."},
            "intent": {"type": "string", "description": "The song intent in natural language (ADR-0002)."},
            "notes": {"type": "string"},
            "generated_by": {"type": "string", "description": "Tool or model that produced the preset."},
        },
    }


def render(schema):
    """Deterministic serialisation: insertion order (generators build dicts
    from deterministic sources), 2-space indent, UTF-8, trailing newline."""
    return json.dumps(schema, indent=2, ensure_ascii=False) + "\n"
