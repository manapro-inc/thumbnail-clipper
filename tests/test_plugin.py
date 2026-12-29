"""プラグインの構成とセットアップ確認のテスト。"""

import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugins" / "thumbnail-clipper"
CHECK = PLUGIN / "skills" / "setup" / "scripts" / "check.py"


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def check(**env):
    result = subprocess.run(
        [sys.executable, str(CHECK)], capture_output=True, encoding="utf-8",
        env={**os.environ, **env},
    )
    return result.returncode, json.loads(result.stdout)


class PluginTest(unittest.TestCase):
    def test_manifests_agree(self):
        claude = load(PLUGIN / ".claude-plugin" / "plugin.json")
        codex = load(PLUGIN / "plugin.json")
        for key in ("name", "version", "description", "license"):
            self.assertEqual(claude[key], codex[key])

    def test_portable_manifest_follows_spec(self):
        data = load(PLUGIN / "plugin.json")
        self.assertEqual(
            data["$schema"], "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json"
        )
        # 仕様で決まった項目以外を直下に置くと、標準形式として認められない
        self.assertLessEqual(set(data), {
            "$schema", "name", "version", "description", "author", "homepage",
            "repository", "license", "keywords", "extensions",
        })
        openai = data["extensions"]["com.openai"]
        self.assertTrue((PLUGIN / openai["onboardingSkill"]).is_file())
        self.assertLessEqual(len(openai["interface"]["displayName"]), 30)
        self.assertLessEqual(len(openai["interface"]["shortDescription"]), 30)
        self.assertLessEqual(len(openai["interface"]["defaultPrompt"]), 3)
        self.assertFalse((PLUGIN / ".codex-plugin").exists())

    def test_marketplaces_point_to_plugin(self):
        claude = load(ROOT / ".claude-plugin" / "marketplace.json")["plugins"][0]
        codex = load(ROOT / ".agents" / "plugins" / "marketplace.json")["plugins"][0]
        for name, source in (
            (claude["name"], claude["source"]), (codex["name"], codex["source"]["path"]),
        ):
            self.assertEqual(name, PLUGIN.name)
            self.assertEqual((ROOT / source).resolve(), PLUGIN)

    def test_skill_names_match_folders(self):
        skills = sorted((PLUGIN / "skills").iterdir())
        self.assertEqual([s.name for s in skills], ["clip", "finish", "setup"])
        for skill in skills:
            text = (skill / "SKILL.md").read_text(encoding="utf-8")
            self.assertTrue(text.startswith(f"---\nname: {skill.name}\n"))
            info = (skill / "agents" / "openai.yaml").read_text(encoding="utf-8")
            short = re.search(r'short_description: "(.+)"', info)[1]
            self.assertTrue(25 <= len(short) <= 64, short)
            self.assertIn(f"${skill.name} ", info)

    def test_hdr_without_zscale_is_explained(self):
        script = PLUGIN / "skills" / "clip" / "scripts" / "clip.py"
        spec = importlib.util.spec_from_file_location("clip", script)
        clip = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(clip)
        no_filters = subprocess.CompletedProcess([], 0, stdout=b"", stderr=b"")
        with mock.patch.object(clip, "probe", return_value={"hdr": True}), \
                mock.patch.object(clip, "run", return_value=no_filters), \
                mock.patch.object(sys, "argv", ["clip.py", "scan", str(script)]), \
                mock.patch.object(sys, "stdout", io.TextIOWrapper(io.BytesIO())), \
                mock.patch.object(sys, "stderr", io.TextIOWrapper(io.BytesIO())), \
                self.assertRaises(SystemExit) as caught:
            clip.main()
        self.assertIn("ffmpeg-full", str(caught.exception))

    def test_document_links_exist(self):
        def anchors(path):
            # GitHub の見出しリンクと同じ変換（小文字にし、記号を除き、空白を - にする）
            heads = re.findall(r"^#+ (.+)$", path.read_text(encoding="utf-8"), re.MULTILINE)
            return {re.sub(r"[^\w\- ]", "", head.lower()).replace(" ", "-") for head in heads}

        for name in ("README.md", "docs/INSTALL.md"):
            page = ROOT / name
            text = page.read_text(encoding="utf-8")
            self.assertNotIn("OWNER", text)
            for link in re.findall(r"\]\(([^)]+)\)", text):
                if link.startswith("https://"):
                    continue
                file, _, anchor = link.partition("#")
                target = page.parent / file if file else page
                self.assertTrue(target.exists(), (name, link))
                if anchor:
                    self.assertIn(anchor, anchors(target), (name, link))

    def test_setup_ready(self):
        code, data = check()
        self.assertEqual(code, 0, data)
        self.assertTrue(data["ready"])
        self.assertEqual(data["install_commands"], [])

    def test_setup_reports_missing_ffmpeg(self):
        code, data = check(PATH="")
        self.assertEqual(code, 1)
        self.assertFalse(data["ready"])
        self.assertEqual(len(data["install_commands"]), 1)
        self.assertIn("ffmpeg", data["install_commands"][0].lower())


if __name__ == "__main__":
    unittest.main()
