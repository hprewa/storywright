"""Skills keep to the Agent Skills format, load in Claude Code, and every agent can reach them.

The format's rules: SKILL.md starts with frontmatter between `---` lines; the only fields are
name, description, license, compatibility, metadata and allowed-tools; name is at most 64
lowercase letters, digits and single hyphens, and matches its folder; description is 1 to 1024
characters. The frontmatter must also parse as YAML: a plain value holding ": " does not, which
is why every description here is in double quotes. This check reads one `key: value` per line,
the value plain or a JSON-style quoted string, and refuses anything else.

Reaching them: Claude Code loads a project's skills from .claude/skills/<name>/, so each skill
has a relative symlink there; the plugin manifest points at .agents/skills/; AGENTS.md names
every skill for agents that don't load skills.
"""

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS = ROOT / ".agents" / "skills"
FIELDS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
NAME = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
LINE = re.compile(r"^([a-z][a-z-]*): (.+)$")
YAML_SYMBOLS = tuple("-?:,[]{}#&*!|>'%@`")


def frontmatter(text):
    """The frontmatter's fields as a dict, or a string saying why they can't be read."""
    lines = text.split("\n")
    if lines[0] != "---":
        return "SKILL.md must start with a --- line"
    if "---" not in lines[1:]:
        return "the frontmatter has no closing --- line"
    fields = {}
    for line in lines[1:lines.index("---", 1)]:
        m = LINE.match(line)
        if not m:
            return f"can't read {line!r}: write one `key: value` per line"
        key, value = m.groups()
        if key in fields:
            return f"{key} appears twice"
        if value.startswith('"'):
            try:
                value = json.loads(value)
            except ValueError:
                return f"{key}: the quoted value isn't one closed string"
        elif value.startswith(YAML_SYMBOLS) or ": " in value or " #" in value or value.endswith(":"):
            return f"{key}: put the value in double quotes; YAML reads ': ', ' #' or a leading symbol as structure"
        fields[key] = value
    return fields


def skill_problems(folder):
    md = folder / "SKILL.md"
    if not md.is_file():
        return [f"{folder.name}: no SKILL.md"]
    fields = frontmatter(md.read_text(encoding="utf-8"))
    if isinstance(fields, str):
        return [f"{folder.name}: {fields}"]
    out = [f"{folder.name}: unknown field '{k}'" for k in fields if k not in FIELDS]
    name, desc = fields.get("name", ""), fields.get("description", "")
    if not NAME.match(name) or len(name) > 64:
        out.append(f"{folder.name}: name {name!r} must be lowercase letters, digits and single hyphens")
    if name != folder.name:
        out.append(f"{folder.name}: name {name!r} must match its folder")
    if not 1 <= len(desc) <= 1024:
        out.append(f"{folder.name}: description must be 1 to 1024 characters")
    return out


class Skills(unittest.TestCase):
    def folders(self):
        return sorted(p for p in SKILLS.iterdir() if p.is_dir())

    def test_every_skill_keeps_the_format(self):
        found = [line for f in self.folders() for line in skill_problems(f)]
        self.assertEqual(found, [])

    def test_check_catches_an_unquoted_colon(self):
        self.assertIn("double quotes", frontmatter("---\nname: x\ndescription: Do this: then that\n---\n"))

    def test_claude_code_reaches_every_skill(self):
        for f in self.folders():
            link = ROOT / ".claude" / "skills" / f.name
            self.assertTrue(link.is_symlink(), f"{link} must be a symlink to {f}")
            self.assertEqual(link.resolve(), f.resolve())

    def test_agents_md_names_every_skill(self):
        text = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
        for f in self.folders():
            self.assertIn(f"`.agents/skills/{f.name}/SKILL.md`", text)

    def test_plugin_manifests(self):
        plugin = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
        self.assertEqual(plugin["name"], "storywright")
        self.assertEqual((ROOT / plugin["skills"]).resolve(), SKILLS.resolve())
        self.assertEqual([p["name"] for p in market["plugins"]], ["storywright"])


if __name__ == "__main__":
    unittest.main()
