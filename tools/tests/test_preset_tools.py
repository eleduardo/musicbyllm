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

import extract_pod_catalog as xc  # noqa: E402
import gen_schema  # noqa: E402
import validate_preset as vp  # noqa: E402

POD = os.path.join(REPO, "modelers", "line6", "podexpress", "bass")
SCHEMA_FILE = os.path.join(POD, "schema", "preset.schema.json")
EXAMPLES = os.path.join(POD, "schema", "examples")

# A jsonschema that can check draft 2020-12 (>= 4.0); an older one counts as absent.
HAVE_JSONSCHEMA = vp.have_jsonschema()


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
        # Spec 1.1: the catalog (plist + overlay) gives valid integer defaults; no clamping in the schema.
        s = gen_schema.generate(POD)
        self.assertNotIn("$comment", json.dumps(s))
        for name, d in s["$defs"].items():
            for pname, p in d.get("properties", {}).items():
                if p.get("type") == "integer":
                    self.assertIsInstance(p["default"], int, f"{name}.{pname}")
                    self.assertTrue(p["minimum"] <= p["default"] <= p["maximum"], f"{name}.{pname}")


    def test_null_model_per_slot(self):
        s = gen_schema.generate(POD)["$defs"]
        self.assertNotIn(None, s["slot_Gate"]["properties"]["model"]["enum"])
        for block in ("Amp", "Cab", "Comp", "Synth", "Drive", "ModDelay"):
            self.assertIn(None, s[f"slot_{block}"]["properties"]["model"]["enum"], block)
        self.assertIn("HD2_AppNullModelMono = 82", s["slot_Cab"]["description"])
        self.assertIn("HD2_AppNullModelMono = 82", s["slot_Amp"]["description"])  # spec 1.2: Amp off = 82
        self.assertIn("MM_AppNullModel_Stereo = 349", s["slot_ModDelay"]["description"])

    def test_descriptions_list_options_and_hidden(self):
        d = gen_schema.generate(POD)["$defs"]
        self.assertIn("0 = Compress, 1 = Limit", d["params_MM_LAStudioComp_Mono"]["properties"]["Type"]["description"])
        self.assertIn("0 = 220 Hz, 1 = 800 Hz, 2 = 3000 Hz",
                      d["params_P38_AmpSVBeastNrm"]["properties"]["MidFreq"]["description"])
        self.assertIn("Hidden", d["params_P38_AmpObsidian7000"]["properties"]["Distortion"]["description"])
        self.assertIn("Emphasis = Emphasis (hidden)", d["params_MM_LAStudioComp_Mono"]["description"])

    def test_bool_and_int_are_json_integers(self):
        props = gen_schema.generate(POD)["$defs"]["params_HD2_AmpGCougar800"]["properties"]
        self.assertEqual((props["Contour"]["type"], props["Contour"]["minimum"], props["Contour"]["maximum"]),
                         ("integer", 0, 1))

    def test_generator_rejects_invalid_int_default(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "catalog"))
            for f in ("device.json", os.path.join("catalog", "symbols.json")):
                with open(os.path.join(POD, f)) as src, open(os.path.join(d, f), "w") as dst:
                    dst.write(src.read())
            with open(os.path.join(POD, "catalog", "models.json")) as fh:
                cat = json.load(fh)
            voice = next(p for p in cat["models"]["83"]["params"] if p["symbol"] == "Voice")
            voice["default"] = 0.3
            with open(os.path.join(d, "catalog", "models.json"), "w") as fh:
                json.dump(cat, fh)
            with self.assertRaises(SystemExit):
                gen_schema.generate(d)


class OverlayMergeTests(unittest.TestCase):
    """extract_pod_catalog's overlay merge, on synthetic plist params (no vendor app needed)."""

    SYMS = {"Drive": 1, "Mid": 18, "MidFreq": 130, "Contour": 112, "Distortion": 168, "Treble": 19}

    def params(self):
        return [
            {"id": 1, "symbol": "Drive", "ui": "Drive", "type": "float", "min": 0, "max": 1, "default": 0.5, "source": "plist"},
            {"id": 130, "symbol": "MidFreq", "ui": "Mid Freq", "type": "int", "min": 0, "max": 1, "default": 1, "source": "plist"},
            {"id": 112, "symbol": "Contour", "ui": "Contour", "type": "int", "min": 0, "max": 1, "default": 1, "source": "plist"},
            {"id": 19, "symbol": "Treble", "ui": "Treble", "type": "float", "min": 0, "max": 1, "default": 0.5, "source": "plist"},
        ]

    def merge(self, ov):
        return {p["symbol"]: p for p in xc._merge_params("M", self.params(), ov, self.SYMS)}

    def test_corrections_and_provenance(self):
        out = self.merge({
            "MidFreq": {"control": "selector", "options": ["a", "b", "c"], "max": 2},
            "Contour": {"control": "switch", "options": ["Off", "On"], "type": "bool"},
            "Drive": {"default": 0.65},
        })
        self.assertEqual((out["MidFreq"]["max"], out["MidFreq"]["options"], out["MidFreq"]["overrides"]),
                         (2, ["a", "b", "c"], ["max"]))
        self.assertEqual((out["Contour"]["type"], out["Contour"]["overrides"]), ("bool", ["type"]))
        self.assertEqual(out["Drive"]["default"], 0.65)
        self.assertNotIn("overrides", out["Treble"])

    def test_added_param_is_inserted_and_marked_wire(self):
        ov = {"Distortion": {"add": True, "id": 168, "type": "bool", "min": 0, "max": 1, "default": 1,
                             "insert_after": "Drive", "control": "hidden"}}
        out = xc._merge_params("M", self.params(), ov, self.SYMS)
        self.assertEqual([p["symbol"] for p in out], ["Drive", "Distortion", "MidFreq", "Contour", "Treble"])
        self.assertEqual((out[1]["source"], out[1]["hidden"]), ("wire", True))

    def test_rejections(self):
        bad = {
            "unknown param": {"Mid Freq": {"control": "knob"}},
            "selector not int": {"MidFreq": {"control": "selector", "type": "bool"}},
            "options vs range": {"MidFreq": {"options": ["a", "b", "c"]}},
            "invalid int default": {"MidFreq": {"default": 0.3}},
            "typo key": {"Drive": {"defualt": 0.6}},
            "add an existing param": {"Drive": {"add": True, "id": 1, "type": "float", "min": 0, "max": 1,
                                                 "default": 0, "insert_after": "Treble"}},
        }
        for name, ov in bad.items():
            with self.subTest(name), self.assertRaises(SystemExit):
                xc._merge_params("M", self.params(), ov, self.SYMS)

    def test_two_position_params_are_bool(self):
        # Spec 1.1 §8.4: every 0..1 integer param is bool on the wire ([C] or [I]).
        with open(os.path.join(POD, "catalog", "models.json")) as fh:
            cat = json.load(fh)
        for m in cat["models"].values():
            for p in m["params"]:
                if p["type"] != "float" and (p["min"], p["max"]) == (0, 1):
                    self.assertEqual(p["type"], "bool", f"{m['symbol']}.{p['symbol']}")

    def test_checker_passes_on_committed_catalog(self):
        r = subprocess.run([sys.executable, "-I", os.path.join(TOOLS, "check_pod_catalog.py")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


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

    def test_gate_cannot_be_off(self):
        doc = minimal()
        doc["slots"]["Gate"] = {"model": None}
        self.assertEqual(self.paths(doc), ["slots.Gate.model"])

    def test_bool_param_range(self):
        doc = minimal()
        doc["slots"]["Amp"] = {"model": "HD2_AmpGCougar800", "params": {"Contour": 2}}
        self.assertEqual(self.paths(doc), ["slots.Amp.params.Contour"])

    def test_spec_1_1_amp_params(self):
        doc = minimal()
        doc["slots"]["Amp"] = {"model": "P38_AmpObsidian7000", "params": {"Grunt": 2, "Attack": 0, "Distortion": 1}}
        self.assertEqual(self.errors(doc), [])
        doc["slots"]["Amp"] = {"model": "P38_AmpSVBeastNrm", "params": {"MidFreq": 2}}
        self.assertEqual(self.errors(doc), [])
        doc["slots"]["Amp"] = {"model": "HD2_AmpCaliBass", "params": {"Mid Freq": 0.5}}  # DEEP has no Mid Freq
        self.assertEqual(self.paths(doc), ["slots.Amp.params"])

    def test_spec_1_2_params(self):
        doc = minimal()
        doc["slots"]["Amp"] = {"model": None}                      # Amp off is allowed (82)
        self.assertEqual(self.errors(doc), [])
        doc["slots"]["Synth"] = {"model": "MM_Mutant_Mono", "params": {"Mode": 2}}
        self.assertEqual(self.errors(doc), [])
        doc["slots"]["Synth"]["params"]["Mode"] = 3
        self.assertEqual(self.paths(doc), ["slots.Synth.params.Mode"])
        doc["slots"]["Synth"] = {"model": "MM_Growler_Mono", "params": {"SyncSelect1": 19}}
        self.assertEqual(self.errors(doc), [])
        doc["slots"]["Synth"]["params"]["SyncSelect1"] = 0        # 1..19, not 0..18
        self.assertEqual(self.paths(doc), ["slots.Synth.params.SyncSelect1"])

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

    def test_old_jsonschema_falls_back_to_builtin(self):
        # An installed jsonschema without Draft202012Validator (< 4.0) must not crash auto mode.
        import types
        fake = types.ModuleType("jsonschema")
        fake.__version__ = "3.2.0"
        saved = sys.modules.get("jsonschema")
        sys.modules["jsonschema"] = fake
        try:
            self.assertFalse(vp.have_jsonschema())
            self.assertEqual(vp.validate(minimal(), engine="auto"), [])
            bad = minimal(); bad["slots"]["Amp"]["params"]["Drive"] = 1.5
            self.assertEqual([e[0] for e in vp.validate(bad, engine="auto")], ["slots.Amp.params.Drive"])
            with self.assertRaises(vp.EngineUnavailable):
                vp.validate(minimal(), engine="jsonschema")
        finally:
            if saved is None:
                del sys.modules["jsonschema"]
            else:
                sys.modules["jsonschema"] = saved

    def test_builtin_refuses_unknown_keywords(self):
        with self.assertRaises(vp.UnsupportedSchema):
            vp.builtin_errors({"type": "object", "patternProperties": {}}, {})

    def test_every_example_is_covered(self):
        listed = {"default.json", "dont-stop-believin.json", "hotel-california.json", "grit-midfreq-3000.json",
                  "amp-off-di.json", "mutant-mode-2.json",
                  "invalid-model-for-slot.json", "invalid-param-for-model.json", "invalid-range.json",
                  "invalid-gate-off.json", "invalid-selector-range.json"}
        self.assertEqual(set(os.listdir(EXAMPLES)), listed)

    def test_examples(self):
        for name in ("default.json", "dont-stop-believin.json", "hotel-california.json", "grit-midfreq-3000.json",
                     "amp-off-di.json", "mutant-mode-2.json"):
            with self.subTest(name=name):
                with open(os.path.join(EXAMPLES, name)) as fh:
                    self.assertEqual(self.errors(json.load(fh)), [])
        expect = {
            "invalid-model-for-slot.json": "slots.Comp.model",
            "invalid-param-for-model.json": "slots.Amp.params",
            "invalid-range.json": "slots.Amp.params.Drive",
            "invalid-gate-off.json": "slots.Gate.model",
            "invalid-selector-range.json": "slots.Amp.params.Grunt",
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


@unittest.skipUnless(HAVE_JSONSCHEMA, "no jsonschema >= 4.0 installed")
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
        d = minimal(); d["slots"]["Gate"] = {"model": None}; yield d
        d = minimal(); d["slots"]["Amp"] = {"model": "HD2_AmpGCougar800", "params": {"Contour": 2}}; yield d

    def test_same_paths(self):
        for doc in self.cases():
            with self.subTest(doc=json.dumps(doc)[:120]):
                a = sorted({e[0] for e in vp.validate(copy.deepcopy(doc), engine="builtin")})
                b = sorted({e[0] for e in vp.validate(copy.deepcopy(doc), engine="jsonschema")})
                self.assertEqual(a, b)


if __name__ == "__main__":
    unittest.main(verbosity=1)
