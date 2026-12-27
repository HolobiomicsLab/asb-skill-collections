"""Offline contract tests for the Crossref retraction monitor."""

from __future__ import annotations

import io
import json
import urllib.error
from datetime import datetime, timezone
from pathlib import Path

import pytest
import yaml

from scripts import check_retractions as retractions


REFERENCE_DATE = datetime(2026, 11, 8, tzinfo=timezone.utc)


def write_corpus(root: Path, domain: str, version: str, papers: list[dict]) -> Path:
    """Write one minimal corpus and return its path."""
    path = root / domain / version / "corpus.yaml"
    path.parent.mkdir(parents=True)
    path.write_text(yaml.safe_dump({"papers": papers}), encoding="utf-8")
    return path


def paper(doi: str | None, title: str = "Paper", status: str = "included") -> dict:
    """Build a corpus paper row."""
    return {"name": title.lower(), "doi": doi, "title": title, "status": status}


def response(message: dict) -> dict:
    """Wrap a Crossref message in its response envelope."""
    return {"message": message}


def run_scan(tmp_path: Path, fetch, papers: list[dict] | None = None) -> dict:
    """Scan one released fixture with an injected Crossref client."""
    collections = tmp_path / "collections"
    staged = tmp_path / "staged-collections"
    staged.mkdir()
    write_corpus(collections, "metabolomics", "v3", papers or [paper("10.1/clean")])
    return retractions.check_collections(
        collections, staged, fetch_json=fetch, sleep=lambda _: None
    )


def test_not_retracted_is_clean(tmp_path: Path):
    report = run_scan(tmp_path, lambda _: response({"title": ["Paper"]}))
    collection = report["collections"][0]
    assert collection["checked"] == ["10.1/clean"]
    assert collection["retracted"] == []
    assert collection["errors"] == []
    assert report["exit_code"] == 0


def test_update_to_retraction_includes_notice_and_date(tmp_path: Path):
    payload = response(
        {
            "title": ["Retracted paper"],
            "update-to": [
                {
                    "type": "retraction",
                    "DOI": "10.1/notice",
                    "updated": {"date-parts": [[2026, 10, 30]]},
                }
            ],
        }
    )
    report = run_scan(
        tmp_path, lambda _: payload, [paper("10.1/retracted", "Original title")]
    )
    hit = report["collections"][0]["retracted"][0]
    assert hit == {
        "doi": "10.1/retracted",
        "title": "Original title",
        "retraction_doi": "10.1/notice",
        "retraction_date": "2026-10-30",
        "source": "update-to",
    }
    assert report["exit_code"] == 1


def test_relation_retraction_is_detected(tmp_path: Path):
    payload = response(
        {"relation": {"is-retracted-by": [{"id-type": "doi", "id": "10.1/notice"}]}}
    )
    report = run_scan(tmp_path, lambda _: payload, [paper("10.1/relation")])
    hit = report["collections"][0]["retracted"][0]
    assert hit["retraction_doi"] == "10.1/notice"
    assert hit["retraction_date"] is None
    assert hit["source"] == "relation.is-retracted-by"
    assert report["exit_code"] == 1


def test_http_404_is_an_error_not_a_clean_result(tmp_path: Path):
    def fetch(url: str):
        raise urllib.error.HTTPError(url, 404, "Not Found", {}, io.BytesIO(b""))

    report = run_scan(tmp_path, fetch)
    error = report["collections"][0]["errors"][0]
    assert error["kind"] == "http"
    assert error["status"] == 404
    assert report["collections"][0]["checked"] == []
    assert report["exit_code"] == 2


def test_rate_limit_is_retried_with_retry_after(tmp_path: Path):
    calls = []

    def fetch(url: str):
        calls.append(url)
        if len(calls) == 1:
            raise urllib.error.HTTPError(
                url, 429, "Rate limited", {"Retry-After": "7"}, io.BytesIO(b"")
            )
        return response({})

    report = run_scan(tmp_path, fetch)
    assert len(calls) == 2
    assert report["exit_code"] == 0


def test_retry_delay_honours_retry_after_and_sleep_is_injectable(tmp_path: Path):
    calls = []
    sleeps = []

    def fetch(url: str):
        calls.append(url)
        if len(calls) == 1:
            raise urllib.error.HTTPError(
                url, 429, "Rate limited", {"Retry-After": "7"}, io.BytesIO(b"")
            )
        return response({})

    collections = tmp_path / "collections"
    staged = tmp_path / "staged-collections"
    staged.mkdir()
    write_corpus(collections, "metabolomics", "v3", [paper("10.1/rate-limit")])
    report = retractions.check_collections(
        collections, staged, fetch_json=fetch, sleep=sleeps.append
    )
    assert sleeps == [7.0]
    assert report["exit_code"] == 0


def test_timeout_exhausts_bounded_retries_and_blocks_completion(tmp_path: Path):
    calls = []

    def fetch(_: str):
        calls.append(True)
        raise TimeoutError("timed out")

    report = run_scan(tmp_path, fetch)
    assert len(calls) == retractions.MAX_ATTEMPTS
    error = report["collections"][0]["errors"][0]
    assert error["kind"] == "timeout"
    assert error["status"] is None
    assert report["exit_code"] == 2


def test_status_filter_missing_doi_and_both_roots(tmp_path: Path):
    collections = tmp_path / "collections"
    staged = tmp_path / "staged-collections"
    write_corpus(
        collections,
        "metabolomics",
        "v3",
        [
            paper("10.1/included"),
            paper("10.1/excluded", status="hold"),
            paper(None, "No DOI"),
        ],
    )
    write_corpus(
        staged, "metabolomics", "v4", [paper("10.1/accepted", status="accepted")]
    )
    report = retractions.check_collections(
        collections, staged, fetch_json=lambda _: response({}), sleep=lambda _: None
    )
    assert [(row["collection"], row["version"]) for row in report["collections"]] == [
        ("metabolomics", "v3"),
        ("metabolomics", "v4"),
    ]
    assert report["collections"][0]["checked"] == ["10.1/included"]
    assert report["collections"][0]["skipped"][0]["reason"] == "no_doi"
    assert report["collections"][1]["checked"] == ["10.1/accepted"]


def test_dry_run_does_not_fetch_and_preserves_pending_dois(tmp_path: Path):
    def fetch(_: str):
        raise AssertionError("dry-run must not fetch")

    collections = tmp_path / "collections"
    staged = tmp_path / "staged-collections"
    staged.mkdir()
    write_corpus(collections, "metabolomics", "v3", [paper("10.1/clean")])
    dry_report = retractions.check_collections(
        collections,
        staged,
        fetch_json=fetch,
        sleep=lambda _: None,
        dry_run=True,
    )
    assert dry_report["collections"][0]["pending"] == ["10.1/clean"]
    assert dry_report["exit_code"] == 0


def test_render_issue_has_stable_collection_marker():
    title, body = retractions.render_issue(
        "metabolomics",
        "v3",
        [
            {
                "doi": "10.1/retracted",
                "title": "Original title",
                "retraction_doi": "10.1/notice",
                "retraction_date": "2026-10-30",
            }
        ],
    )
    assert "metabolomics/v3" in title
    assert body.splitlines()[0] == "<!-- asb-retraction-watch: metabolomics/v3 -->"
    assert "10.1/notice" in body
    assert "2026-10-30" in body
    assert "reviewed release action" in body


def existing_issue(marker: bool, created_at: str, number: int = 42) -> dict:
    """Build an issue list row with the CLI's normalized date key."""
    body = (
        "<!-- asb-retraction-watch: metabolomics/v3 -->"
        if marker
        else "Same title, no marker"
    )
    return {
        "number": number,
        "title": "Retraction",
        "body": body,
        "created_at": created_at,
    }


def test_recent_matching_issue_gets_a_comment_command():
    commands = retractions.recommend_issue_commands(
        "metabolomics",
        "v3",
        [{"doi": "10.1/retracted", "title": "Paper"}],
        [existing_issue(True, "2026-10-20T00:00:00Z")],
        REFERENCE_DATE,
    )
    assert len(commands) == 1
    assert commands[0].startswith("gh issue comment 42 ")
    assert "issue create" not in commands[0]


@pytest.mark.parametrize(
    "issues",
    [
        [],
        [existing_issue(False, "2026-11-01T00:00:00Z")],
        [existing_issue(True, "2026-09-01T00:00:00Z")],
    ],
)
def test_missing_unmarked_or_old_issue_gets_a_create_command(issues):
    commands = retractions.recommend_issue_commands(
        "metabolomics",
        "v3",
        [{"doi": "10.1/retracted", "title": "Paper"}],
        issues,
        REFERENCE_DATE,
    )
    assert len(commands) == 1
    assert commands[0].startswith("gh issue create ")
    assert "--label retraction-watch" in commands[0]


def test_main_writes_machine_report_and_prints_recommended_command(
    tmp_path: Path, capsys
):
    collections = tmp_path / "collections"
    staged = tmp_path / "staged-collections"
    staged.mkdir()
    write_corpus(collections, "metabolomics", "v3", [])
    issues = tmp_path / "issues.json"
    issues.write_text(json.dumps([]), encoding="utf-8")
    report_path = tmp_path / "report.json"
    exit_code = retractions.main(
        [
            "--collections",
            str(collections),
            "--staged",
            str(staged),
            "--existing-issues",
            str(issues),
            "--report",
            str(report_path),
            "--dry-run",
            "--reference-date",
            "2026-11-08",
        ]
    )
    assert exit_code == 0
    assert json.loads(report_path.read_text(encoding="utf-8"))["exit_code"] == 0
    assert capsys.readouterr().out == ""


def test_main_reports_the_retraction_when_errors_accompany_it(
    tmp_path: Path, monkeypatch, capsys
):
    collections = tmp_path / "collections"
    staged = tmp_path / "staged-collections"
    staged.mkdir()
    write_corpus(
        collections,
        "metabolomics",
        "v3",
        [paper("10.1/retracted"), paper("10.1/error")],
    )

    def fetch(url: str):
        if "retracted" in url:
            return response(
                {"update-to": [{"type": "retraction", "DOI": "10.1/notice"}]}
            )
        raise urllib.error.HTTPError(url, 404, "Not Found", {}, io.BytesIO(b""))

    monkeypatch.setattr(
        retractions, "default_fetch_json", lambda url, user_agent: fetch(url)
    )
    exit_code = retractions.main(
        [
            "--collections",
            str(collections),
            "--staged",
            str(staged),
            "--reference-date",
            "2026-11-08",
        ]
    )
    assert exit_code == 3
    out = capsys.readouterr().out
    assert out.startswith("gh issue create ") and "10.1/retracted" in out


def test_workflow_yaml_parses_and_names_script():
    path = (
        Path(__file__).parent.parent
        / "scripts"
        / "templates"
        / "domain-retraction-watch.yml"
    )
    workflow = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert workflow[True]["schedule"] == [{"cron": "0 6 1 * *"}]
    assert workflow["permissions"] == {"contents": "read", "issues": "write"}
    steps = workflow["jobs"]["retraction-watch"]["steps"]
    run_text = "\n".join(step.get("run", "") for step in steps)
    assert "check_retractions.py" in run_text
    assert "gh issue list" in run_text
    assert "<TOOLING_SHA>" in path.read_text(encoding="utf-8")


def crossref_fixture() -> dict:
    """Load the trimmed public Crossref record of a retracted article."""
    path = Path(__file__).parent / "fixtures" / "crossref" / "retracted-article.json"
    return json.loads(path.read_text(encoding="utf-8"))


def test_updated_by_retraction_is_detected_from_the_public_record():
    """Crossref records the retraction in updated-by on the article record."""
    message = crossref_fixture()["message"]
    hits = retractions.retraction_records(
        message, "10.1016/s0140-6736(97)11096-0", "Ileal-lymphoid-nodular hyperplasia"
    )
    assert len(hits) == 1
    assert hits[0] == {
        "doi": "10.1016/s0140-6736(97)11096-0",
        "title": "Ileal-lymphoid-nodular hyperplasia",
        "retraction_doi": "10.1016/s0140-6736(10)60175-4",
        "retraction_date": "2010-02-06",
        "source": "updated-by",
    }


def test_scan_detects_the_fixture_retraction_end_to_end(tmp_path: Path):
    payload = crossref_fixture()
    report = run_scan(
        tmp_path,
        lambda _: payload,
        [paper("10.1016/s0140-6736(97)11096-0", "Ileal-lymphoid-nodular hyperplasia")],
    )
    collection = report["collections"][0]
    assert collection["errors"] == []
    assert len(collection["retracted"]) == 1
    assert collection["retracted"][0]["source"] == "updated-by"
    assert collection["retracted"][0]["retraction_doi"] == "10.1016/s0140-6736(10)60175-4"
    assert report["exit_code"] == 1


def test_same_notice_doi_from_two_sources_gives_one_hit():
    message = {
        "update-to": [
            {
                "type": "retraction",
                "DOI": "10.1/notice",
                "updated": {"date-parts": [[2026, 10, 30]]},
            }
        ],
        "updated-by": [
            {
                "type": "retraction",
                "DOI": "10.1/notice",
                "updated": {"date-parts": [[2026, 11, 1]]},
            }
        ],
    }
    hits = retractions.retraction_records(message, "10.1/paper", "Paper")
    assert len(hits) == 1
    assert hits[0]["source"] == "update-to"
    assert hits[0]["retraction_date"] == "2026-10-30"


def test_updated_by_type_match_is_case_insensitive():
    message = {
        "updated-by": [
            {
                "type": "Retraction",
                "DOI": "10.1/notice",
                "updated": {"date-parts": [[2026, 5, 4]]},
            }
        ]
    }
    hits = retractions.retraction_records(message, "10.1/paper", "Paper")
    assert len(hits) == 1
    assert hits[0]["retraction_date"] == "2026-05-04"
    assert hits[0]["source"] == "updated-by"


def test_relation_and_updated_by_merge_across_doi_case_and_keep_the_date():
    message = {"relation": {"is-retracted-by": [{"id-type": "doi", "id": "10.1/NOTICE"}]}, "updated-by": [{"type": "retraction", "DOI": "10.1/notice", "updated": {"date-parts": [[2026, 5, 4]]}}]}
    hits = retractions.retraction_records(message, "10.1/paper", "Paper")
    assert len(hits) == 1
    assert hits[0]["retraction_date"] == "2026-05-04"


def test_distinct_or_unnamed_notices_are_kept_and_other_types_are_not():
    message = {"updated-by": [{"type": "retraction", "DOI": "10.1/a"}, {"type": "retraction", "DOI": "10.1/b"}, {"type": "retraction"}, {"type": "partial_retraction", "DOI": "10.1/c"}]}
    hits = retractions.retraction_records(message, "10.1/paper", "Paper")
    assert [hit["retraction_doi"] for hit in hits] == ["10.1/a", "10.1/b", None]


def test_render_issue_counts_papers_not_notices():
    hits = [
        {
            "doi": "10.1/paper",
            "title": "Paper",
            "retraction_doi": "10.1/notice-a",
            "retraction_date": "2026-01-01",
        },
        {
            "doi": "10.1/paper",
            "title": "Paper",
            "retraction_doi": "10.1/notice-b",
            "retraction_date": "2026-02-02",
        },
    ]
    title, body = retractions.render_issue("metabolomics", "v3", hits)
    assert title == "[retraction-watch] 1 retracted paper(s) in metabolomics/v3"
    lines = body.splitlines()
    assert lines[1] == "Crossref reports 1 retracted paper(s) in `metabolomics/v3`."
    rows = [line for line in lines if line.startswith("| `")]
    assert len(rows) == 2


def test_other_agency_dois_are_not_covered_and_leave_the_run_complete(tmp_path: Path):
    """Another agency's DOI is never asked to Crossref and never an error."""
    calls = []

    def fetch(url: str):
        calls.append(url)
        return response({})

    report = run_scan(
        tmp_path,
        fetch,
        [
            paper("10.48550/arxiv.2404.02360", "A"),
            paper("10.5281/zenodo.14009575", "B"),
            paper("10.6084/m9.figshare.28876751.v2", "C"),
            paper("10.25345/C5FD2F", "D"),
        ],
    )
    collection = report["collections"][0]
    assert len(collection["not_covered"]) == 4
    assert collection["not_covered"][0] == {
        "doi": "10.48550/arxiv.2404.02360",
        "title": "A",
        "agency": "DataCite",
    }
    assert collection["errors"] == []
    assert report["exit_code"] == 0
    assert calls == []


@pytest.mark.parametrize(
    "doi, reason",
    [
        ("https://doi.org/10.1/x", "not of the form 10.<number>/<name>"),
        ("10.1021/acs.analchem.1c03163?ref=", "text of a web address after the DOI"),
        (
            "10.1101/2021.04.23.440821v1",
            "version marker of a preprint page after the DOI",
        ),
        (
            "10.1101/2025.04.28.651123v1.abstract",
            "version marker of a preprint page after the DOI",
        ),
        (
            "10.1016/1044-0305",
            "journal number only, without the part that names the article",
        ),
        ("10.1111/jipb.13774-cyan", "word added after the article number"),
        ("10.5281/zenodo.1?ref=", "text of a web address after the DOI"),
    ],
)
def test_malformed_dois_have_their_own_class(tmp_path: Path, doi: str, reason: str):
    def fetch(url: str):
        raise urllib.error.HTTPError(url, 404, "Not Found", {}, io.BytesIO(b""))

    report = run_scan(tmp_path, fetch, [paper(doi, "T")])
    collection = report["collections"][0]
    assert collection["malformed"] == [{"doi": doi, "title": "T", "reason": reason}]
    assert collection["errors"] == []
    assert report["exit_code"] == 2


def test_sound_doi_not_found_stays_an_error(tmp_path: Path):
    def fetch(url: str):
        raise urllib.error.HTTPError(url, 404, "Not Found", {}, io.BytesIO(b""))

    report = run_scan(tmp_path, fetch, [paper("10.1021/acs.analchem.5c00520")])
    collection = report["collections"][0]
    assert collection["malformed"] == []
    assert collection["errors"][0]["status"] == 404
    assert report["exit_code"] == 2


def test_malformed_doi_without_an_answer_stays_an_error(tmp_path: Path):
    def fetch(url: str):
        raise TimeoutError("timed out")

    report = run_scan(tmp_path, fetch, [paper("10.1101/2021.04.23.440821v1")])
    collection = report["collections"][0]
    assert collection["malformed"] == []
    assert collection["errors"][0]["kind"] == "timeout"
    assert report["exit_code"] == 2


def test_odd_looking_doi_known_to_crossref_is_checked(tmp_path: Path):
    report = run_scan(
        tmp_path, lambda _: response({}), [paper("10.1111/jipb.13774-cyan")]
    )
    collection = report["collections"][0]
    assert collection["malformed"] == []
    assert "10.1111/jipb.13774-cyan" in collection["checked"]
    assert report["exit_code"] == 0


def test_retraction_beside_a_malformed_doi_exits_three(tmp_path: Path):
    retracted_doi = "10.1016/s0140-6736(97)11096-0"

    def fetch(url: str):
        if url == retractions.crossref_work_url(retracted_doi):
            return crossref_fixture()
        raise urllib.error.HTTPError(url, 404, "Not Found", {}, io.BytesIO(b""))

    report = run_scan(
        tmp_path,
        fetch,
        [paper(retracted_doi), paper("10.1101/2021.04.23.440821v1")],
    )
    collection = report["collections"][0]
    assert report["exit_code"] == 3
    assert len(collection["retracted"]) == 1
    assert len(collection["malformed"]) == 1


def test_summary_line_counts_each_class():
    row = {
        "collection": "demo",
        "version": "v1",
        "checked": ["10.1/a", "10.1/b", "10.1/c", "10.1/d", "10.1/e"],
        "retracted": [{"doi": "10.1/A"}, {"doi": "10.1/a"}],
        "not_covered": [{"doi": "10.1/f"}, {"doi": "10.1/g"}],
        "malformed": [{"doi": "10.1/h"}, {"doi": "10.1/i"}, {"doi": "10.1/j"}],
        "errors": [
            {"doi": "10.1/k"},
            {"doi": "10.1/l"},
            {"doi": "10.1/m"},
            {"doi": "10.1/n"},
        ],
        "skipped": [{} for _ in range(6)],
    }
    assert retractions.summary_line(row) == (
        "demo/v1: 5 checked, 1 retracted, 2 not covered, 3 malformed, 4 errors, "
        "6 without a DOI"
    )


def test_monitor_step_lets_a_retraction_reach_the_issue_step(tmp_path: Path):
    import os
    import subprocess

    template = (
        Path(__file__).parent.parent
        / "scripts"
        / "templates"
        / "domain-retraction-watch.yml"
    )
    workflow = yaml.safe_load(template.read_text(encoding="utf-8"))
    steps = workflow["jobs"]["retraction-watch"]["steps"]
    run_text = next(step["run"] for step in steps if step.get("id") == "monitor")

    def fake_python(exit_code: int, print_command: bool) -> str:
        lines = [
            "#!/bin/sh",
            'if [ "$1" = "-c" ]; then',
            "  exit 0",
            "fi",
        ]
        if print_command:
            lines.append('echo "gh issue create --title t"')
        lines.append(f"exit {exit_code}")
        return "\n".join(lines) + "\n"

    def run_case(name: str, script: str):
        folder = tmp_path / name
        bin_dir = folder / "bin"
        bin_dir.mkdir(parents=True)
        python = bin_dir / "python"
        python.write_text(script, encoding="utf-8")
        python.chmod(0o755)
        output = folder / "github_output.txt"
        output.write_text("", encoding="utf-8")
        env = {
            "PATH": str(bin_dir) + os.pathsep + os.environ["PATH"],
            "GITHUB_OUTPUT": str(output),
            "CROSSREF_MAILTO": "",
        }
        proc = subprocess.run(
            ["bash", "-e", "-c", run_text],
            cwd=folder,
            env=env,
            capture_output=True,
            text=True,
        )
        return proc, output

    for code, expected in [(0, 0), (1, 0), (2, 2), (3, 0), (4, 4)]:
        proc, output = run_case(
            f"code-{code}", fake_python(code, print_command=code in (1, 3))
        )
        assert proc.returncode == expected, (
            f"exit code {code}: step returned {proc.returncode}, expected {expected}"
            f"\nstdout: {proc.stdout}\nstderr: {proc.stderr}"
        )
        assert f"exit_code={code}" in output.read_text(encoding="utf-8")

    proc, output = run_case("crash", fake_python(1, print_command=False))
    assert proc.returncode == 4
    assert "exit_code=1" in output.read_text(encoding="utf-8")
    assert "did not finish" in proc.stdout

    # The same guard for an incomplete run that printed nothing.
    proc, _ = run_case("crash-3", fake_python(3, print_command=False))
    assert proc.returncode == 4

    # A run whose only command comments on an existing issue is a normal run.
    comment = fake_python(1, print_command=True).replace("issue create", "issue comment")
    proc, _ = run_case("comment", comment)
    assert proc.returncode == 0


def test_issue_step_runs_for_one_and_three_and_the_job_still_fails():
    import subprocess

    template = (
        Path(__file__).parent.parent
        / "scripts"
        / "templates"
        / "domain-retraction-watch.yml"
    )
    workflow = yaml.safe_load(template.read_text(encoding="utf-8"))
    steps = workflow["jobs"]["retraction-watch"]["steps"]
    issue_step = next(
        step for step in steps if step.get("run") == "bash retraction-commands.sh"
    )
    assert issue_step["if"] == (
        "steps.monitor.outputs.exit_code == '1' "
        "|| steps.monitor.outputs.exit_code == '3'"
    )
    last_step = steps[-1]
    assert last_step["if"] == "steps.monitor.outputs.exit_code == '3'"
    proc = subprocess.run(
        ["bash", "-e", "-c", last_step["run"]], capture_output=True, text=True
    )
    assert proc.returncode == 3


def test_malformed_doi_with_a_server_failure_stays_an_error(tmp_path: Path):
    """An outage of Crossref is never a defect of the corpus."""

    def fetch(url: str):
        raise urllib.error.HTTPError(url, 503, "Unavailable", {}, io.BytesIO(b""))

    report = run_scan(tmp_path, fetch, [paper("10.1101/2021.04.23.440821v1")])
    collection = report["collections"][0]
    assert collection["malformed"] == []
    assert collection["errors"][0]["status"] == 503


def test_main_prints_the_command_and_the_summary_of_a_complete_run(
    tmp_path: Path, monkeypatch, capsys
):
    write_corpus(tmp_path / "collections", "demo", "v1", [paper("10.1/retracted")])
    message = {"updated-by": [{"type": "retraction", "DOI": "10.1/notice"}]}
    monkeypatch.setattr(
        retractions, "default_fetch_json", lambda url, user_agent: response(message)
    )
    arguments = ["--collections", str(tmp_path / "collections")]
    arguments += ["--staged", str(tmp_path / "staged-collections")]
    assert retractions.main(arguments) == 1
    captured = capsys.readouterr()
    assert captured.out.startswith("gh issue create ")
    assert captured.err.startswith("demo/v1: 1 checked, 1 retracted, ")


def test_a_row_without_a_doi_leaves_the_run_complete(tmp_path: Path):
    """A paper with no DOI is listed as skipped; it does not fail the run."""
    report = run_scan(
        tmp_path, lambda url: response({}), [paper("10.1/clean"), paper(None, "No DOI")]
    )
    collection = report["collections"][0]
    assert len(collection["skipped"]) == 1
    assert collection["errors"] == []
    assert report["exit_code"] == 0


@pytest.mark.parametrize(
    "doi, reason",
    [
        ("10.1021/acs.analchem.1c03163#abstract", "text of a web address after the DOI"),
        ("10.1016/1044-030X", "journal number only, without the part that names the article"),
        ("10.1016/1044-030x", "journal number only, without the part that names the article"),
    ],
)
def test_malformed_reason_edges(doi: str, reason: str):
    assert retractions.malformed_reason(doi) == reason


@pytest.mark.parametrize(
    "doi",
    [
        "10.1038/s41598-021-03864-x",
        "10.1021/acs.analchem.5c00520",
        "10.6084/m9.figshare.28876751.v2",
        "10.1/clean",
    ],
)
def test_sound_dois_have_no_malformed_reason(doi: str):
    assert retractions.malformed_reason(doi) is None
