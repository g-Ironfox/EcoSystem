"""Checks for the active terrain/player pack while NPC art is being redesigned."""
import json
import unittest
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[3]
PUBLIC = ROOT / "webui/frontend/public/art"
ASSETS = ROOT / "webui/frontend/src/assets"


class ActiveArtPackTests(unittest.TestCase):
    def test_manifest_atlas_and_exported_tiles_agree(self):
        manifest = json.loads((PUBLIC / "manifest.json").read_text(encoding="utf-8"))
        atlas = json.loads((ASSETS / "farm-atlas.json").read_text(encoding="utf-8"))
        names = set(manifest["frames"])
        self.assertEqual(manifest["count"], len(names))
        self.assertEqual(names, set(atlas["frames"]))
        self.assertFalse(any(name.startswith("resident-") for name in names))
        self.assertEqual(sum(name.startswith("farmer-") for name in names), 64)
        for folder in (PUBLIC / "tiles", ASSETS / "tiles"):
            self.assertEqual({file.stem for file in folder.glob("*.png")}, names)
        self.assertTrue(all(manifest["frameSizes"][name] == [32, 32] for name in names))

    def test_download_pack_contains_only_active_assets(self):
        manifest = json.loads((PUBLIC / "manifest.json").read_text(encoding="utf-8"))
        with ZipFile(PUBLIC / "little-acre-32px.zip") as bundle:
            names = bundle.namelist()
            self.assertIsNone(bundle.testzip())
            self.assertEqual({name[6:-4] for name in names if name.startswith("tiles/")}, set(manifest["frames"]))
            self.assertFalse(any("resident-" in name or name.startswith("characters/") for name in names))
            self.assertFalse(any(Path(name).name.startswith("characters") for name in names))
            self.assertIn("source/webui/art/generate_assets.py", names)


if __name__ == "__main__":
    unittest.main()
