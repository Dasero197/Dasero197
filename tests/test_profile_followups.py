import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from build_profile import _certifications_section, _links
from project_selector import select_projects
from render_cards import terminal_card


class CertificationAndContactTests(unittest.TestCase):
    def test_certifications_with_verification_urls_are_clickable(self):
        rendered = _certifications_section({"certifications": [
            {"title": "Google AI Professional Certificate", "issuer": "Coursera (Google)",
             "date": "Septembre 2026", "website": "https://coursera.org/verify/professional-cert/EXAMPLE"},
            {"title": "Certificate without URL", "issuer": "Example", "date": "2025", "website": ""},
        ]})
        self.assertIn("[**Google AI Professional Certificate**](https://coursera.org/verify/professional-cert/EXAMPLE)", rendered)
        self.assertIn("**Certificate without URL**", rendered)
        self.assertNotIn("[**Certificate without URL**]", rendered)

    def test_contact_links_are_separate_and_do_not_repeat_github_or_instagram(self):
        rendered = _links({"github_username": "Dasero197", "links": [
            {"label": "E-mail", "url": "mailto:hello@example.invalid"},
            {"label": "Instagram", "url": "https://instagram.com/example"},
            {"label": "GitHub", "url": "https://github.com/Dasero197"},
            {"label": "LinkedIn", "url": "https://linkedin.com/in/example"},
        ]})
        self.assertIn('<a href="mailto:hello@example.invalid">E-mail</a><br>', rendered)
        self.assertIn('<a href="https://linkedin.com/in/example">LinkedIn</a>', rendered)
        self.assertNotIn('[E-mail](mailto:', rendered)
        self.assertNotIn('>hello@example.invalid<', rendered)
        self.assertNotIn("Instagram", rendered)
        self.assertNotIn("GitHub", rendered)


class ProjectAndTerminalTests(unittest.TestCase):
    def test_pypi_project_is_matched_to_same_named_public_repository(self):
        snapshot = {"repositories": [{
            "name": "fedapay_connector", "full_name": "Dasero197/fedapay_connector",
            "description": "", "url": "https://github.com/Dasero197/fedapay_connector",
            "language": "Python", "pushed_at": "2025-11-23T19:29:57Z", "stars": 0,
            "forks": 0, "private": False, "fork": False, "archived": False,
            "topics": [], "latest_commit": {},
        }]}
        profile = {"github_username": "Dasero197", "projects": {
            "featured": ["Dasero197/fedapay_connector"], "excluded": [],
            "auto_discovery": False, "max_projects": 6,
        }, "resume_projects": [{
            "name": "FedaPay Connector | Client Python asynchrone",
            "website": "https://pypi.org/project/fedapay-connector/",
            "description": "Client Python asynchrone pour l'API de paiement FedaPay.",
        }]}
        selected = select_projects(snapshot, profile)
        self.assertEqual(len(selected), 1)
        self.assertEqual(selected[0]["full_name"], "Dasero197/fedapay_connector")
        self.assertEqual(selected[0]["display_name"], "FedaPay Connector")
        self.assertIn("Client Python asynchrone", selected[0]["description"])

    def test_terminal_uses_dynamic_repository_pseudo_commands_and_live_metrics(self):
        profile = {
            "display_name": "Dayane S. R. Assogba",
            "github_username": "Dasero197",
            "headline": "Développeur Full-Stack & Architecte Systèmes | IA & Big Data",
            "about": [],
        }
        activity = {
            "repo": "sample_backend", "sha": "abc1234", "message": "feat: add async endpoint",
            "public_repos": 8, "followers": 2, "stars_total": 5, "github_username": "LiveGitHubLogin",
        }
        svg = terminal_card("dark", "wide", profile, activity)
        root = ET.fromstring(svg)
        visible_text = "\n".join(
            "".join(node.itertext())
            for node in root.iter("{http://www.w3.org/2000/svg}text")
        )
        self.assertIn("LiveGitHubLogin@github · sample_backend/", visible_text)
        self.assertIn("whoami", visible_text)
        self.assertIn("Dayane S. R. Assogba", visible_text)
        self.assertIn("focus --current", visible_text)
        self.assertIn("IA & Big Data", visible_text)
        self.assertIn("git -C sample_backend log -1 --oneline", visible_text)
        self.assertIn("abc1234 feat: add async endpoint", visible_text)
        self.assertIn("uptime --public", visible_text)
        self.assertIn("8 repos · 2 followers · 5 stars", visible_text)
        self.assertNotIn("nemo", visible_text)

    def test_terminal_omits_git_commit_line_when_no_public_commit_was_returned(self):
        profile = {"display_name": "Developer", "headline": "Backend engineering"}
        activity = {"repo": "sample_backend", "message": "", "public_repos": 2, "followers": 1, "stars_total": 0}
        svg = terminal_card("dark", "medium", profile, activity)
        self.assertNotIn("git -C", svg)
        self.assertIn("uptime --public", svg)



if __name__ == "__main__":
    unittest.main()
