"""Public v2.4 contract tests, plus an end-to-end test when the private plates exist."""
from __future__ import annotations

from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

if __package__:
    from . import build_onigiri_mc_rig as rig, onigiri_rig_v24 as companion
    from .test_requirements_pins import parse_lockfile
else:
    import build_onigiri_mc_rig as rig
    import onigiri_rig_v24 as companion
    from test_requirements_pins import parse_lockfile


class ArmatureContract(unittest.TestCase):
    def setUp(self):
        self.doc, self.mode = rig._load_profile("v2.4")
        self.model = self.doc["armature"]

    def test_fallback_and_manifest_contract(self):
        classic, _ = rig._load_profile("v2.3")
        self.assertEqual(self.mode, rig.PRODUCT_DIGEST_RGBA)
        self.assertEqual(len(self.doc["products"]), 69)
        rig._validate_manifest_consistency("v2.4", self.doc)
        self.assertEqual(self.doc["sources"], classic["sources"])
        self.assertEqual(self.doc["geometry"], classic["geometry"])
        self.assertEqual(set(classic["products"]) | {"armature.png"}, set(self.doc["products"]))
        self.assertEqual(len(companion.COMPONENTS), 41)
        self.assertEqual(set(self.model["sprites"]), companion.COMPONENTS)
        self.assertEqual(set(self.model["pairHalfSpan"]), {"heart", "heart_hollow", "onigiri"})
        self.assertEqual(set(self.model["grips"]), {"mic", "thin", "thick", "support"})
        self.assertTrue({"loop_L", "loop_R", "edge_L", "edge_R",
                         "finger_heart_light", "mini_heart_light"} <= self.model["sprites"].keys())
        self.assertEqual(len(self.model["objects"]), 11)
        self.assertTrue(self.doc["bakeInputs"].keys() <=
                        self.doc["references"].keys() | self.doc["plates"].keys() | {companion.MIC})
        self.assertNotRegex(rig.V24_PROFILE.read_text(encoding="utf-8"), r"(?i)[a-z]:[\\/]|[\\/](users|home)[\\/]")
        pins = parse_lockfile(rig.V24_PROFILE.with_name("requirements-rig-v24.txt"))
        self.assertEqual(pins, {k.lower(): self.doc["toolchain"][k] for k in ("numpy", "Pillow", "scipy")})

    def test_manifest_cannot_replace_fallback_or_retarget_an_input(self):
        for group, key, value in [
            ("products", "armature.png", "x"), ("products", "parts/face_base.png", "0" * 64),
            ("products", "rig.json", rig._load_profile("v2.3")[0]["products"]["rig.json"]),
            ("sources", companion.MIC, "f" * 64), ("bakeInputs", "../source", "0" * 64),
            ("fallback", "manifestSha256", "f" * 64), ("geometry", "pivots", {}),
            ("bakeInputs", companion.MIC, "0" * 64),
        ]:
            with self.subTest(group=group, key=key), self.assertRaises(ValueError):
                invalid = deepcopy(self.doc)
                invalid[group][key] = value
                companion.validate_manifest(invalid)
        for group in ("references", "plates", "overrides"):
            with self.subTest(group=group), self.assertRaises(ValueError):
                invalid = deepcopy(self.doc)
                name, sha = invalid[group].popitem()
                invalid[group]["../" + name] = sha
                companion.validate_manifest(invalid)

    def test_missing_required_component(self):
        for name in companion.COMPONENTS:
            with self.subTest(component=name), self.assertRaises(ValueError):
                invalid = deepcopy(self.model)
                del invalid["sprites"][name]
                companion.validate_model(invalid)

    def test_public_pose_tags_and_private_artwork(self):
        sides = {"L": ("wave", "idle", "cheer", "thumbsup", "finger_heart", "mini_heart"),
                 "R": ("mic", "idle", "cheer", "thumbsup", "wave", "chopsticks")}
        arms = [{"id": "arm_" + side + ("_" + tag if i else ""), "poseTag": tag}
                for side, names in sides.items() for i, tag in enumerate(names)]
        arms += [{"id": "arm_both_" + name, "poseTag": "both_" + name}
                 for name in ("heart", "heart_hollow", "heart_glow", "onigiri")]
        self.assertEqual(len(arms), 16)
        companion.validate_pose_tags(arms + [{"id": "face_base"}])
        for arm in arms:
            with self.subTest(arm=arm["id"]):
                tag = arm["poseTag"]
                key = tag.removeprefix("both_")
                sprite = "heart_hollow" if key == "heart_glow" else key
                self.assertIn(sprite, self.model["sprites"])
                if tag.startswith("both_"):
                    self.assertIn(sprite, self.model["pairHalfSpan"])
                for replacement in ({"id": arm["id"]}, {**arm, "poseTag": "edge_L"}):
                    invalid = [replacement if a is arm else a for a in arms]
                    with self.assertRaisesRegex(ValueError, "poseTag"):
                        companion.validate_fallback({"parts": invalid, "version": "2.4.0",
                                                     "armature": self.model}, {})
        for invalid in (arms[1:], arms + [arms[0]], arms + [{"id": "arm_loop_L"}],
                        arms + [{"id": "face_base", "poseTag": "wave"}]):
            with self.assertRaisesRegex(ValueError, "poseTag"):
                companion.validate_pose_tags(invalid)

    def test_aligned_layers_and_private_names(self):
        for name in ("loop_L", "loop_R", "edge_L", "edge_R"):
            for field, axis in (("rect", 0), ("uv", 2)):
                with self.subTest(name=name, field=field), self.assertRaisesRegex(ValueError, "registration"):
                    invalid = deepcopy(self.model)
                    invalid["sprites"][name][field][axis] -= 1
                    companion.validate_model(invalid)
        for name in ("heart_light", "finger_heart_light", "mini_heart_light"):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "light"):
                invalid = deepcopy(self.model)
                invalid["sprites"][name]["rect"][0] = 1
                companion.validate_model(invalid)
        for table, key, value in (("pairHalfSpan", "heart_glow", 97),
                                  ("grips", "wave", [0, 0]),
                                  ("sprites", "heart_glow", {"uv": [9, 0, 1, 1], "rect": [0, 0, 1, 1]})):
            with self.subTest(table=table), self.assertRaises(ValueError):
                invalid = deepcopy(self.model)
                invalid[table][key] = value
                companion.validate_model(invalid)

    def test_rejected_registration(self):
        for path, value in [
            ("schema", True), ("revision", "not-hex"), ("width", 4097), ("height", False),
            ("sprites.wave.uv", [0, 0, True, 2]), ("sprites.wave.uv", [0, -1, 2, 3]),
            ("sprites.wave.uv", [self.model["width"], 0, 1, 1]),
            ("sprites.wave.uv", self.model["sprites"]["idle"]["uv"]),
            ("sprites.idle.rect", [0, 0, 22, float("inf")]), ("sprites.heart.rect", [0, 0, 10, -1]),
            ("sprites.prop_trophy.rect", [1, 1, 12, 12]), ("objects.prop_trophy", "thin"),
            ("grips.mic", [0, 128]), ("grips.support", [0, float("nan")]),
            ("pairHalfSpan.heart_hollow", 1), ("pairHalfSpan.onigiri", 500),
        ]:
            with self.subTest(path=path, value=value), self.assertRaises(ValueError):
                invalid = deepcopy(self.model)
                parent = invalid
                *names, field = path.split(".")
                for name in names:
                    parent = parent[name]
                parent[field] = value
                companion.validate_model(invalid)

    def test_alpha_and_revision_checks_need_no_artwork(self):
        m = self.model
        rgba = np.zeros((m["height"], m["width"], 4), np.uint8)

        def component(name):
            x, y, w, h = m["sprites"][name]["uv"]
            return rgba[y:y + h, x:x + w, 3]

        def check():
            rgba[0, :8] = 0
            m["registration"] = hashlib.sha256(rgba.tobytes()).hexdigest()[:16]
            for i, v in enumerate(bytes.fromhex(m["registration"])):
                rgba[0, i] = (v, v, v, 255)
            pixels = rgba.tobytes()
            m["revision"] = hashlib.sha256(pixels).hexdigest()[:16]
            return companion.validate_pixels(m, pixels)

        for name in m["sprites"]:
            component(name)[:] = 255
        for name in ("heart_hollow", "onigiri"):
            a = component(name)
            h, w = a.shape
            a[h // 3:2 * h // 3, w // 3:2 * w // 3] = 0
        self.assertEqual(len(check()), 64)
        with self.assertRaisesRegex(ValueError, "revision"):
            rgba[0, 0, 3] = 1
            companion.validate_pixels(m, rgba.tobytes())
        m["revision"] = hashlib.sha256(rgba.tobytes()).hexdigest()[:16]
        with self.assertRaisesRegex(ValueError, "registration strip"):
            companion.validate_pixels(m, rgba.tobytes())
        rgba[0, 0, 3] = 255
        rgba[-1, -1, 2] = 1
        m["revision"] = hashlib.sha256(rgba.tobytes()).hexdigest()[:16]
        with self.assertRaisesRegex(ValueError, "unmarked atlas"):
            companion.validate_pixels(m, rgba.tobytes())
        for name, shade in (("heart_hollow", 200), ("onigiri", 255), ("heart", 3),
                            ("prop_trophy", 5), ("mic_front", 0)):
            with self.subTest(name=name):
                saved = component(name).copy()
                component(name)[:] = shade
                with self.assertRaises(ValueError):
                    check()
                component(name)[:] = saved

    def test_read_only_command_requires_no_scipy_or_artwork(self):
        script = ("import sys; sys.modules['scipy'] = sys.modules['onigiri_arm_atlas'] = None; "
                  "import build_onigiri_mc_rig as b; "
                  "assert b._load_profile('v2.4')[0]['profile']=='v2.4'; "
                  "assert b._load_profile('v2.3')[0]['profile']=='v2.3'; raise SystemExit(b.main())")
        with tempfile.TemporaryDirectory() as tmp:
            process = subprocess.run([sys.executable, "-B", "-c", script, "--profile", "v2.4", "--verify", tmp],
                                     cwd=rig.V24_PROFILE.parent, capture_output=True, text=True)
            self.assertEqual(process.returncode, 1)
            self.assertIn("Verification failed", process.stderr)
            self.assertNotIn("Traceback", process.stderr)
            self.assertFalse(list(Path(tmp).iterdir()))

    def test_refuse_unsafe_destinations_before_baking(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            source = base / "aimc"
            source.mkdir()
            with patch.object(companion, "bake", side_effect=AssertionError("should not bake")):
                for bad in (source / "nested", base, Path("//remote/share/output")):
                    with self.subTest(path=bad), self.assertRaises(ValueError):
                        rig.build(source, bad, profile="v2.4")
                with self.assertRaises(ValueError):
                    rig.verify_pack(Path("//remote/share/verify"), profile="v2.4")
            self.assertEqual(list(base.iterdir()), [source])

    @unittest.skipUnless((rig.REPO_ROOT / companion.REF).is_dir() and importlib.util.find_spec("scipy"),
                         "Requires the private archive and v2.4 build dependencies")
    def test_real_rebuild_backup_verification_and_rollback(self):
        source = rig.REPO_ROOT / "aimc"
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            output = base / "built"
            result = rig.build(source, output, profile="v2.4", backup_sources=True, qa=True)
            self.assertEqual(result["products"], self.doc["products"])
            self.assertEqual(result["v24Metrics"]["components"], 41)
            self.assertEqual(result["v24Metrics"]["poseTags"], companion.POSE_TAGS)
            self.assertEqual(len(result["v24Metrics"]["poseTags"]), 16)
            self.assertEqual(rig.product_fingerprints(output, mode=self.mode), self.doc["products"])
            rig.validate_rig_invariants(*rig._read_pack(output), profile="v2.4")
            for name in ("v23_classic_fallback_qa.png", "v24_companion_components_debug.png"):
                self.assertTrue((output / name).is_file())
            folder = output / rig.PACK_REL
            backup = output / "private-backup"
            for rel, count in ((companion.REF, 13), (companion.PLATES, 11), ("v23_arms", 15), ("aimc", 35)):
                self.assertEqual(len(list((backup / rel).iterdir())), count)
            self.assertEqual(set(p.name for p in folder.iterdir()), {"armature.png", "parts", "rig.json", "avatar.png"})
            self.assertEqual(len(list((folder / "parts").iterdir())), 65)
            before = {file: file.stat().st_mtime_ns for file in output.rglob("*")}
            with patch.object(companion, "private_inputs", side_effect=AssertionError("read private art")):
                verified = rig.verify_pack(output, profile="v2.4")
            self.assertEqual(before, {file: file.stat().st_mtime_ns for file in output.rglob("*")})
            restored = base / "offline"
            subprocess.run([sys.executable, "-B", "scripts/build_onigiri_mc_rig.py", "--profile", "v2.4",
                            "--output-root", str(restored)], cwd=backup, check=True)
            self.assertEqual(rig.verify_pack(restored, profile="v2.4"), verified)
            with self.assertRaises(ValueError):
                rig.verify_pack(output, profile="v2.3")
            for name in ("parts/arm_R.png", "armature.png"):
                path = folder / name
                contents = path.read_bytes()
                path.write_bytes(contents[:-4])
                with self.assertRaises(ValueError):
                    rig.verify_pack(output, profile="v2.4")
                path.write_bytes(contents)
            self.assertEqual(rig.verify_pack(output, profile="v2.4"), verified)
            failed = base / "failed"
            with patch.object(companion, "bake", side_effect=ValueError("deliberate interruption")):
                with self.assertRaisesRegex(ValueError, "deliberate interruption"):
                    rig.build(source, failed, profile="v2.4")
            self.assertEqual(set(base.iterdir()), {restored, output})
            plate = next((backup / companion.PLATES).iterdir())
            plate.write_bytes(b"damaged input")
            with self.assertRaisesRegex(ValueError, "Private plates"):
                rig.build(backup / "aimc", failed, profile="v2.4")
            plate.unlink()
            with self.assertRaisesRegex(ValueError, "11 named"):
                rig.build(backup / "aimc", failed, profile="v2.4")
            self.assertFalse(failed.exists())


if __name__ == "__main__":
    unittest.main()
