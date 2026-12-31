import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from build_profile import _experience_section, _projects_section, _skills_section
from scripts.project_selector import latest_public_activity, language_shares, select_projects, technology_tools
from scripts.render_cards import THEMES, WIDTHS, stack_card, terminal_card, overview_card


class ProjectSelectionTests(unittest.TestCase):
    def setUp(self):
        now = datetime.now(timezone.utc)
        self.snapshot = {
            "user": {"login": "Dasero197", "followers": 3},
            "repositories": [
                {"name": "nemo", "full_name": "Dasero197/nemo", "description": "CLI developer tool in Rust", "url": "https://github.com/Dasero197/nemo", "language": "Rust", "languages": {"Rust": 900, "Python": 100}, "pushed_at": now.isoformat(), "stars": 2, "forks": 1, "topics": ["cli"], "latest_commit": {"message": "feat: add import"}},
                {"name": "worker", "full_name": "Dasero197/worker", "description": "Whisper audio transcription worker", "url": "https://github.com/Dasero197/worker", "language": "Python", "languages": {"Python": 1000}, "pushed_at": now.isoformat(), "stars": 0, "forks": 0, "topics": ["whisper"], "latest_commit": {}},
                {"name": "private", "full_name": "Dasero197/private", "private": True, "description": "private", "pushed_at": now.isoformat()},
                {"name": "forked", "full_name": "Dasero197/forked", "fork": True, "description": "fork", "pushed_at": now.isoformat()},
                {"name": "archived", "full_name": "Dasero197/archived", "archived": True, "description": "archived", "pushed_at": now.isoformat()},
                {"name": "undocumented", "full_name": "Dasero197/undocumented", "description": "", "pushed_at": now.isoformat()},
            ],
        }
        self.profile = {
            "github_username": "Dasero197",
            "projects": {"featured": ["Dasero197/nemo"], "excluded": [], "auto_discovery": True, "max_projects": 6},
            "resume_projects": [{"name": "Nemo", "website": "https://github.com/Dasero197/nemo", "description": "Personal academic CLI assistant in Rust."}],
            "skills": [{"name": "Rust", "keywords": ["Cargo", "Tokio"]}],
        }

    def test_featured_order_and_auto_discovery(self):
        projects = select_projects(self.snapshot, self.profile)
        self.assertEqual(projects[0]["full_name"], "Dasero197/nemo")
        self.assertIn("Dasero197/worker", [item["full_name"] for item in projects])
        self.assertNotIn("Dasero197/private", [item["full_name"] for item in projects])
        self.assertNotIn("Dasero197/forked", [item["full_name"] for item in projects])
        self.assertNotIn("Dasero197/archived", [item["full_name"] for item in projects])
        self.assertNotIn("Dasero197/undocumented", [item["full_name"] for item in projects])
        self.assertEqual(projects[0]["description"], "CLI developer tool in Rust")

    def test_resume_description_replaces_generic_github_description(self):
        snapshot = {"repositories": [{
            "name": "nemo", "full_name": "Dasero197/nemo", "description": "Open-source project.",
            "url": "https://github.com/Dasero197/nemo", "pushed_at": datetime.now(timezone.utc).isoformat(),
            "stars": 0, "forks": 0, "fork": False, "archived": False, "private": False,
        }]}
        profile = {"github_username": "Dasero197", "resume_projects": [{
            "website": "https://github.com/Dasero197/nemo", "description": "Nemo academic assistant in Rust."
        }]}
        selected = select_projects(snapshot, profile)
        self.assertEqual(selected[0]["description"], "Nemo academic assistant in Rust.")

    def test_auto_discovery_can_be_disabled(self):
        profile = dict(self.profile)
        profile["projects"] = {"featured": ["Dasero197/nemo"], "excluded": [], "auto_discovery": False}
        projects = select_projects(self.snapshot, profile)
        self.assertEqual([item["full_name"] for item in projects], ["Dasero197/nemo"])

    def test_excluded_projects_are_never_selected(self):
        profile = dict(self.profile)
        profile["projects"] = {"featured": ["Dasero197/nemo"], "excluded": ["Dasero197/nemo"], "auto_discovery": True}
        projects = select_projects(self.snapshot, profile)
        self.assertNotIn("Dasero197/nemo", [item["full_name"] for item in projects])

    def test_terminal_activity_uses_latest_public_repo_and_excludes_profile_repo(self):
        snapshot = {"repositories": [
            {"name": "profile", "full_name": "Dayane/Dayane", "pushed_at": "2026-12-30T12:00:00Z",
             "latest_commit": {"message": "docs: update profile", "date": "2026-12-30T12:00:00Z", "sha": "profile1"}},
            {"name": "older", "full_name": "Dayane/older", "pushed_at": "2026-12-28T12:00:00Z",
             "latest_commit": {"message": "fix: older work", "date": "2026-12-28T12:00:00Z", "sha": "older123"}},
            {"name": "active-service", "full_name": "Dayane/active-service", "pushed_at": "2026-12-29T12:00:00Z",
             "latest_commit": {"message": "feat: latest work", "date": "2026-12-29T12:00:00Z", "sha": "latest123"}},
            {"name": "private", "full_name": "Dayane/private", "private": True,
             "latest_commit": {"message": "private work", "date": "2026-12-31T12:00:00Z", "sha": "private1"}},
        ]}
        selected = latest_public_activity(snapshot, "Dayane")
        self.assertEqual(selected["repo"], "active-service")
        self.assertEqual(selected["sha"], "latest123")
        self.assertEqual(selected["message"], "feat: latest work")

    def test_terminal_activity_falls_back_to_recently_pushed_public_repo_without_fake_commit(self):
        snapshot = {"repositories": [
            {"name": "old-service", "full_name": "Dayane/old-service", "pushed_at": "2026-12-20T12:00:00Z", "latest_commit": {}},
            {"name": "current-service", "full_name": "Dayane/current-service", "pushed_at": "2026-12-29T12:00:00Z", "latest_commit": {}},
        ]}
        selected = latest_public_activity(snapshot, "Dayane")
        self.assertEqual(selected["repo"], "current-service")
        self.assertEqual(selected["message"], "")
        self.assertEqual(selected["sha"], "")

    def test_language_shares_use_public_active_repositories(self):
        result = language_shares(self.snapshot, 730)
        self.assertAlmostEqual(sum(item["share"] for item in result), 1.0)
        self.assertEqual(result[0]["name"], "Python")

    def test_tools_are_derived_from_cv_and_repositories(self):
        result = technology_tools(self.profile, select_projects(self.snapshot, self.profile))
        self.assertIn("Rust", result)
        self.assertIn("Cargo", result)

    def test_toolchain_uses_actual_skill_terms_not_category_labels(self):
        profile = {
            "skills": [
                {"name": "Langages de programmation", "proficiency": "Rust, Python, Dart, JavaScript", "keywords": []},
                {"name": "Frameworks & Librairies", "proficiency": "FastAPI, Pydantic, Flutter", "keywords": []},
            ]
        }
        result = technology_tools(profile, [])
        self.assertIn("Rust", result)
        self.assertIn("FastAPI", result)
        self.assertNotIn("Langages de programmation", result)
        self.assertNotIn("Frameworks & Librairies", result)


class ReadmePresentationTests(unittest.TestCase):
    def test_skills_table_describes_domain_and_technologies(self):
        rendered = _skills_section({"skills": [
            {"name": "Langages de programmation", "proficiency": "Rust, Python, Dart", "keywords": []}
        ]})
        self.assertIn("| Domaine | Technologies, méthodes et pratiques |", rendered)
        self.assertIn("Rust · Python · Dart", rendered)
        self.assertNotIn("| Skill | Level |", rendered)

    def test_project_bullets_are_rendered_as_nested_markdown(self):
        rendered = _projects_section([{
            "category_id": "systems", "category_title": "Systèmes & outils développeur",
            "name": "nemo", "url": "https://github.com/Dasero197/nemo",
            "description": "Assistant académique en Rust. • Gestion des cours. • Transcription audio.",
            "language": "Rust", "stars": 0, "forks": 0, "featured": True,
        }])
        self.assertIn("*À la une*", rendered)
        self.assertIn("  - Gestion des cours.", rendered)
        self.assertIn("  - Transcription audio.", rendered)
        self.assertNotIn("•", rendered)

    def test_experience_details_are_collapsible_and_older_roles_grouped(self):
        rendered = _experience_section({"experience": [
            {"position": f"Role {i}", "company": f"Company {i}", "period": "2025",
             "description": "Mission principale. • Responsabilité A. • Responsabilité B."}
            for i in range(1, 7)
        ]})
        self.assertIn("<summary>Responsabilités et réalisations</summary>", rendered)
        self.assertIn("Expériences antérieures et stages (2)", rendered)
        self.assertIn("Role 6", rendered)


class SvgCardTests(unittest.TestCase):
    def setUp(self):
        self.profile = {"display_name": "Dayane", "github_username": "Dasero197", "headline": "Systems · Rust · AI", "about": ["Builds software tools."]}
        self.activity = {
            "repo": "fedapay_connector", "message": "feat: improve async client", "sha": "a1b2c3d4",
            "date": "2026-12-30", "public_repos": 8, "followers": 3, "stars_total": 12,
        }
        self.stats = {"repositories": 8, "stars": 12, "forks": 2, "followers": 3}

    def test_terminal_results_have_higher_visual_priority(self):
        svg = terminal_card("dark", "wide", self.profile, self.activity)
        self.assertIn('font-size="19"', svg)
        self.assertIn("whoami", svg)
        self.assertIn("Dayane", svg)
        self.assertIn("focus --current", svg)
        self.assertIn("Systems · Rust · AI", svg)
        self.assertIn("git -C fedapay_connector log -1 --oneline", svg)
        self.assertIn("a1b2c3d4 feat: improve async client", svg)
        self.assertIn("uptime --public", svg)
        self.assertIn("8 repos · 3 followers · 12 stars", svg)
        self.assertIn("~ $ ", svg)
        self.assertNotIn("nemo", svg)
        self.assertNotIn("echo Dayane", svg)
        self.assertNotIn("printf", svg)
        self.assertNotIn("❯", svg)
        self.assertIn("@media(prefers-reduced-motion:reduce)", svg)

    def test_stack_card_renders_languages_and_tools(self):
        svg = stack_card("dark", "wide", [{"name": "Rust", "share": 0.7}, {"name": "Python", "share": 0.3}], ["Cargo", "Docker"], 730)
        self.assertIn("rust", svg)
        self.assertIn("~ $ ", svg)
        self.assertIn("stack · dépôts publics actifs", svg)
        self.assertIn("Cargo", svg)
        self.assertIn("730 days", svg)

    def test_overview_card_contains_public_metrics(self):
        svg = overview_card("light", "wide", self.stats)
        for item in ("repositories", "stars", "forks", "followers"):
            self.assertIn(item, svg)

    def test_all_theme_and_layout_variants_exist(self):
        self.assertEqual(set(THEMES), {"dark", "light"})
        self.assertEqual(set(WIDTHS), {"compact", "medium", "wide"})


if __name__ == "__main__":
    unittest.main()
