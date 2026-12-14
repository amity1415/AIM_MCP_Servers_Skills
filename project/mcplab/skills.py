"""Agent skills: portable SKILL.md folders. Only names and descriptions are shown up front; the body is
loaded when the agent chooses the skill (progressive disclosure)."""
import re

from . import ROOT

SKILLS = ROOT / "skills"
NAME = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


class SkillError(ValueError):
    pass


def parse_skill(text, folder):
    """Split YAML-style front matter (name, description) from the instructions and check both fields."""
    match = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
    if not match:
        raise SkillError(f"{folder}: SKILL.md must start with front matter between --- lines")
    fields = {}
    for line in match.group(1).splitlines():
        key, sep, value = line.partition(":")
        if sep:
            fields[key.strip()] = value.strip()
    name, description = fields.get("name", ""), fields.get("description", "")
    if not NAME.match(name) or len(name) > 64 or name != folder:
        raise SkillError(f"{folder}: name must be lowercase-with-hyphens, at most 64 characters, and match the folder")
    if not description or len(description) > 1024:
        raise SkillError(f"{folder}: description must be 1 to 1024 characters")
    return {"name": name, "description": description, "body": match.group(2).strip()}


def load_skills(root=SKILLS):
    return [parse_skill((folder / "SKILL.md").read_text(encoding="utf-8"), folder.name)
            for folder in sorted(root.iterdir()) if (folder / "SKILL.md").is_file()]
