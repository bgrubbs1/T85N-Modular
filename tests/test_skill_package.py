"""Verify that the local skills package and example config are structurally safe."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class SkillPackageTests(unittest.TestCase):
    def test_manifest_and_two_skill_frontmatters(self):
        package = ROOT / "plugins" / "t85n-recorded-review"
        manifest = json.loads((package/".codex-plugin"/"plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["name"],"t85n-recorded-review")
        self.assertEqual(manifest["skills"],"./skills/")
        self.assertNotIn("mcpServers",manifest)
        skills = sorted((package/"skills").glob("*/SKILL.md"))
        self.assertEqual(len(skills),2)
        for skill in skills:
            with self.subTest(skill=skill.parent.name):
                content=skill.read_text(encoding="utf-8")
                self.assertTrue(content.startswith("---\n"),skill.name)
                header=content.split("---",2)[1]
                self.assertIn("name: "+skill.parent.name,header)
                self.assertIn("description: ",header)
                self.assertNotIn("file:///C:",content)

    def test_mcp_example_is_local_passive(self):
        config=json.loads((ROOT/"plugins"/"t85n-mcp.example.json").read_text(encoding="utf-8"))
        self.assertEqual(set(config["mcpServers"]),{"t85n-recorded-data"})
        server=config["mcpServers"]["t85n-recorded-data"]
        self.assertEqual(server["command"],"python")
        args=server["args"]
        self.assertEqual(args[args.index("--profile")+1],"passive")
        self.assertIn("--db",args)
        self.assertNotIn("url",server)

if __name__=="__main__":
    unittest.main()
