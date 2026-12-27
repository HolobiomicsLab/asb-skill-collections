"""No reply of the public server names a folder of the machine that runs it.

An agent passes every reply on to its model provider, so the folder of a
collection tells that provider the name of the account and how the disk is
arranged. The server still needs these folders to find its files: the tests
check both sides.
"""

import asyncio
import importlib
import json
import os
import pathlib
import sys

import pytest

REPO_ROOT = pathlib.Path(__file__).parent.parent
sys.path.insert(0, str(REPO_ROOT))

pytest.importorskip("mcp", reason="the MCP server needs the 'mcp' extra")
asb_mcp_server = pytest.importorskip("asb_skill_collections.asb_mcp_server", reason="the MCP server needs the 'mcp' extra")

from asb_skill_collections import asb_skill_index as idx  # noqa: E402
from asb_skill_collections import methods_index  # noqa: E402

SKILL = "---\nname: peak-filling\n---\n\nFill a missing peak from its neighbours.\n"

#: One call per tool. A tool that is added without a call here fails the first test.
CALLS = {
    "list_collections": {},
    "search_skills": {"query": "missing peak"},
    "search_workflows": {"query": "missing peak"},
    "search_tools": {"query": "missing peak"},
    "get_skill": {"slug": "peak-filling", "collection": "demo"},
    "get_workflow": {"slug": "peak-workflow", "collection": "demo"},
    "find_methods": {"need": "fill a missing peak"},
    "read_method": {"doi": "10.1/open", "need": "fill a missing peak"},
}
NOT_THERE = [
    ("search_skills", {"query": "peak", "collection": "nowhere"}),
    ("get_skill", {"slug": "nothing", "collection": "demo"}),
    ("get_workflow", {"slug": "nothing", "collection": "nowhere/v9"}),
    ("read_method", {"doi": "10.1/none"}),
]


@pytest.fixture
def collection(tmp_path):
    """A collection of one skill, one workflow and one tool."""
    root = tmp_path / "account-name" / "collections" / "demo" / "v1"
    row = {"slug": "peak-filling", "name": "peak filling", "description": "fill a missing peak", "techniques": ["LC-MS"], "tools": ["xcms"]}
    for name, text in {
        "skills_index.json": json.dumps([row]),
        "tools_index.json": json.dumps([row | {"slug": "xcms", "name": "xcms"}]),
        "workflows/workflows_index.json": json.dumps([row | {"slug": "peak-workflow"}]),
        "skills/peak-filling/SKILL.md": SKILL,
        "workflows/peak-workflow/SKILL.md": SKILL,
    }.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8")
    return root


@pytest.fixture
def server(monkeypatch, collection):
    """The server as it starts with this collection and an index of methods."""
    home = collection.parents[2]
    card = {"collection": "demo", "slug": "peak-filling", "description": "Use when a peak is missing.", "head": "Fill a missing peak", "page": "Use when a peak is missing.", "text": SKILL, "dois": ["10.1/open"]}
    article = {"doi": "10.1/open", "title": "Filling peaks", "authors": ["Ada Example"], "journal": "Journal of Examples", "year": 2026,
               "license": "CC-BY-4.0", "abstract": "A missing peak is filled.", "passages": [("Methods", "A missing peak is filled from its neighbours.")]}
    methods_index.build(home / "methods.sqlite", [card], [article])
    monkeypatch.setenv("ASB_COLLECTIONS_ROOT", str(home))
    monkeypatch.setenv(asb_mcp_server.METHODS_INDEX_ENV, str(home / "methods.sqlite"))
    yield importlib.reload(asb_mcp_server)
    monkeypatch.undo()
    importlib.reload(asb_mcp_server)


def reply(server, name, asked):
    """All that a client receives, the text of an error included."""
    try:
        return repr(asyncio.run(server.mcp.call_tool(name, asked)))
    except Exception as error:
        return f"{type(error).__name__}: {error}"


def host_paths(text, tmp_path):
    return [p for p in {str(tmp_path), str(tmp_path.resolve()), str(pathlib.Path.home()), "account-name"} if p in text]


def test_no_tool_names_a_folder_of_this_machine(server, tmp_path):
    listed = asyncio.run(server.mcp.list_tools())
    assert {t.name for t in listed} == set(CALLS)
    assert not host_paths(repr(listed), tmp_path)
    for name, asked in [*CALLS.items(), *NOT_THERE]:
        assert not host_paths(reply(server, name, asked), tmp_path), name


def test_the_server_still_finds_its_files(server, collection, tmp_path):
    """The other side: the folder stays inside the package, and the check above can see it."""
    found, = idx.discover_collections()
    assert found["dir"] == str(collection) and host_paths(repr(found), tmp_path)
    assert idx.resolve_collection_dir("demo") == collection
    assert server.get_skill("peak-filling", "demo") == SKILL == server.get_workflow("peak-workflow", "demo")
    listed, = server.list_collections()
    assert listed == {k: v for k, v in found.items() if k != "dir"}


@pytest.mark.skipif(not hasattr(os, "geteuid") or os.geteuid() == 0, reason="this account can read every file")
@pytest.mark.parametrize("name, file", [
    ("search_skills", "skills_index.json"), ("search_workflows", "workflows/workflows_index.json"), ("search_tools", "tools_index.json"),
    ("get_skill", "skills/peak-filling/SKILL.md"), ("get_workflow", "workflows/peak-workflow/SKILL.md"),
])
def test_an_error_says_what_is_wrong_without_the_folder(server, collection, tmp_path, name, file, capsys):
    (collection / file).chmod(0)
    said = reply(server, name, CALLS[name])
    assert "Permission denied" in said and not host_paths(said, tmp_path)
    assert str(collection / file) in capsys.readouterr().err  # the person who runs the server can still find the file
