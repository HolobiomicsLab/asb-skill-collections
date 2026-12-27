"""asb-mcp — an MCP skill-server for ASB skill collections.

The "skill provider, programmatically" endgame: exposes the collection's retrieval
surface as Model-Context-Protocol tools, so ANY MCP-capable agent (Claude Code,
Claude Desktop, Cursor, Cline, Codex, …) can search and fetch skills/workflows/
tools at run time — without installing the whole collection. It composes with a
Perspicacité MCP (evidence grounding): one server for skill retrieval, one for
grounding.

It reuses `asb_skill_index`, also used by `asbb search` and embedded in the
packaged router and semantic script's keyword mode. These surfaces return the
same ranked candidates and typed explanations. Pure-offline, no API key required.

Run, after `pip install -e ".[mcp]"` in a checkout (the package is not on PyPI):
    ASB_COLLECTIONS_ROOT=/path/to/checkout asb-mcp

Claude Desktop / Code config (mcpServers):
    {
      "asb-skills": {
        "command": "/path/to/venv/bin/asb-mcp",
        "env": {"ASB_COLLECTIONS_ROOT": "/path/to/asb-skill-collections"}
      }
    }

Requires the `mcp` extra, which pins `mcp>=1.2,<2`: mcp 2.x renamed `FastMCP`.

With an index of methods, the server also proposes published methods for a whole
task and gives the text of their articles (tools `find_methods` and `read_method`):
    ASB_METHODS_INDEX=/path/to/methods.sqlite
No index is published yet. docs/methods-index.md says how to build one.

Local load counting is **off unless `ASB_SKILLS_USAGE_PATH` is set**, and even
then it is purely local: it appends nothing to the network, records no user,
session or host identifier, and never stores a query string. See
`docs/design/skill-load-telemetry.md`; the network beacon described there stays
deferred pending the CNRS GDPR audit.
"""
from __future__ import annotations

import json
import os
import sqlite3
import sys
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

try:
    from mcp.server.fastmcp import FastMCP
    from mcp.server.fastmcp.exceptions import ToolError
except ModuleNotFoundError as exc:  # exercised by tests/test_mcp_import.py
    # The exception names what is missing: no `mcp` at all, or an mcp 2.x that
    # renamed FastMCP. Saying only "requires the 'mcp' package" was wrong in
    # the second case, where the package is installed.
    print(
        f"asb-mcp cannot import the MCP SDK: {exc}\n"
        "Install the server's extra from a checkout of asb-skill-collections:\n"
        '  pip install -e ".[mcp]"\n'
        "The extra pins mcp>=1.2,<2. With mcp 2.x installed, pin mcp<2:\n"
        '  pip install "mcp>=1.2,<2"',
        file=sys.stderr,
    )
    raise SystemExit(1)

from . import asb_skill_index as idx
from . import methods_index

#: The file written by `methods_index.build`. Without it the server has neither the tools that read it nor their instructions.
METHODS_INDEX_ENV = "ASB_METHODS_INDEX"

#: Rules of conduct belong here: an agent reads them before its task, and hardly follows them in the reply of a tool.
METHODS_RULE = (
    "These tools give the methods of published articles. Take the steps, thresholds and formulas of a method from them, never from memory. "
    "When two or three searches do not give the method that the task calls for, say so and give no value, even if you believe that you remember it."
)


@lru_cache(maxsize=1)
def _methods(path: Path, *identity) -> methods_index.Methods:
    """The open index. Its identity on disk is part of the key, so that a new file at the same path is opened."""
    return methods_index.Methods(path)


def _ask_methods(use) -> dict:
    """Answer from the index that the variable names, or say why it cannot be read."""
    path = Path(os.path.expanduser((os.environ.get(METHODS_INDEX_ENV) or "").strip()))
    try:
        on_disk = path.stat()
        return use(_methods(path, on_disk.st_ino, on_disk.st_mtime_ns, on_disk.st_size))
    except (OSError, sqlite3.DatabaseError) as error:
        why = getattr(error, "strerror", None) or str(error)
    return {"found": False, "note": f"No readable index of methods ({why}): set {METHODS_INDEX_ENV} to its file, or use search_skills."}


#: Why there are no methods here, or None when the index opens.
WITHOUT_METHODS = _ask_methods(lambda index: {"note": None})["note"]


class SkillServer(FastMCP):
    """The replies of these tools go on to a model provider: none names a folder of this machine."""

    async def call_tool(self, name, arguments):
        """The path of a file that cannot be read goes to stderr, for the person who runs the server, and not into the reply."""
        try:
            return await super().call_tool(name, arguments)
        except ToolError as error:
            unread = error.__cause__
            if not isinstance(unread, OSError):
                raise
            print(f"asb-mcp: {unread}", file=sys.stderr)
            raise ToolError(f"A file of the collections cannot be read: {unread.strerror or type(unread).__name__}") from None


mcp = SkillServer("asb-skills", instructions=None if WITHOUT_METHODS else METHODS_RULE)


# --------------------------------------------------------------------------- #
# Local skill-load counter — dormant by default.                              #
# --------------------------------------------------------------------------- #
#: Setting this to a writable path turns the counter on. Unset (or empty), the
#: server counts nothing and touches no file: `docs/design/skill-load-telemetry.md`
#: is deferred pending a GDPR audit by CNRS legal counsel, and a telemetry
#: feature that is on by default while its legal review is open is exactly the
#: thing that audit exists to prevent.
USAGE_PATH_ENV = "ASB_SKILLS_USAGE_PATH"

USAGE_SCHEMA_VERSION = "0.1"

#: The whole record. Nothing here identifies a user, a session, a machine or a
#: query: which skill was loaded, through which tool, how many times, and the
#: first and last hour it happened. Adding a field to this tuple is a privacy
#: decision, not a formatting one.
USAGE_FIELDS = ("skill_slug", "tool_name", "count", "first_seen", "last_seen")


def usage_path() -> Path | None:
    """The counter's output file, or ``None`` when the counter is off."""
    raw = (os.environ.get(USAGE_PATH_ENV) or "").strip()
    return Path(raw) if raw else None


def _utc_hour() -> str:
    """Now, truncated to the hour, UTC.

    The telemetry design rounds timestamps to the hour so individual sessions
    cannot be reconstructed from a sequence of events. The local counter keeps
    that property, because this file is meant to be handed over as-is when the
    collection-level rollup is eventually built — a local file that records
    minute-resolution activity would have to be sanitised first, and the step
    that has to be remembered is the step that gets forgotten.
    """
    return datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0).isoformat()


def _read_usage(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def record_skill_load(skill_slug: str, tool_name: str) -> bool:
    """Count one skill load in the local usage file. Returns whether it counted.

    A no-op returning ``False`` unless ``ASB_SKILLS_USAGE_PATH`` names a file.
    Read-modify-write of a small JSON document; a corrupt or unwritable file
    costs the caller nothing, because a counter that can break a skill lookup
    is worse than no counter.
    """
    path = usage_path()
    if path is None:
        return False
    now = _utc_hour()
    try:
        doc = _read_usage(path)
        records = doc.get("records")
        records = [r for r in records if isinstance(r, dict)] if isinstance(records, list) else []
        for record in records:
            if record.get("skill_slug") == skill_slug and record.get("tool_name") == tool_name:
                count = record.get("count")
                record["count"] = (count if isinstance(count, int) else 0) + 1
                record["last_seen"] = now
                break
        else:
            records.append(
                {
                    "skill_slug": skill_slug,
                    "tool_name": tool_name,
                    "count": 1,
                    "first_seen": now,
                    "last_seen": now,
                }
            )
        payload = {"schema_version": USAGE_SCHEMA_VERSION, "records": records}
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    except OSError:
        return False
    return True


@mcp.tool()
def list_collections() -> list[dict]:
    """List the available ASB skill collections (slug, version, counts, what's
    present). Call this first to learn what can be searched."""
    # `dir`, the folder on this machine, stays inside the package.
    return [{k: v for k, v in c.items() if k != "dir"} for c in idx.discover_collections(None)]


@mcp.tool()
def search_skills(query: str, collection: str | None = None,
                  technique: str | None = None, k: int = 10,
                  selector: str | None = None, tool: str | None = None,
                  edam: str | None = None, max_tools: int | None = None) -> list[dict]:
    """Search atomic skills by keywords. `collection` is 'slug' (latest)
    or 'slug/vN', or omit to search every collection. `technique` filters by tag
    (e.g. 'LC-MS'). Every result includes a versioned selector, qualified slug,
    matched fields, score, applied filters and fallback path. `selector='router'`
    keeps the deprecated router rule available for one release."""
    return idx.search(collection, "skills", query, technique=technique, k=k,
                      selector=selector, tool=tool, edam=edam, max_tools=max_tools)


@mcp.tool()
def search_workflows(query: str, collection: str | None = None, k: int = 5,
                     technique: str | None = None, selector: str | None = None,
                     tool: str | None = None, edam: str | None = None) -> list[dict]:
    """Search composite workflow super-skills (end-to-end pipelines). Use for a
    whole-pipeline goal. The selector, filters and explanation match skill search;
    member_tools are searchable and curated composites have no tool-count guard."""
    return idx.search(collection, "workflows", query, technique=technique, k=k,
                      selector=selector, tool=tool, edam=edam)


@mcp.tool()
def search_tools(query: str, collection: str | None = None, k: int = 10,
                 technique: str | None = None, selector: str | None = None,
                 edam: str | None = None) -> list[dict]:
    """Search tool records with the shared selector and qualified explanations."""
    return idx.search(collection, "tools", query, technique=technique, k=k,
                      selector=selector, edam=edam)


@mcp.tool()
def get_skill(slug: str, collection: str) -> str:
    """Return the full SKILL.md of one skill. `collection` is 'slug' or 'slug/vN'."""
    text = idx.get_item_text(collection, "skills", slug)
    if text is None:
        return f"NOT FOUND: skill {slug!r} in {collection!r}"
    record_skill_load(slug, "get_skill")
    return text


@mcp.tool()
def get_workflow(slug: str, collection: str) -> str:
    """Return the full SKILL.md of one composite workflow super-skill."""
    text = idx.get_item_text(collection, "workflows", slug)
    if text is None:
        return f"NOT FOUND: workflow {slug!r} in {collection!r}"
    record_skill_load(slug, "get_workflow")
    return text


def find_methods(need: str) -> dict:
    """Propose the published methods that fit a need, ten at most, best first. Then read the one you choose with read_method.

    Write `need` in English: in at most sixty words, the technical terms that the title, the abstract and the methods section
    of a suitable article would use for the kind of data, the task, the operations and the output, then the whole task as you
    have it, with its data and its constraints, not a summary. The name of a method is not needed. Each proposal gives its
    article (`doi`, `title`, `source`, `license`), whether its `text` can be read here, and its `abstract` or, when there is none here,
    `use_when`, a situation that its best `card` is written for. Compare them and choose the one that fits the need, often not
    the first. There is always a list, even for a need outside the `domains` covered: follow `note` when none of the
    methods is the one that the need calls for."""
    def use(index):
        methods = index.find(need)
        answer = {"found": True, "note": methods_index.NONE_FITS, "methods": methods} if methods else {"found": False, "note": "No method found: describe the need in English, with words of three letters or more."}
        return answer | {"domains": index.domains}

    return _ask_methods(use)


def read_method(doi: str, need: str = "", part: int = 1) -> dict:
    """Read the article of a method proposed by find_methods, word for word, before applying the method.

    Always give `need`, the whole task as for find_methods: a long article comes in parts, and the passages closest to `need`
    are in the first one. Read `note` before the rest: it asks to check that the article fits, says whether there is another
    `part`, and how far to trust what is given. `text` leaves out the list of references, and a table or a figure that it cites
    may be missing: open the published article for it. When the text is not in this index, `text` is null, and `page` holds
    its method rewritten in the order in which it is applied, or, without such a page, `cards` holds the ASB skills of this
    article, with its `abstract` when that one can be repeated. A free copy, when `note` says that one exists, is better than both.
    Cite the article: its `source`, its title and its DOI. When `source` is null, do not complete the authors from memory."""
    return _ask_methods(lambda index: index.read(doi, need, part))


if not WITHOUT_METHODS:
    mcp.tool()(find_methods)
    mcp.tool()(read_method)
elif (os.environ.get(METHODS_INDEX_ENV) or "").strip():
    print(f"asb-mcp: find_methods and read_method are off. {WITHOUT_METHODS}", file=sys.stderr)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
