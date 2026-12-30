import json
import tempfile
import unittest
from pathlib import Path

from scripts.catalog import CatalogError, load_catalog, render_intro, render_table


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "assets" / "cv").mkdir(parents=True)
        (self.root / "assets" / "cv" / "fullstack.pdf").write_bytes(b"%PDF-test")
        self.catalog_path = self.root / "cv-catalog.json"

    def tearDown(self):
        self.temp.cleanup()

    def write_catalog(self, data):
        self.catalog_path.write_text(json.dumps(data), encoding="utf-8")

    def base(self):
        return {
            "schema_version": 1,
            "intro_paragraph": "See {{cv:fullstack}} for my full-stack profile.",
            "documents": [{
                "id": "fullstack", "title": "CV Full-Stack", "link_label": "my CV Full-Stack",
                "description": "Software development and systems design.",
                "file": "assets/cv/fullstack.pdf", "order": 1,
            }],
        }

    def test_placeholder_and_dynamic_table_render(self):
        self.write_catalog(self.base())
        catalog = load_catalog(self.catalog_path, self.root)
        self.assertEqual(
            render_intro(catalog),
            "See [my CV Full-Stack](./assets/cv/fullstack.pdf) for my full-stack profile.",
        )
        table = render_table(catalog)
        self.assertIn("CV Full-Stack", table)
        self.assertIn("assets/cv/fullstack.pdf", table)
        self.assertIn("Software development", table)

    def test_duplicate_ids_are_rejected(self):
        data = self.base()
        data["documents"].append(dict(data["documents"][0]))
        self.write_catalog(data)
        with self.assertRaises(CatalogError):
            load_catalog(self.catalog_path, self.root)

    def test_unknown_placeholder_is_rejected(self):
        data = self.base()
        data["intro_paragraph"] = "See {{cv:unknown}}."
        self.write_catalog(data)
        with self.assertRaises(CatalogError):
            load_catalog(self.catalog_path, self.root)

    def test_path_traversal_is_rejected(self):
        data = self.base()
        data["documents"][0]["file"] = "assets/cv/../../secret.pdf"
        self.write_catalog(data)
        with self.assertRaises(CatalogError):
            load_catalog(self.catalog_path, self.root)

    def test_files_must_exist(self):
        data = self.base()
        data["documents"][0]["file"] = "assets/cv/not-there.pdf"
        self.write_catalog(data)
        with self.assertRaises(CatalogError):
            load_catalog(self.catalog_path, self.root)

    def test_intro_must_be_one_paragraph(self):
        data = self.base()
        data["intro_paragraph"] = "First sentence.\nSecond sentence."
        self.write_catalog(data)
        with self.assertRaises(CatalogError):
            load_catalog(self.catalog_path, self.root)

    def test_empty_catalog_is_valid(self):
        self.write_catalog({"schema_version": 1, "intro_paragraph": "", "documents": []})
        catalog = load_catalog(self.catalog_path, self.root)
        self.assertEqual(render_intro(catalog), "")
        self.assertEqual(render_table(catalog), "")


if __name__ == "__main__":
    unittest.main()
