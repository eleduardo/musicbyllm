#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Validate preset JSON files against their device schema.

Usage:
  uv run tools/validate_preset.py PRESET.json [...]
  uv run --with jsonschema tools/validate_preset.py PRESET.json   # use jsonschema
  options: --engine auto|jsonschema|builtin   (auto = jsonschema >= 4.0 if installed, else built-in)

The schema is found through `meta.schema` (`<device id>@<spec version>`): every
`modelers/**/device.json` maps its id to `<device dir>/schema/preset.schema.json`.
Errors are printed as `path: message`, e.g. `slots.Amp.params.Drive: 1.5 is
greater than the maximum of 1`. Exit status: 0 all valid, 1 invalid, 2 unreadable.

Without jsonschema, a built-in checker evaluates the keyword subset the
generators emit (schemagen/common.py SUPPORTED_KEYWORDS). It refuses schemas
that use any other keyword rather than silently ignoring them.

This is a convenience check. The driver's entry validation is authoritative
(preset-schema.md rule 8).
"""
import argparse
import glob
import json
import os
import sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)

from schemagen.common import ANNOTATION_KEYWORDS, SUPPORTED_KEYWORDS, load_device, schema_id, schema_path  # noqa: E402


class UnsupportedSchema(Exception):
    pass


class EngineUnavailable(RuntimeError):
    pass


# ---------------------------------------------------------------- schema lookup
def schema_index(repo=REPO):
    index = {}
    for dj in sorted(glob.glob(os.path.join(repo, "modelers", "**", "device.json"), recursive=True)):
        d = os.path.dirname(dj)
        index[schema_id(load_device(d))] = schema_path(d)
    return index


def load_schema(sid):
    path = schema_index().get(sid)
    if path is None or not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


# ---------------------------------------------------------------- built-in checker
def _short(v):
    s = json.dumps(v, ensure_ascii=False)
    return s if len(s) <= 60 else s[:57] + "..."


def _is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _json_equal(a, b):
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if _is_number(a) and _is_number(b):
        return a == b
    return type(a) is type(b) and a == b


_TYPES = {
    "object": lambda v: isinstance(v, dict),
    "array": lambda v: isinstance(v, list),
    "string": lambda v: isinstance(v, str),
    "boolean": lambda v: isinstance(v, bool),
    "null": lambda v: v is None,
    "number": _is_number,
    "integer": lambda v: (isinstance(v, int) and not isinstance(v, bool)) or (isinstance(v, float) and v.is_integer()),
}


def _resolve(root, ref):
    if not ref.startswith("#"):
        raise UnsupportedSchema(f"only local $ref is supported, got {ref!r}")
    node = root
    for part in ref[1:].split("/")[1:]:
        node = node[part.replace("~1", "/").replace("~0", "~")]
    return node


def builtin_errors(schema, instance):
    """Return [(path, message)] for the JSON Schema subset in SUPPORTED_KEYWORDS."""
    errors = []

    def check(s, inst, path):
        if s is True:
            return
        if s is False:
            errors.append((path, f"no value is allowed here (got {_short(inst)})"))
            return
        unknown = set(s) - SUPPORTED_KEYWORDS - ANNOTATION_KEYWORDS
        if unknown:
            raise UnsupportedSchema(f"built-in checker does not support {sorted(unknown)}")
        if "$ref" in s:
            check(_resolve(schema, s["$ref"]), inst, path)
        if "type" in s:
            types = s["type"] if isinstance(s["type"], list) else [s["type"]]
            if not any(_TYPES[t](inst) for t in types):
                errors.append((path, f"{_short(inst)} is not of type {', '.join(map(repr, types))}"))
                return
        if "const" in s and not _json_equal(inst, s["const"]):
            errors.append((path, f"{_short(s['const'])} was expected, got {_short(inst)}"))
        if "enum" in s and not any(_json_equal(inst, e) for e in s["enum"]):
            errors.append((path, f"{_short(inst)} is not one of {json.dumps(s['enum'], ensure_ascii=False)}"))
        if _is_number(inst):
            if "minimum" in s and inst < s["minimum"]:
                errors.append((path, f"{inst} is less than the minimum of {s['minimum']}"))
            if "maximum" in s and inst > s["maximum"]:
                errors.append((path, f"{inst} is greater than the maximum of {s['maximum']}"))
        if isinstance(inst, str) and "minLength" in s and len(inst) < s["minLength"]:
            errors.append((path, f"{_short(inst)} is shorter than {s['minLength']} characters"))
        if isinstance(inst, dict):
            if "maxProperties" in s and len(inst) > s["maxProperties"]:
                errors.append((path, f"{_short(inst)} has more than {s['maxProperties']} properties"
                                     if s["maxProperties"] else f"{_short(inst)} is expected to be empty"))
            for key in s.get("required", []):
                if key not in inst:
                    errors.append((path, f"{key!r} is a required property"))
            props = s.get("properties", {})
            for key, sub in props.items():
                if key in inst:
                    check(sub, inst[key], path + [key])
            extra = [k for k in inst if k not in props]
            ap = s.get("additionalProperties", True)
            if ap is False and extra:
                errors.append((path, "additional properties are not allowed: " + ", ".join(map(repr, extra))))
            elif isinstance(ap, dict):
                for key in extra:
                    check(ap, inst[key], path + [key])
        for sub in s.get("allOf", []):
            check(sub, inst, path)
        if "if" in s:
            probe = builtin_errors_at(s["if"], inst)
            if not probe and "then" in s:
                check(s["then"], inst, path)

    def builtin_errors_at(sub, inst):
        saved = len(errors)
        check(sub, inst, [])
        found = errors[saved:]
        del errors[saved:]
        return found

    check(schema, instance, [])
    return [(_fmt(p), m) for p, m in errors]


def _fmt(path):
    return ".".join(str(p) for p in path) or "(root)"


# ---------------------------------------------------------------- engines
def _jsonschema_problem():
    """None if a usable jsonschema is installed, else why not. The schemas are
    draft 2020-12, which needs jsonschema >= 4.0 (Draft202012Validator)."""
    try:
        import jsonschema  # optional dependency
    except ImportError:
        return "jsonschema is not installed (try: uv run --with jsonschema ...)"
    if not hasattr(jsonschema, "Draft202012Validator"):
        version = getattr(jsonschema, "__version__", "unknown")
        return f"jsonschema {version} has no Draft202012Validator (needs >= 4.0; try: uv run --with 'jsonschema>=4' ...)"
    return None


def jsonschema_errors(schema, instance):
    problem = _jsonschema_problem()
    if problem:
        raise EngineUnavailable(problem)
    import jsonschema
    v = jsonschema.Draft202012Validator(schema)
    errs = sorted(v.iter_errors(instance), key=lambda e: [str(p) for p in e.absolute_path])
    return [(_fmt(list(e.absolute_path)), e.message) for e in errs]


def have_jsonschema():
    """True if a jsonschema that can check draft 2020-12 is installed."""
    return _jsonschema_problem() is None


def validate(doc, engine="auto"):
    """Validate one preset document. Returns [(path, message)]; empty = valid."""
    sid = doc.get("meta", {}).get("schema") if isinstance(doc, dict) and isinstance(doc.get("meta"), dict) else None
    if not isinstance(sid, str):
        return [("meta.schema", "missing; it names the device schema, e.g. 'line6.podexpress.bass@1.0'")]
    schema = load_schema(sid)
    if schema is None:
        known = ", ".join(sorted(k for k, p in schema_index().items() if os.path.exists(p)))
        return [("meta.schema", f"unknown schema id {sid!r} (known: {known})")]
    if engine == "auto":
        engine = "jsonschema" if have_jsonschema() else "builtin"
    errs = jsonschema_errors(schema, doc) if engine == "jsonschema" else builtin_errors(schema, doc)
    return sorted(errs)


def main():
    ap = argparse.ArgumentParser(description="Validate preset JSON files against their device schema.")
    ap.add_argument("presets", nargs="+")
    ap.add_argument("--engine", choices=["auto", "jsonschema", "builtin"], default="auto")
    a = ap.parse_args()
    if a.engine == "jsonschema" and not have_jsonschema():
        sys.exit(f"error: {_jsonschema_problem()}")
    status = 0
    for path in a.presets:
        try:
            with open(path, encoding="utf-8") as fh:
                doc = json.load(fh)
        except (OSError, json.JSONDecodeError) as e:
            print(f"ERROR {path}: {e}")
            status = max(status, 2)
            continue
        errs = validate(doc, a.engine)
        if errs:
            print(f"FAIL {path}")
            for p, m in errs:
                print(f"  {p}: {m}")
            status = max(status, 1)
        else:
            print(f"OK   {path}")
    sys.exit(status)


if __name__ == "__main__":
    main()
