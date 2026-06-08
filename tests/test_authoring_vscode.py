"""MCG-48: the VS Code schema mapping must point at the real canonical schema."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_KEY = "./schema/pack.schema.json"


class TestAuthoringVscode(unittest.TestCase):
    def test_settings_maps_packs_to_canonical_schema(self):
        settings = json.loads((ROOT / ".vscode/settings.json").read_text())
        schemas = settings["yaml.schemas"]
        self.assertIn(SCHEMA_KEY, schemas, "packs must map to the canonical schema")
        # the mapping must reference a schema that actually exists (no fork / drift)
        self.assertTrue((ROOT / "schema/pack.schema.json").exists())
        self.assertIn("packs/*.yaml", schemas[SCHEMA_KEY])

    def test_extensions_recommend_yaml_language_server(self):
        ext = json.loads((ROOT / ".vscode/extensions.json").read_text())
        self.assertIn("redhat.vscode-yaml", ext["recommendations"])


if __name__ == "__main__":
    unittest.main()
