import copy
import unittest

from scripts.import_reactive_resume import extract_public_profile, plain_text


class ReactiveResumeImportTests(unittest.TestCase):
    def setUp(self):
        self.resume = {
            "basics": {
                "name": "Dayane S. R. Assogba",
                "headline": "Full-Stack Developer & Systems Architect",
                "email": "private@example.invalid",
                "phone": "+229 00 00 00 00",
                "location": "Precise private address",
                "website": {"url": "https://example.dev", "label": "Portfolio"},
                "customFields": [{"text": "private custom field"}],
            },
            "summary": {
                "hidden": False,
                "content": "<p>Software engineer building <strong>developer tools</strong>.</p><p>Rust and AI.</p>",
            },
            "picture": {"hidden": False, "url": "https://example.invalid/private-photo.jpg"},
            "sections": {
                "experience": {"hidden": False, "items": [
                    {"hidden": False, "company": "Example Labs", "position": "Engineer", "period": "2024–2026",
                     "description": "<p>Built APIs and automation.</p>", "companyDescription": "Software company",
                     "website": {"url": "https://example.dev/company"}, "roles": []},
                    {"hidden": True, "company": "Hidden employer", "position": "Private role"},
                ]},
                "education": {"hidden": False, "items": [
                    {"hidden": False, "school": "Example University", "degree": "Master", "area": "AI & Data",
                     "grade": "", "period": "2024–2026", "description": "Research."}
                ]},
                "certifications": {"hidden": False, "items": [
                    {"hidden": False, "title": "AI Foundations", "issuer": "Example Academy", "date": "2025",
                     "description": "Completed."}
                ]},
                "skills": {"hidden": False, "items": [
                    {"hidden": False, "name": "Rust", "proficiency": "Advanced", "keywords": ["Cargo", "Tokio"]},
                    {"hidden": False, "name": "Python", "proficiency": "Advanced", "keywords": []},
                ]},
                "languages": {"hidden": False, "items": [
                    {"hidden": False, "language": "French", "fluency": "Fluent"}
                ]},
                "projects": {"hidden": False, "items": [
                    {"hidden": False, "name": "Nemo", "period": "2024–present", "description": "CLI assistant",
                     "website": {"url": "https://github.com/Dasero197/nemo"}}
                ]},
                "profiles": {"hidden": False, "items": [
                    {"hidden": False, "network": "LinkedIn", "username": "dayane", "website": {"url": "https://linkedin.com/in/dayane"}},
                    {"hidden": False, "network": "Email", "username": "dayane", "website": {"url": "mailto:private@example.invalid"}},
                ]},
                "awards": {"hidden": True, "items": [
                    {"hidden": False, "title": "Hidden award", "awarder": "Private"}
                ]},
                "publications": {"hidden": False, "items": []},
                "references": {"hidden": False, "items": [
                    {"hidden": False, "name": "Private reference", "phone": "+229..."}
                ]},
            },
            "customSections": [],
            "metadata": {"notes": "private notes", "page": {"locale": "en-US"}},
        }

    def test_extracts_professional_content(self):
        result = extract_public_profile(self.resume, github_username="Dasero197")
        self.assertEqual(result["display_name"], "Dayane S. R. Assogba")
        self.assertEqual(result["headline"], "Full-Stack Developer & Systems Architect")
        self.assertEqual(result["about"], ["Software engineer building developer tools.\nRust and AI."])
        self.assertEqual(result["experience"][0]["company"], "Example Labs")
        self.assertEqual(result["education"][0]["school"], "Example University")
        self.assertEqual(result["certifications"][0]["title"], "AI Foundations")
        self.assertEqual(result["spoken_languages"][0]["language"], "French")
        self.assertEqual(result["resume_projects"][0]["name"], "Nemo")
        self.assertIn("Rust", result["stack"])
        self.assertIn("Cargo", result["stack"])

    def test_excludes_phone_and_reactive_resume_internal_fields_but_keeps_header_email(self):
        result = extract_public_profile(self.resume, github_username="Dasero197")
        serialized = str(result)
        self.assertIn("mailto:private@example.invalid", serialized)
        self.assertIn("https://github.com/Dasero197/nemo", serialized)
        for forbidden in (
            "+229 00 00 00 00", "Precise private address", "private-photo.jpg",
            "private custom field", "private notes", "Private reference",
            "Hidden employer", "Hidden award", "instagram.com",
        ):
            self.assertNotIn(forbidden, serialized)
        self.assertFalse(any("github.com/Dasero197" in item["url"] for item in result["links"]))
        self.assertNotIn("picture", result)
        self.assertNotIn("metadata", result)

    def test_preserves_existing_github_project_rules(self):
        existing = {"github_username": "Dasero197", "projects": {
            "featured": ["Dasero197/nemo"], "excluded": ["Dasero197/Dasero197"],
            "auto_discovery": True, "max_projects": 4,
        }}
        result = extract_public_profile(self.resume, existing)
        self.assertEqual(result["projects"], existing["projects"])

    def test_hidden_summary_is_not_extracted(self):
        resume = copy.deepcopy(self.resume)
        resume["summary"]["hidden"] = True
        self.assertEqual(extract_public_profile(resume)["about"], [])

    def test_hidden_section_is_not_extracted(self):
        resume = copy.deepcopy(self.resume)
        resume["sections"]["experience"]["hidden"] = True
        self.assertEqual(extract_public_profile(resume)["experience"], [])

    def test_public_links_keep_http_and_header_mailto_but_drop_self_and_instagram(self):
        result = extract_public_profile(self.resume)
        urls = [item["url"] for item in result["links"]]
        self.assertIn("https://example.dev", urls)
        self.assertIn("https://linkedin.com/in/dayane", urls)
        self.assertIn("mailto:private@example.invalid", urls)
        self.assertTrue(all(url.startswith(("http://", "https://", "mailto:")) for url in urls))
        self.assertFalse(any("github.com" in url or "instagram.com" in url for url in urls))

    def test_rejects_non_reactive_resume_json(self):
        with self.assertRaises(ValueError):
            extract_public_profile({"name": "not a resume"})

    def test_contact_details_inside_rich_text_are_redacted(self):
        result = plain_text("<p>Contact: private@example.invalid · +229 97 12 34 56 78</p><p>Rust 2024–2026</p>")
        self.assertNotIn("private@example.invalid", result)
        self.assertNotIn("97 12 34 56 78", result)
        self.assertIn("Rust 2024–2026", result)

    def test_url_query_and_fragment_are_not_published(self):
        result = extract_public_profile(self.resume)
        self.assertTrue(all("?" not in item["url"] and "#" not in item["url"] for item in result["links"]))

    def test_html_conversion_does_not_emit_tags_or_scripts(self):
        result = plain_text("<p>Hello <b>world</b></p><script>alert(1)</script><p>Next</p>")
        self.assertEqual(result, "Hello world\nNext")


if __name__ == "__main__":
    unittest.main()
