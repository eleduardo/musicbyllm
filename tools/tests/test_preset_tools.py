#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Tests for tools/gen_schema.py and tools/validate_preset.py (plan 0002b).

  uv run tools/tests/test_preset_tools.py                       # built-in checker only
  uv run --with jsonschema tools/tests/test_preset_tools.py     # also cross-checks jsonschema
"""
import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)

import gen_schema  # noqa: E402
import validate_preset as vp  # noqa: E402

POD = os.path.join(REPO, "modelers", "line6", "podexpress", "bass")
SCHEMA_FILE = os.path.join(POD, "schema", "preset.schema.json")
EXAMPLES = os.path.join(POD, "schema", "examples")

try:
    import jsonschema  # noqa: F401
    HAVE_JSONSCHEMA = True
except ImportError:
    HAVE_JSONSCHEMA = False


def minimal():
    return {
        "meta": {"schema": "line6.podexpress.bass@1.0", "name": "t"},
        "slots": {
            "Gate": {"model": "MM_GateNoiseGateMono"},
            "Amp": {"model": "HD2_AmpTucknGo", "params": {"Drive": 0.5}},
            "Comp": {"model": None},
            "Synth": {"model": None},
            "Drive": {"model": None},
            "ModDelay": {"model": None},
        },
    }


class GeneratorTests(unittest.TestCase):
    def test_dispatch_on_device_id(self):
        self.assertIn("line6.podexpress.bass", gen_schema.GENERATORS)
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "device.json"), "w") as fh:
                json.dump({"id": "acme.nothing", "spec_version": "1.0"}, fh)
            with self.assertRaises(SystemExit):
                gen_schema.generate(d)

    def test_deterministic(self):
        a = gen_schema.render(gen_schema.generate(POD))
        b = gen_schema.render(gen_schema.generate(POD))
        self.assertEqual(a, b)

    def test_committed_schema_is_current(self):
        with open(SCHEMA_FILE, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), gen_schema.render(gen_schema.generate(POD)))

    def test_schema_id_matches_device(self):
        s = gen_schema.generate(POD)
        self.assertEqual(s["$id"], "line6.podexpress.bass@1.0")
        self.assertEqual(s["properties"]["meta"]["properties"]["schema"]["const"], s["$id"])

    def test_int_defaults_are_valid(self):
        # Catalog defaults 0.25 / 0.3 / -3 for int params are rounded and clamped.
        s = gen_schema.generate(POD)
        for name, d in s["$defs"].items():
            for pname, p in d.get("properties", {}).items():
                if p.get("type") == "integer":
                    self.assertIsInstance(p["default"], int, f"{name}.{pname}")
                    self.assertTrue(p["minimum"] <= p["default"] <= p["maximum"], f"{name}.{pname}")


class ValidatorTests(unittest.TestCase):
    def errors(self, doc, engine="builtin"):
        return vp.validate(doc, engine=engine)

    def paths(self, doc, engine="builtin"):
        return sorted(e[0] for e in self.errors(doc, engine))

    def test_minimal_ok(self):
        self.assertEqual(self.errors(minimal()), [])

    def test_cab_optional_but_checked(self):
        doc = minimal()
        doc["slots"]["Cab"] = {"model": "HD2_CabMicIr_8x10SVTAV", "params": {"HighCut": 8000}}
        self.assertEqual(self.errors(doc), [])
        doc["slots"]["Cab"]["params"]["HighCut"] = 100
        self.assertEqual(self.paths(doc), ["slots.Cab.params.HighCut"])

    def test_required_slot_missing(self):
        doc = minimal()
        del doc["slots"]["Comp"]
        self.assertEqual(self.paths(doc), ["slots"])
        self.assertIn("Comp", self.errors(doc)[0][1])

    def test_slot1_and_unknown_slots_rejected(self):
        doc = minimal()
        doc["slots"]["Slot1"] = {"model": None}
        self.assertEqual(self.paths(doc), ["slots"])

    def test_model_wrong_slot(self):
        doc = minimal()
        doc["slots"]["Comp"] = {"model": "HD2_AmpTucknGo"}
        self.assertEqual(self.paths(doc), ["slots.Comp.model"])

    def test_param_not_on_model(self):
        doc = minimal()
        doc["slots"]["Amp"]["params"]["Contour"] = 1  # Contour exists on PUNCH, not ROUND
        self.assertEqual(self.paths(doc), ["slots.Amp.params"])
        self.assertIn("Contour", self.errors(doc)[0][1])

    def test_range(self):
        doc = minimal()
        doc["slots"]["Amp"]["params"]["Drive"] = 1.5
        self.assertEqual(self.paths(doc), ["slots.Amp.params.Drive"])

    def test_int_param_rejects_fraction_and_bool(self):
        doc = minimal()
        doc["slots"]["Amp"] = {"model": "HD2_AmpGCougar800", "params": {"Contour": 0.5}}
        self.assertEqual(self.paths(doc), ["slots.Amp.params.Contour"])
        doc["slots"]["Amp"]["params"]["Contour"] = True
        self.assertEqual(self.paths(doc), ["slots.Amp.params.Contour"])
        doc["slots"]["Amp"]["params"]["Contour"] = 1
        self.assertEqual(self.errors(doc), [])

    def test_float_param_rejects_bool_and_string(self):
        doc = minimal()
        doc["slots"]["Amp"]["params"]["Drive"] = True
        self.assertEqual(self.paths(doc), ["slots.Amp.params.Drive"])
        doc["slots"]["Amp"]["params"]["Drive"] = "0.5"
        self.assertEqual(self.paths(doc), ["slots.Amp.params.Drive"])

    def test_null_model_forbids_params(self):
        doc = minimal()
        doc["slots"]["Synth"] = {"model": None, "params": {"Octave": 1}}
        self.assertEqual(self.paths(doc), ["slots.Synth.params"])

    def test_model_required(self):
        doc = minimal()
        doc["slots"]["Drive"] = {"params": {}}
        self.assertEqual(self.paths(doc), ["slots.Drive"])

    def test_meta(self):
        doc = minimal()
        del doc["meta"]["name"]
        self.assertEqual(self.paths(doc), ["meta"])
        doc = minimal()
        doc["meta"]["colour"] = "red"
        self.assertEqual(self.paths(doc), ["meta"])

    def test_unknown_schema_id(self):
        doc = minimal()
        doc["meta"]["schema"] = "line6.podexpress.bass@9.9"
        errs = self.errors(doc)
        self.assertEqual([e[0] for e in errs], ["meta.schema"])
        doc = minimal()
        del doc["meta"]
        self.assertEqual([e[0] for e in self.errors(doc)], ["meta.schema"])

    def test_builtin_refuses_unknown_keywords(self):
        with self.assertRaises(vp.UnsupportedSchema):
            vp.builtin_errors({"type": "object", "patternProperties": {}}, {})

    def test_examples(self):
        for name in ("default.json", "dont-stop-believin.json"):
            with self.subTest(name=name):
                with open(os.path.join(EXAMPLES, name)) as fh:
                    self.assertEqual(self.errors(json.load(fh)), [])
        expect = {
            "invalid-model-for-slot.json": "slots.Comp.model",
            "invalid-param-for-model.json": "slots.Amp.params",
            "invalid-range.json": "slots.Amp.params.Drive",
        }
        for name, path in expect.items():
            with self.subTest(name=name):
                with open(os.path.join(EXAMPLES, name)) as fh:
                    self.assertEqual(self.paths(json.load(fh)), [path])

    def test_cli_exit_codes(self):
        run = lambda f: subprocess.run([sys.executable, "-I", os.path.join(TOOLS, "validate_preset.py"),
                                        os.path.join(EXAMPLES, f)], capture_output=True, text=True)
        ok = run("default.json")
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        bad = run("invalid-range.json")
        self.assertEqual(bad.returncode, 1)
        self.assertIn("slots.Amp.params.Drive: ", bad.stdout)


@unittest.skipUnless(HAVE_JSONSCHEMA, "jsonschema not installed")
class EngineAgreementTests(unittest.TestCase):
    """The built-in checker and jsonschema must flag the same paths."""

    def cases(self):
        yield minimal()
        for name in sorted(os.listdir(EXAMPLES)):
            with open(os.path.join(EXAMPLES, name)) as fh:
                yield json.load(fh)
        d = minimal(); d["slots"]["Comp"] = {"model": "HD2_AmpTucknGo"}; yield d
        d = minimal(); d["slots"]["Synth"] = {"model": None, "params": {"x": 1}}; yield d
        d = minimal(); d["slots"]["Drive"] = {"params": {}}; yield d
        d = minimal(); d["slots"]["Amp"]["params"]["Drive"] = True; yield d
        d = minimal(); del d["slots"]["Gate"]; d["meta"]["x"] = 1; yield d

    def test_same_paths(self):
        for doc in self.cases():
            with self.subTest(doc=json.dumps(doc)[:120]):
                a = sorted({e[0] for e in vp.validate(copy.deepcopy(doc), engine="builtin")})
                b = sorted({e[0] for e in vp.validate(copy.deepcopy(doc), engine="jsonschema")})
                self.assertEqual(a, b)


if __name__ == "__main__":
    unittest.main(verbosity=1)
