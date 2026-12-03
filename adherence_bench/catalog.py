"""A company's tools and policies, read from `companies/<company>/`."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re


# Administrative import flags are not missing runtime inputs.
REVIEW_FLAGS = frozenset({"effective_flow_settings_unreviewed"})


FRONT_MATTER = re.compile(r"\A---\n(.*?)\n---\n", re.S)


def split_policy(text: str) -> tuple[str, str]:
    """Split a policy file into (description, body); the description is the `description:` line of
    a leading `---` front-matter block, empty when the file has none."""
    match = FRONT_MATTER.match(text)
    if match is None:
        return "", text
    fields = dict(line.split(":", 1) for line in match.group(1).splitlines() if ":" in line)
    description = fields.get("description", "").strip()
    if len(description) >= 2 and description[0] == description[-1] and description[0] in "\"'":
        description = description[1:-1]
    return description, text[match.end():]


@dataclass
class DataTask:
    id: str
    name: str
    company: str
    task: dict
    root: Path | None = None

    @property
    def port_gaps(self) -> list[str]:
        """Preserve source import annotations without gating conversation execution."""
        return list(dict.fromkeys(value
                    for key in ("port_gaps", "blockers")
                    for value in self.task.get(key, []) if value not in REVIEW_FLAGS))


class Catalog:
    def __init__(self, company: str, root: Path | None = None):
        self.company = company
        self.root = root or Path(__file__).resolve().parents[1] / "companies" / company
        if not self.root.is_dir():
            raise ValueError(f"Unknown company: {company}")

    def tools(self) -> list[dict]:
        from adherence_bench.world import tool_schemas
        return tool_schemas(self.root)

    def _policies(self) -> dict[str, tuple[str, str]]:
        return {path.stem: split_policy(path.read_text(encoding="utf-8"))
                for path in sorted((self.root / "policies").glob("*.md"))}

    def policies(self) -> dict[str, str]:
        """Policy title -> body, the text open_policy returns."""
        return {title: body for title, (_, body) in self._policies().items()}

    def policy_descriptions(self) -> dict[str, str]:
        """Policy title -> one-line description, shown in the agent prompt."""
        return {title: description for title, (description, _) in self._policies().items()}
