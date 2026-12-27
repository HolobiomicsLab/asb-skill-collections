"""Methods are found by their cards and their text together, then one article is read, whole when it fits."""

from __future__ import annotations

import asyncio
import importlib
import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from asb_skill_collections import methods_index as mi

WRITTEN = {"authors": ["Ada Example", "Alan Sample"], "journal": "Journal of Examples", "year": 2026}
ARTICLES = [
    WRITTEN | {"doi": "10.1/open", "title": "Peak filling by shifted alignment", "license": "CC-BY-4.0", "abstract": "We fill peaks.",
     "passages": [("Introduction", "Spectra shift between samples."), ("Methods", "A missing peak is filled when its correlation exceeds 0.8."), ("Methods", "Samples were frozen.")]},
    WRITTEN | {"doi": "10.1/closed", "title": "Assembly of contigs", "license": None, "abstract": None, "free": True, "whole": True, "passages": []},
    WRITTEN | {"doi": "10.1/other", "title": "Another method", "license": "CC-BY-4.0", "abstract": None, "passages": [("Methods", "Blanks are divided by their total before any other step.")]},
]
CUT = 51_200  # bytes that some agent shells keep of a reply
CARDS = [
    {"collection": "metabolomics", "slug": "fill-peaks", "description": "Use when peaks are missing.", "head": "Fill missing peaks", "page": "Use when aligned spectra have missing peaks. Correlation decides.", "text": "Fill a missing peak.", "dois": ["10.1/open"]},
    {"collection": "genomics", "slug": "join-contigs", "description": "Use when contigs overlap.", "head": "Join contigs", "page": "Use when contigs overlap.", "text": "Join two contigs above 40 bases.", "dois": ["10.1/closed"]},
    {"collection": "metabolomics", "slug": "shared-step", "description": "Use when totals differ.", "head": "Normalise totals", "page": "Divide by the total signal.", "text": "Divide each blank.", "dois": ["10.1/open", "10.1/other"]},
]


@pytest.fixture
def index(tmp_path):
    assert mi.build(tmp_path / "x.sqlite", CARDS, ARTICLES) == {"articles": 3, "passages": 4, "cards": 3}
    return mi.Methods(tmp_path / "x.sqlite")


def test_a_method_is_described_by_its_abstract_or_by_its_card_when_it_has_none(index):
    methods = {m["doi"]: m for m in index.find("aligned spectra total contigs")}
    assert methods["10.1/open"]["abstract"] and methods["10.1/open"]["use_when"] is None
    assert methods["10.1/closed"]["abstract"] is None and methods["10.1/closed"]["use_when"] == "Use when contigs overlap."


def test_a_need_gets_a_list_with_what_each_method_is_for(index):
    first, *others = index.find("My aligned spectra have missing peaks")
    assert first == {"doi": "10.1/open", "title": "Peak filling by shifted alignment", "source": "Ada Example, Alan Sample. Journal of Examples, 2026", "license": "CC-BY-4.0", "license_url": "https://creativecommons.org/licenses/by/4.0/", "text": True, "abstract": "We fill peaks.", "use_when": None, "card": {"collection": "metabolomics", "slug": "fill-peaks"}}
    assert index.find("aligned spectra total contigs", limit=2) == index.find("aligned spectra total contigs")[:2]


def test_the_text_finds_what_no_card_says(index):
    """Only the text says 'frozen': the article comes with no card."""
    (only,) = index.find("frozen")
    assert (only["doi"], only["card"], only["use_when"]) == ("10.1/open", None, None)


def test_an_article_without_text_is_ranked_by_its_cards(index):
    (only,) = index.find("contigs overlap")
    assert only["doi"] == "10.1/closed" and only["text"] is False


def test_a_shared_card_proposes_each_of_its_articles_and_the_text_decides(index):
    assert [m["doi"] for m in index.find("divide blanks by the total")] == ["10.1/other", "10.1/open"]


def test_an_article_is_read_whole_when_it_fits(index):
    got = index.read(" 10.1/OPEN ")
    assert got["whole"] is True and got["license"] == "CC-BY-4.0"
    assert got["text"] == "# Peak filling by shifted alignment\n\n[Introduction]\nSpectra shift between samples.\n\n[Methods]\nA missing peak is filled when its correlation exceeds 0.8.\n\n[Methods]\nSamples were frozen."


def test_every_text_comes_with_what_its_license_asks_to_say(index):
    """Whole, in part, or in the list: its authors, its address, its license, and that it was cut."""
    for got in (index.read("10.1/open"), index.read("10.1/open", "correlation", size=150), index.find("missing peaks")[0]):
        assert (got["doi"], got["license_url"], got["source"]) == ("10.1/open", "https://creativecommons.org/licenses/by/4.0/", "Ada Example, Alan Sample. Journal of Examples, 2026")
        assert "note" not in got or "extracted automatically and cut into passages, without its figures" in got["note"]
    assert "extracted" not in index.read("10.1/closed")["note"]


def test_an_abstract_given_alone_comes_with_its_credit_too(tmp_path):
    mi.build(tmp_path / "x.sqlite", [CARDS[1]], [ARTICLES[1] | {"abstract": "We join contigs.", "license": "CC-BY-3.0"}])
    got = mi.Methods(tmp_path / "x.sqlite").read("10.1/closed")
    assert (got["abstract"], got["license"], got["license_url"]) == ("We join contigs.", "CC-BY-3.0", "https://creativecommons.org/licenses/by/3.0/")
    assert got["source"].startswith("Ada Example")


def test_the_file_does_not_hold_the_sentences_that_it_only_searches(tmp_path):
    """A card can quote its article: its words serve the search, their order is not kept."""
    page = "zebra walks over yellow bridges while apples fall"
    mi.build(tmp_path / "x.sqlite", [CARDS[1] | {"page": page}], [ARTICLES[1]])
    db = sqlite3.connect(tmp_path / "x.sqlite")
    db.execute("create virtual table temp.v using fts5vocab('main', 'page_words', 'instance')")
    kept = [w for w, in db.execute("select term from temp.v order by offset")]
    assert kept == sorted(mi.words(page)) != mi.words(page)


@pytest.mark.parametrize("version", [mi.VERSION - 1, mi.VERSION + 1])
def test_an_index_of_another_version_is_refused_with_both_numbers(tmp_path, version):
    mi.build(tmp_path / "x.sqlite", CARDS, ARTICLES)
    db = sqlite3.connect(tmp_path / "x.sqlite")
    db.execute(f"pragma user_version = {version}")
    db.commit()
    with pytest.raises(sqlite3.DatabaseError, match=f"version {version} and this server reads version {mi.VERSION}"):
        mi.Methods(tmp_path / "x.sqlite")


@pytest.mark.parametrize("license, address", [("CC0-1.0", "https://creativecommons.org/publicdomain/zero/1.0/"), ("CC-BY-2.0", "https://creativecommons.org/licenses/by/2.0/"), ("CC-BY-NC-ND-4.0", "https://creativecommons.org/licenses/by-nc-nd/4.0/"), ("other-oa", None), (None, None)])
def test_a_license_has_its_address(license, address):
    assert mi.license_url(license) == address


def test_a_long_list_of_authors_is_cut_in_a_reply_and_whole_in_the_file(tmp_path):
    names = [f"Author {n}" for n in range(12)]
    mi.build(tmp_path / "x.sqlite", [CARDS[0]], [ARTICLES[0] | {"authors": names, "journal": None}])
    index = mi.Methods(tmp_path / "x.sqlite")
    assert index.read("10.1/open")["source"] == ", ".join(names[:10]) + " et al. 2026"
    assert index.db.execute("select authors from article").fetchone() == ("; ".join(names),)
    assert mi.source("; ".join(names[:10]), None, None) == ", ".join(names[:10])
    assert mi.weight(mi.source("; ".join("N" * 200 for _ in range(12)), "J" * 300, 2020)) <= mi.CREDIT
    assert [mi.source(*x) for x in ((None, None, None), (None, "Cell", 2020), ("A; B", None, None))] == [None, "Cell, 2020", "A, B"]


def test_a_long_article_comes_in_parts_with_the_passages_closest_to_the_need_first(index):
    need = "which correlation fills a missing peak when spectra shift"
    first, second = (index.read("10.1/open", need, part, size=193) for part in (1, 2))
    assert first["whole"] is second["whole"] is False and len(first["text"]) <= 193
    assert first["text"].index("Spectra shift") < first["text"].index("exceeds 0.8") < first["text"].index("[...]") and "frozen" not in first["text"]
    assert "part 1 of 2, 2 of 3 passages" in first["note"] and "read part 2" in first["note"]
    assert "frozen" in second["text"] and "exceeds 0.8" not in second["text"] and "part 2 of 2" in second["note"] and "read part" not in second["note"]
    middle = index.read("10.1/open", "correlation", size=150)["text"]
    assert middle.count("[...]") == 2 and "exceeds 0.8" in middle


@pytest.mark.parametrize("part, size, parts", [(1, 0, 0), (1, 60, 0), (0, 180, 2), (3, 180, 2)])
def test_a_part_that_does_not_exist_is_said(index, part, size, parts):
    got = index.read("10.1/open", "missing peak", part, size)
    assert got["text"] is None and f"has {parts} parts" in got["note"]


def test_a_part_that_does_not_exist_does_not_change_the_need_of_the_others(index):
    first = index.read("10.1/open", "correlation", 1, size=150)["text"]
    index.read("10.1/open", "frozen samples", 0, size=150)
    rest = [index.read("10.1/open", "", part, size=150)["text"] for part in (2, 3)]
    assert all(sum(s in t for t in (first, *rest)) == 1 for s in ("Spectra shift", "exceeds 0.8", "frozen"))


def test_a_part_read_without_the_first_one_says_so(index, tmp_path):
    """The need of part 1 is lost when the server starts again."""
    index.read("10.1/open", "correlation", 99, size=150)
    alone = index.read("10.1/open", "frozen", 2, size=150)
    assert "Read part 1 again" in alone["note"] and "frozen" not in alone["note"]
    index.read("10.1/open", "correlation", 1, size=150)
    assert "'correlation'" in index.read("10.1/open", "frozen", 2, size=150)["note"]


def test_an_article_with_empty_passages_gives_its_cards(tmp_path):
    mi.build(tmp_path / "x.sqlite", CARDS, [ARTICLES[0], ARTICLES[1] | {"license": "CC-BY-4.0", "passages": [("Methods", " \n")]}, ARTICLES[2]])
    assert mi.Methods(tmp_path / "x.sqlite").read("10.1/closed")["cards"]


def test_an_article_without_text_needs_only_its_doi_and_its_title(tmp_path):
    mi.build(tmp_path / "x.sqlite", [CARDS[1]], [{"doi": "10.1/closed", "title": "Assembly of contigs"}])
    got = mi.Methods(tmp_path / "x.sqlite").read("10.1/closed")
    assert got["license"] is None and got["text"] is None and got["cards"]


def test_a_repeated_passage_is_given_once(tmp_path):
    mi.build(tmp_path / "x.sqlite", [CARDS[0]], [ARTICLES[0] | {"passages": [("Methods", s) for s in ("Shake it. " * 9, "Weigh it. " * 9, "Shake it. " * 9)]}])
    parts = [mi.Methods(tmp_path / "x.sqlite").read("10.1/open", "shake", part, size=200) for part in (1, 2)]
    texts = [p["text"] for p in parts]
    assert "1 of 2 passages" in parts[0]["note"]
    assert sum("Shake it" in t for t in texts) == sum("Weigh it" in t for t in texts) == 1


@pytest.mark.parametrize("written", ["10.1/open", "https://doi.org/10.1/OPEN", "http://dx.doi.org/10.1/open", "doi:10.1/open", " doi: 10.1/open"])
def test_a_doi_is_read_with_or_without_its_address(index, written):
    assert index.read(written)["doi"] == "10.1/open"


def test_a_text_longer_than_a_part_is_in_none_and_is_said():
    assert mi.portions([5, 50, 4, 3], [1, 0, 2, 3], 9) == [[0, 2], [3]]
    note = mi.said(2, [[0, 2], [3]], 4, "passages", "fill the peaks")
    assert "Too long to be given: 1 passages" in note and "'fill the peaks'" in note


def test_a_part_is_counted_in_bytes_as_the_reply_writes_them(tmp_path):
    """Signs of several bytes and line breaks weigh more than their characters."""
    passages = [("Methods", "Add 10 µL\n" * 60)] * 1 + [("Methods", f"Step {i}: 10 µL at −20 °C.\n" * 20) for i in range(200)]
    mi.build(tmp_path / "x.sqlite", [CARDS[0]], [ARTICLES[0] | {"passages": passages}])
    index = mi.Methods(tmp_path / "x.sqlite")
    got = index.read("10.1/open", "step")
    assert got["whole"] is False and mi.SIZE * 0.95 < mi.weight(got["text"]) <= mi.SIZE
    assert mi.weight(got) < CUT


def test_a_long_abstract_leaves_room_for_the_rest(tmp_path):
    """Ten of them fit in a list, and what is read with one is shorter."""
    long = "We add 10 µL. " * 500
    cards = [CARDS[1] | {"slug": f"card-{i}", "text": "Join two contigs. " * 20, "dois": [f"10.1/{i % 12}"]} for i in range(200)]
    mi.build(tmp_path / "x.sqlite", cards, [ARTICLES[1] | {"doi": f"10.1/{i}", "abstract": long, "license": "CC-BY-4.0", "authors": [f"Maria Magdalena Example-Sample {n}" for n in range(300)]} for i in range(12)])
    index = mi.Methods(tmp_path / "x.sqlite")
    listed = index.find("contigs overlap")
    assert len(listed) == 10 and mi.weight(listed) < CUT - 1_000 and listed[0]["abstract"].endswith("[...]")
    read = index.read("10.1/0", "contigs", size=20_000)
    assert read["abstract"] == long and read["cards"] and mi.weight(read) < 20_000 + 1_500
    full = index.read("10.1/1", "contigs", size=11_000)
    assert mi.weight(full) < 11_000 + 1_500


def test_cards_are_counted_with_all_that_the_reply_writes_for_them(tmp_path):
    cards = [CARDS[1] | {"slug": f"a-rather-long-name-for-a-card-{i}", "text": "Join two."} for i in range(900)]
    mi.build(tmp_path / "x.sqlite", cards, [ARTICLES[1]])
    assert mi.SIZE * 0.95 < mi.weight(mi.Methods(tmp_path / "x.sqlite").read("10.1/closed", "contigs")) < CUT


def test_the_next_part_follows_the_first_one_even_when_the_need_is_reworded(index):
    """Parts depend on the need: with another need, part 2 would repeat passages and lose others."""
    texts = [index.read("10.1/open", need, part, size=150)["text"] for part, need in ((1, "correlation"), (2, "frozen samples"), (3, "correlation of peaks"))]
    assert all(sum(s in t for t in texts) == 1 for s in ("Spectra shift", "exceeds 0.8", "frozen"))
    again = index.read("10.1/open", "frozen samples", 1, size=150)["text"]
    assert "frozen" in again and "exceeds 0.8" not in again


def test_two_readings_of_one_article_at_once_lose_nothing(index):
    """Agents that share a server can read the same article for two needs, each one part after the other and in its own words."""
    asked = [("which correlation fills a peak", "a peak filled by correlation"), ("how the samples were frozen", "frozen samples")]
    texts = [[index.read("10.1/open", first, 1, size=150)["text"]] for first, _ in asked]
    for part in (2, 3):
        for got, (first, reworded) in zip(texts, asked):
            answer = index.read("10.1/open", reworded, part, size=150)
            got.append(answer["text"])
            assert repr(first) in answer["note"]
    assert texts[0][0] != texts[1][0]
    assert all(sum(s in t for t in got) == 1 for got in texts for s in ("Spectra shift", "exceeds 0.8", "frozen"))


def test_two_readings_of_the_cards_of_one_article_at_once_lose_nothing(tmp_path):
    index, needs = closed_article(tmp_path), ("telomeres and scaffolds", "the reads")
    seen = [[c["slug"] for n in parts for c in n] for parts in zip(*([index.read("10.1/closed", need, n, 600)["cards"] for need in needs] for n in range(1, 9)))]
    assert seen[0] != seen[1] and sorted(seen[0]) == sorted(seen[1]) == [f"card-{i:02}" for i in range(14)]


def test_the_needs_that_the_server_remembers_are_few(index):
    for i in range(50):
        index.read("10.1/open", f"need {i}", 1, size=150)
    assert [len(needs) for needs in index.needs.values()] == [mi.READINGS]


def test_the_note_comes_before_what_a_shell_can_cut(index):
    for doi, last in (("10.1/open", "text"), ("10.1/closed", "cards")):
        keys = list(index.read(doi))
        assert keys.index("note") < keys.index(last) == len(keys) - 1


def test_the_points_do_not_depend_on_the_process():
    """A set of words has another order in each process, and a sum of decimals depends on its order."""
    code = "from asb_skill_collections.methods_index import scores; print(scores(' '.join(f'w{i:03}' for i in range(60)), [' '.join(f'w{i:03}' for i in range(0, 60, k)) for k in (1, 2, 3)]))"
    said = {subprocess.run([sys.executable, "-c", code], env=os.environ | {"PYTHONHASHSEED": str(seed)}, capture_output=True, text=True, check=True).stdout for seed in range(4)}
    assert len(said) == 1


def test_an_article_without_text_gives_its_cards_and_an_unknown_one_sends_back_to_the_list(index):
    got = index.read("10.1/closed")
    assert got["text"] is None and got["cards"] == [{"collection": "genomics", "slug": "join-contigs", "text": "Join two contigs above 40 bases."}]
    assert got["abstract"] is None and index.read("10.1/unknown")["found"] is False


@pytest.mark.parametrize("free, whole, abstract, said, unsaid", [
    (True, True, None, ["https://doi.org/10.1/closed", "abstract is not here", "can miss a value"], ["software pages"]),
    (False, True, "We join.", ["can miss a value"], ["free copy", "abstract is not here"]),
    (False, False, None, ["may have been written without the whole article", "software pages"], ["free copy", "can miss a value"])])
def test_the_note_says_what_the_cards_are_worth_and_where_to_read_the_article(tmp_path, free, whole, abstract, said, unsaid):
    mi.build(tmp_path / "x.sqlite", [CARDS[1]], [ARTICLES[1] | {"free": free, "whole": whole, "abstract": abstract, "license": "CC-BY-4.0"}])
    note = mi.Methods(tmp_path / "x.sqlite").read("10.1/closed")["note"]
    assert all(s in note for s in said) and not any(s in note for s in unsaid)


def test_a_card_shared_with_an_article_that_can_be_read_is_still_given(tmp_path):
    mi.build(tmp_path / "x.sqlite", [CARDS[1] | {"dois": ["10.1/open", "10.1/closed"]}], ARTICLES)
    assert mi.Methods(tmp_path / "x.sqlite").read("10.1/closed")["cards"][0]["text"] == "Join two contigs above 40 bases."


def test_the_page_of_an_article_without_text_comes_in_place_of_its_cards(tmp_path):
    mi.build(tmp_path / "x.sqlite", CARDS, [ARTICLES[0], ARTICLES[1] | {"page": "## 1. Join\n\n- Join two contigs above 40 bases."}, ARTICLES[2]])
    index = mi.Methods(tmp_path / "x.sqlite")
    got = index.read("10.1/closed", "contigs")
    assert got["text"] is None and got["page"] == "# Assembly of contigs\n\n## 1. Join\n\n- Join two contigs above 40 bases." and "cards" not in got
    assert all(s in got["note"] for s in ("https://doi.org/10.1/closed", "abstract is not here", "in our own words", "can be missing"))
    assert "page" not in index.read("10.1/open")


def closed_article(tmp_path):
    said = ["contigs", "scaffolds", *["reads"] * 12, "telomeres"]
    cards = [{"collection": "genomics", "slug": f"card-{i:02}", "description": f"Use when {w}.", "head": w, "page": w, "text": f"{w} " * (400 if i == 14 else 4), "dois": ["10.1/closed"]} for i, w in enumerate(said)]
    mi.build(tmp_path / "x.sqlite", cards, [ARTICLES[1] | {"abstract": "We join contigs.", "license": "CC-BY-4.0"}])
    return mi.Methods(tmp_path / "x.sqlite")


def test_all_the_cards_of_an_article_without_text_come_with_the_closest_to_the_need_first(tmp_path):
    got = closed_article(tmp_path).read("10.1/closed", "telomeres and scaffolds")
    assert [c["slug"] for c in got["cards"]][:3] == ["card-01", "card-14", "card-00"] and len(got["cards"]) == 15
    assert got["abstract"] == "We join contigs." and "part 1" not in got["note"]


def test_the_cards_of_an_article_come_in_parts_too(tmp_path):
    index, size = closed_article(tmp_path), 600
    got = index.read("10.1/closed", "telomeres and scaffolds", size=size)
    assert [c["slug"] for c in got["cards"]][:2] == ["card-01", "card-00"] and mi.weight(got["cards"]) <= size
    assert f"{len(got['cards'])} of 15 cards" in got["note"] and "Too long to be given: 1 cards" in got["note"]
    parts = [index.read("10.1/closed", "telomeres and scaffolds", n, size)["cards"] for n in range(1, 9)]
    assert sorted(c["slug"] for p in parts for c in p) == [f"card-{i:02}" for i in range(14)]
    nothing = index.read("10.1/closed", size=3)
    assert nothing["cards"] == [] and "0 parts" in nothing["note"]


def test_the_whole_page_of_a_card_orders_it_not_only_its_head(tmp_path):
    cards = [CARDS[1] | {"slug": s, "head": "Contigs", "page": page} for s, page in (("first", "contigs"), ("second", "contigs with telomeres"))]
    mi.build(tmp_path / "x.sqlite", cards, [ARTICLES[1]])
    assert [c["slug"] for c in mi.Methods(tmp_path / "x.sqlite").read("10.1/closed", "telomeres")["cards"]] == ["second", "first"]


def test_the_index_keeps_no_card_text_for_an_article_that_can_be_read(index):
    kept = dict(index.db.execute("select slug, text from card"))
    assert kept == {"fill-peaks": None, "join-contigs": "Join two contigs above 40 bases.", "shared-step": None}


def test_the_head_of_a_card_counts_beside_its_page(tmp_path):
    """Both pages say the word once; one card also has it in its head."""
    cards = [CARDS[1] | {"slug": s, "head": h, "page": "Trim the reads.", "dois": [d]} for s, h, d in (("a", "reads", "10.1/a"), ("b", "trim", "10.1/b"))]
    mi.build(tmp_path / "x.sqlite", cards, [ARTICLES[1] | {"doi": d} for d in ("10.1/a", "10.1/b")])
    assert [m["doi"] for m in mi.Methods(tmp_path / "x.sqlite").find("trim")] == ["10.1/b", "10.1/a"]


def test_an_article_without_text_is_not_ranked_below_one_that_only_has_a_text(tmp_path):
    """Its card counts for the text that is missing."""
    articles = [ARTICLES[0] | {"doi": "10.1/text", "passages": [("Methods", "Contigs overlap.")]}, ARTICLES[1], ARTICLES[2]]
    mi.build(tmp_path / "x.sqlite", [CARDS[1], CARDS[2] | {"dois": ["10.1/other"]}], articles)
    assert [m["doi"] for m in mi.Methods(tmp_path / "x.sqlite").find("contigs overlap")] == ["10.1/closed", "10.1/text"]


def test_the_example_of_the_documentation_builds_an_index(tmp_path, monkeypatch):
    page = (Path(__file__).resolve().parents[1] / "docs/methods-index.md").read_text(encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    exec(page.split("```python\n")[1].split("```")[0], {})
    assert "exceeds 0.8" in mi.Methods("methods.sqlite").read("10.1234/open")["text"]


@pytest.mark.parametrize("need", ["", "??", "zzzzzz", 'a "b" OR (c) *'])
def test_a_need_without_a_known_word_finds_nothing(index, need):
    assert index.find(need) == []


@pytest.mark.parametrize("text, found", [
    ("LC-MS/MS of k-mers", ["kmers", "lcms", "mers", "msms"]), ("GC\u2013MS", ["gcms"]), ("m/z 200.5", ["200", "mz"]), ("Hi-C, HiC", ["hic", "hic"]),
    ("t-SNE", ["sne", "tsne"]), ("RNA-seq", ["rna", "seq"]), ("10-20 of 5", [])])
def test_a_short_part_counts_with_its_neighbour(text, found):
    assert sorted(mi.words(text)) == found


def test_gas_and_liquid_chromatography_are_two_needs(tmp_path):
    def article(name):
        return WRITTEN | {"doi": f"10.1/{name}", "title": name, "license": "CC-BY-4.0", "abstract": None, "passages": [("Methods", f"Peaks of {name} data are aligned.")]}

    cards = [{"collection": "metabolomics", "slug": n, "description": "", "head": "", "page": "", "text": "", "dois": [f"10.1/{n}"]} for n in ("gc-ms", "lc-ms", "ce-ms")]
    mi.build(tmp_path / "x.sqlite", cards, [article(n) for n in ("gc-ms", "lc-ms", "ce-ms")])
    index = mi.Methods(tmp_path / "x.sqlite")
    assert [index.find(f"align the peaks of my {n} data")[0]["doi"] for n in ("GC-MS", "LC-MS", "CE\u2011MS")] == ["10.1/gc-ms", "10.1/lc-ms", "10.1/ce-ms"]


def test_a_better_article_on_both_sides_comes_first(tmp_path):
    """An article whose text does not match ranks after every text that does, however few cards match."""
    articles = [WRITTEN | {"doi": f"10.1/{i:02}", "title": "", "license": "CC-BY-4.0", "abstract": None, "passages": [("Methods", "peaks " * (20 - i) + "other " * i)]} for i in range(20)] + [WRITTEN | {"doi": "10.1/no", "title": "", "license": "CC-BY-4.0", "abstract": None, "passages": [("Methods", "nothing")]}]
    cards = [{"collection": "metabolomics", "slug": d, "description": "", "head": "", "page": page, "text": "", "dois": [f"10.1/{d}"]} for d, page in (("15", "peaks peaks"), ("no", "peaks and other things"))]
    mi.build(tmp_path / "x.sqlite", cards, articles)
    order = [m["doi"] for m in mi.Methods(tmp_path / "x.sqlite").find("peaks", 30)]
    assert order.index("10.1/15") < order.index("10.1/no")


def test_a_capital_letter_in_a_doi_does_not_lose_the_article(tmp_path):
    mi.build(tmp_path / "x.sqlite", [CARDS[1] | {"dois": ["10.1/CloseD"]}], [ARTICLES[1] | {"doi": "10.1/Closed"}])
    index = mi.Methods(tmp_path / "x.sqlite")
    assert index.read(index.find("contigs")[0]["doi"])["found"] is True


def test_an_index_that_took_the_name_meanwhile_is_kept(tmp_path, monkeypatch):
    path, fill = tmp_path / "x.sqlite", mi._fill

    def slow(part, *rest):
        path.write_text("the other build")
        return fill(part, *rest)

    monkeypatch.setattr(mi, "_fill", slow)
    with pytest.raises(FileExistsError):
        mi.build(path, CARDS, ARTICLES)
    assert path.read_text() == "the other build" and [p.name for p in tmp_path.iterdir()] == ["x.sqlite"]


def test_the_index_is_never_written_over_or_changed_by_a_reader(index, tmp_path):
    with pytest.raises(FileExistsError):
        mi.build(tmp_path / "x.sqlite", CARDS, ARTICLES)
    with pytest.raises(sqlite3.OperationalError):
        index.db.execute("delete from card")


@pytest.mark.parametrize("cards, articles, said", [([CARDS[0] | {"dois": []}], ARTICLES, "fill-peaks"), (CARDS, [ARTICLES[0] | {"license": None}], "10.1/open"), (CARDS, [ARTICLES[1] | {"abstract": "We join."}], "10.1/closed"), ([CARDS[1] | {"text": None}], ARTICLES, "join-contigs"), (CARDS, [ARTICLES[0] | {"page": "## 1. Fill"}], "10.1/open"),
    (CARDS, [ARTICLES[0] | {"license": "CC-BY-NC-ND-4.0"}], "10.1/open"), (CARDS, [ARTICLES[0] | {"license": "All rights reserved"}], "10.1/open"), (CARDS, [ARTICLES[1] | {"page": "Join. " * 9_000}], "10.1/closed"), (CARDS, ARTICLES[:1], "join-contigs"),
    (CARDS, [ARTICLES[0] | {"authors": []}], "without its authors: 10.1/open"), (CARDS, [ARTICLES[1] | {"abstract": "We join.", "license": "CC-BY-4.0", "authors": None}], "without its authors: 10.1/closed"),
    *[(CARDS, [ARTICLES[0] | {"authors": a}], "10.1/open") for a in ("Ada Example", [""], [" "], [None], ["A; B"])],
    (CARDS, [ARTICLES[0] | {"license": "CC0"}], "10.1/open has 'CC0', not CC0-1.0"), (CARDS, [*ARTICLES, ARTICLES[0] | {"doi": "https://doi.org/10.1/OPEN"}], "twice: 10.1/open"),
    (CARDS, [ARTICLES[0] | {"passages": [("Methods", "word " * 5_000)]}], "10.1/open"), ([CARDS[1] | {"text": "Join two contigs. " * 2_000}], ARTICLES, "join-contigs"),
    ([CARDS[1] | {"text": "## When to use\n\nJoin.\n\n## Evidence\n\n- We join contigs."}], ARTICLES, "join-contigs")])
def test_a_refused_build_leaves_no_index_and_can_be_done_again(tmp_path, cards, articles, said):
    """Refused: a card without its article or with nothing to show, a text or an abstract without an open license, a page that has no use or no room."""
    with pytest.raises(ValueError, match=said):
        mi.build(tmp_path / "y.sqlite", cards, articles)
    assert not list(tmp_path.iterdir())
    assert mi.build(tmp_path / "y.sqlite", CARDS, ARTICLES)["cards"] == 3


@pytest.mark.parametrize("name", ["a?b.sqlite", "a#b.sqlite", "a%20b.sqlite", "é b.sqlite"])
def test_any_file_name_opens_the_right_file_for_reading_only(tmp_path, name):
    mi.build(tmp_path / name, CARDS, ARTICLES)
    index = mi.Methods(tmp_path / name)
    assert index.find("frozen") and [p.name for p in tmp_path.iterdir()] == [name]
    with pytest.raises(sqlite3.OperationalError):
        index.db.execute("create table t (x)")


@pytest.mark.parametrize("content", [b"", b"not an index " * 100])
def test_a_file_that_is_not_an_index_fails_when_it_is_opened(tmp_path, content):
    (tmp_path / "bad.sqlite").write_bytes(content)
    with pytest.raises(sqlite3.DatabaseError):
        mi.Methods(tmp_path / "bad.sqlite")


def test_only_the_first_words_of_an_endless_need_are_searched(index):
    many = " ".join(f"w{i:05}" for i in range(mi.ASKED))
    assert index.find(f"{many} frozen") == [] and index.find(f"frozen {many}")


@pytest.fixture
def server(monkeypatch):
    pytest.importorskip("mcp", reason="the MCP server needs the 'mcp' extra")
    from asb_skill_collections import asb_mcp_server

    monkeypatch.delenv(asb_mcp_server.METHODS_INDEX_ENV, raising=False)
    yield asb_mcp_server
    monkeypatch.undo()
    importlib.reload(asb_mcp_server)


def started(server, monkeypatch, path):
    """The server as it starts with this value of its variable."""
    monkeypatch.setenv(server.METHODS_INDEX_ENV, str(path))
    return importlib.reload(server)


def mi_built(path):
    mi.build(path, CARDS, ARTICLES)
    return path


def tools(server):
    return {t.name for t in asyncio.run(server.mcp.list_tools())}


def test_without_an_index_the_server_is_as_before(server, monkeypatch, tmp_path, capsys):
    before = {"list_collections", "search_skills", "search_workflows", "search_tools", "get_skill", "get_workflow"}
    closed = tmp_path / "closed"
    closed.mkdir(mode=0)
    older(mi_built(tmp_path / "older.sqlite"))
    (tmp_path / "text.sqlite").write_text("not an index " * 100)
    paths = [tmp_path / "nowhere.sqlite", closed / "x.sqlite", tmp_path, tmp_path / "older.sqlite", tmp_path / "text.sqlite", "~no-such-user/x.sqlite", "x" * 300]
    for value, warned in [("", False), *((p, True) for p in paths)]:
        now = started(server, monkeypatch, value)
        assert tools(now) == before and now.mcp.instructions is None
        assert ("find_methods and read_method are off" in capsys.readouterr().err) is warned


def test_an_agent_gets_the_two_tools_their_rule_and_replies_that_no_shell_cuts(server, monkeypatch, tmp_path):
    passages = [("Methods", f"Step w{i:03}: add {i} µL at −20 °C.\n" * 20) for i in range(400)]
    mi.build(tmp_path / "x.sqlite", CARDS, [ARTICLES[0] | {"passages": passages}, *ARTICLES[1:]])
    now = started(server, monkeypatch, tmp_path / "x.sqlite")
    assert {"find_methods", "read_method", "search_skills"} <= tools(now) and now.mcp.instructions == now.METHODS_RULE

    def called(name, **asked):
        got = asyncio.run(now.mcp.call_tool(name, asked))
        return (got[0] if isinstance(got, tuple) else got)[0].text

    assert json.loads(called("find_methods", need="missing peaks of aligned spectra"))["methods"][0]["doi"] == "10.1/open"
    first, second, other = (called("read_method", doi="10.1/open", need=n, part=p) for n, p in (("step w007", 1), ("step w007", 2), ("step w399", 1)))
    assert all(40_000 < len(t.encode()) < CUT for t in (first, second, other))
    assert "Step w007:" in first and "Step w007:" not in second and "Step w399:" in other and "Step w399:" not in first


def test_the_server_proposes_methods_then_gives_the_article_chosen(server, index, tmp_path, monkeypatch):
    monkeypatch.setenv(server.METHODS_INDEX_ENV, str(tmp_path / "x.sqlite"))
    listed = server.find_methods("missing peaks of aligned spectra")
    first = listed["methods"][0]
    assert listed["note"] == mi.NONE_FITS and list(listed).index("note") < list(listed).index("methods")
    assert "exceeds 0.8" in server.read_method(first["doi"])["text"]
    assert "above 40 bases" in server.read_method("10.1/closed")["cards"][0]["text"]
    nothing = server.find_methods("??")
    assert "English" in nothing["note"] and nothing["domains"] == ["genomics", "metabolomics"]


@pytest.mark.parametrize("doi, size", [("10.1/open", mi.SIZE), ("10.1/open", 180), ("10.1/closed", mi.SIZE)], ids=["whole text", "passages", "cards"])
def test_every_article_comes_with_the_reminder_to_refuse_one_that_does_not_fit(index, doi, size):
    got = index.read(doi, "peaks", size=size)
    assert got["found"] and got["note"].startswith(mi.FIT)
    assert list(got).index("note") < list(got).index("text")


def cut(path):
    path.write_bytes(path.read_bytes()[: path.stat().st_size // 2])


def older(path):
    db = sqlite3.connect(path)
    db.execute("pragma user_version = 0")
    db.commit()
    db.close()


@pytest.mark.parametrize("damage", [os.unlink, lambda path: path.write_bytes(b""), lambda path: path.write_bytes(b"not an index " * 100), cut, older], ids=["missing", "empty", "not an index", "cut", "older"])
def test_the_server_says_when_its_index_cannot_be_read_and_takes_the_next_one(server, tmp_path, monkeypatch, damage):
    path, good = tmp_path / "served.sqlite", tmp_path / "good.sqlite"
    for name in (path, good):
        mi.build(name, CARDS, ARTICLES)
    damage(path)
    monkeypatch.setenv(server.METHODS_INDEX_ENV, str(path))
    for answer in (server.find_methods("missing peaks"), server.read_method("10.1/closed")):
        assert server.METHODS_INDEX_ENV in answer["note"] and "search_skills" in answer["note"]
    good.replace(path)
    assert server.find_methods("missing peaks")["methods"][0]["doi"] == "10.1/open"


def test_a_new_index_at_the_same_place_is_opened(server, tmp_path, monkeypatch):
    path = tmp_path / "served.sqlite"
    monkeypatch.setenv(server.METHODS_INDEX_ENV, str(path))
    mi.build(path, CARDS, ARTICLES)
    assert server.find_methods("contigs overlap")["methods"][0]["title"] == "Assembly of contigs"
    path.unlink()
    assert "note" in server.find_methods("contigs overlap")
    mi.build(path, CARDS, [ARTICLES[0], ARTICLES[1] | {"title": "New title"}, ARTICLES[2]])
    assert server.find_methods("contigs overlap")["methods"][0]["title"] == "New title"
