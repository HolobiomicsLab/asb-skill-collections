"""Find the published methods that fit a need, then read the article of the one chosen. No model, no network.

A skill card says what a method is for, the text of its article says how it works. One SQLite file holds both: the words of
every card, and the passages of the articles whose license lets their text be repeated. For the others it holds a page that
says the method in our own words, when there is one, and the cards themselves. `build` writes the file, `Methods` reads it.
See docs/methods-index.md.
"""
from __future__ import annotations

import json
import math
import re
import sqlite3
from collections import Counter
from collections.abc import Iterable
from pathlib import Path

VERSION = 2        # of the file: one built for another version is refused
SIZE = 46_000      # bytes of text given at once: some agent shells cut a tool's reply at 51,200 bytes, whatever it holds
LONGEST = SIZE // 2  # bytes of one passage or one card: a longer one would leave no room for others
ABSTRACT = 4_000   # bytes of an abstract in a list, so that ten of them fit in one reply
CANDIDATES = 10    # methods proposed for a need
NAMED = 10         # authors named in a reply, in CREDIT bytes at most with the journal; the file has them all
CREDIT = 600
FUSED = 60         # usual constant when two rankings become one
ASKED = 200        # distinct words of a need that are searched, the first ones; the time grows with their number
READINGS = 8       # readings of one article that can go on at once, the last ones
K1, B = 1.5, 0.75  # BM25 constants inside one article; FTS5 applies its own elsewhere
GAP = "[...]"

FIT = (
    "First check that this article describes the method that the task calls for. If it does not, say so, then read another "
    "one or give no value: a value computed with another method is worse than none."
)
NONE_FITS = (
    "If none of these is the method that the task calls for, search once or twice with other terms. If there is still none, "
    "say so and give no value: one computed from memory or with another method is worse than none."
)
EXTRACTED = "The text was extracted automatically and cut into passages, without its figures: it can contain errors, and a formula can be missing."
OPEN = re.compile(r"CC0-1\.0|CC-BY-\d\.\d")  # licenses under which this file repeats the text of an article
QUOTES = re.compile(r"^## Evidence", re.MULTILINE)  # section of a skill card that quotes its article

SCHEMA = f"""
pragma user_version = {VERSION};
create table article (id integer primary key, doi text unique, title text, license text, authors text, journal text, year integer, abstract text, free integer, whole integer, page text);
create table card (id integer primary key, collection text, slug text, description text, text text);
create table holds (card integer, article integer);
create index holds_article on holds (article);
create table passage (id integer primary key, article integer, heading text, text text);
create index passage_article on passage (article);
create virtual table head_words using fts5(words, content='', tokenize='ascii');
create virtual table page_words using fts5(words, content='', tokenize='ascii');
create virtual table passage_words using fts5(words, content='', tokenize='ascii');
"""

DASH = "[-/\u2010-\u2015\u2212]"
RUN = re.compile(f"[a-z0-9]+(?:{DASH}[a-z0-9]+)*")


def words(text: str) -> list[str]:
    """Lower-case words of three characters or more, cut to six so that the endings of long words do not matter. Letters from a to z and digits only.

    A part of one or two characters counts with its neighbour: GC-MS, Hi-C, t-SNE and m/z are words, and LC-MS is another one.
    """
    out = []
    for run in RUN.findall(text.lower()):
        parts = re.split(DASH, run)
        out += [w[:6] for w in parts if len(w) > 2]
        out += [(a + b)[:6] for a, b in zip(parts, parts[1:]) if min(len(a), len(b)) < 3 and not (a + b).isdigit()]
    return out


def loose(text: str) -> str:
    """The words of a text as the search needs them, in alphabetical order, so that the file does not hold the sentence itself."""
    return " ".join(sorted(words(text)))


def first_words(need: str) -> list[str]:
    """The distinct words of a need that are searched, in one order for every process."""
    return sorted(list(dict.fromkeys(words(need)))[:ASKED])


def bare(doi: str) -> str:
    """A DOI without its address, in lower case."""
    return re.sub(r"^(https?://(dx\.)?doi\.org/|doi:\s*)", "", doi.strip().lower())


def weight(value: object) -> int:
    """Bytes of a value as a JSON reply writes it."""
    return len(json.dumps(value, ensure_ascii=False, indent=2).encode())


def build(path: str | Path, cards: Iterable[dict], articles: Iterable[dict]) -> dict[str, int]:
    """Write the index. A card gives collection, slug, description, head, page, text and dois; an article doi, title, license, authors, journal, year,
    abstract and passages.

    `head` and `page` are the words that find a card, `text` is what a reader gets of it when an article of the card has no passage:
    the card without its section of quotes. Passages are (heading, text) pairs in the order of the article; with `head` and `page`,
    they are all that is searched. Only an article under an open license, with its list of authors, has passages or an abstract.
    The others say whether a `free` copy is on record, and whether their cards were written with the `whole` article at hand. They
    can have a `page`, their method in our own words, once the caller has checked that it may be shown.
    The file takes its name once it is complete, and never replaces another one.
    """
    path = Path(path)
    part = path.with_name(path.name + ".part")
    for file in (path, part):
        if file.exists():
            raise FileExistsError(file)
    try:
        counts = _fill(part, cards, articles)
        if path.exists():  # written meanwhile by another build
            raise FileExistsError(path)
        part.rename(path)
    finally:
        part.unlink(missing_ok=True)
    return counts


def _checked(article: dict) -> tuple[dict, list[tuple[str, str]]]:
    """An article as the file keeps it and its passages, or an error that names it."""
    doi, license, abstract, page = bare(article["doi"]), article.get("license"), article.get("abstract"), article.get("page")
    passages = [(heading, text) for heading, text in article.get("passages") or () if text.strip()]
    if (passages or abstract) and not OPEN.fullmatch(license or ""):
        raise ValueError(f"text without an open license: {doi} has {license!r}, not CC0-1.0 or CC-BY-4.0")
    authors = article.get("authors") or []
    authors = [None] if isinstance(authors, str) else list(authors)
    if not all(isinstance(n, str) and n.strip() and ";" not in n for n in authors):
        raise ValueError(f"authors that are not a list of names without a semicolon: {doi}")
    if (passages or abstract) and not authors:
        raise ValueError(f"text without its authors: {doi}")
    if any(weight(text) > LONGEST for _, text in passages):
        raise ValueError(f"a passage of more than {LONGEST} bytes: {doi}")
    if page and passages:
        raise ValueError(f"a page and the text itself: {doi}")
    if page and weight(page) + weight(abstract) > SIZE:
        raise ValueError(f"a page longer than one reply: {doi}")
    kept = {"doi": doi, "title": article["title"], "license": license, "authors": "; ".join(authors) or None, "abstract": abstract, "page": page}
    return kept | {k: article.get(k) for k in ("journal", "year", "free", "whole")}, passages


def _fill(part: Path, cards: Iterable[dict], articles: Iterable[dict]) -> dict[str, int]:
    db = sqlite3.connect(part)
    try:
        db.executescript(SCHEMA)
        known, unread, counts = {}, set(), Counter()
        for article in articles:
            kept, passages = _checked(article)
            if kept["doi"] in known:
                raise ValueError(f"the same article twice: {kept['doi']}")
            known[kept["doi"]] = row = db.execute("insert into article (doi, title, license, authors, journal, year, abstract, free, whole, page) values (:doi, :title, :license, :authors, :journal, :year, :abstract, :free, :whole, :page)", kept).lastrowid
            if not passages:
                unread.add(kept["doi"])
            for heading, text in passages:
                passage = db.execute("insert into passage (article, heading, text) values (?, ?, ?)", (row, heading, text)).lastrowid
                db.execute("insert into passage_words (rowid, words) values (?, ?)", (passage, loose(text)))
            counts.update(articles=1, passages=len(passages))
        for c in cards:
            name, dois = f"{c['collection']}/{c['slug']}", [bare(d) for d in c["dois"]]
            if not dois or not known.keys() >= set(dois):
                raise ValueError(f"a card without its article: {name}")
            shown = bool(unread.intersection(dois))
            if shown and not c["text"]:
                raise ValueError(f"nothing to show for {name}")
            if shown and (QUOTES.search(c["text"]) or weight(c["text"]) > LONGEST):
                raise ValueError(f"a card with the quotes of its article, or of more than {LONGEST} bytes: {name}")
            row = db.execute("insert into card (collection, slug, description, text) values (?, ?, ?, ?)", (c["collection"], c["slug"], c["description"], c["text"] if shown else None)).lastrowid
            db.executemany("insert into holds values (?, ?)", [(row, known[d]) for d in dois])
            db.execute("insert into head_words (rowid, words) values (?, ?)", (row, loose(c["head"])))
            db.execute("insert into page_words (rowid, words) values (?, ?)", (row, loose(c["page"])))
            counts["cards"] += 1
        db.commit()
    finally:
        db.close()
    return dict(counts)


def scores(question: str, texts: list[str]) -> list[float]:
    """BM25 of a few texts, the rarity of a word being counted among them."""
    held = [Counter(words(t)) for t in texts]
    mean = sum(h.total() for h in held) / max(1, len(held)) or 1
    out = [0.0] * len(texts)
    for w in first_words(question):
        with_it = sum(w in h for h in held)
        rarity = math.log(1 + (len(held) - with_it + 0.5) / (with_it + 0.5))
        for i, h in enumerate(held):
            if n := h[w]:
                out[i] += rarity * n * (K1 + 1) / (n + K1 * (1 - B + B * h.total() / mean))
    return out


def portions(sizes: list[int], order: Iterable[int], room: int) -> list[list[int]]:
    """Numbers of the texts shared into portions of ``room`` bytes, the first ones of ``order`` first. One too long is in none."""
    out, left = [], list(order)
    while left:
        kept, free = [], room
        for i in left:
            if sizes[i] <= free:
                kept.append(i)
                free -= sizes[i]
        if not kept:
            break
        out.append(kept)
        left = [i for i in left if i not in kept]
    return out


def said(part: int, parts: list[list[int]], count: int, what: str, first: str | None) -> str:
    """Which part this is, the need of part 1 that all the parts follow, whether another one comes, and what none can hold."""
    note = [f"This is part {part} of {len(parts)}, {len(parts[part - 1])} of {count} {what}: the closest to your need come first."]
    if part > 1 and first is None:
        note.append("The need given with part 1 is not known here any more: unless this one is the same, some of the text is in no part. Read part 1 again.")
    elif part > 1:
        note.append(f"The parts follow the need given with part 1, which began with: {first[:100]!r}.")
    if part < len(parts):
        note.append(f"If a rule, a value or an exception that you need is missing here, read part {part + 1}.")
    if lost := count - sum(map(len, parts)):
        note.append(f"Too long to be given: {lost} {what}.")
    return " ".join(note)


def shortened(text: str, size: int) -> str:
    """The beginning of a text that weighs at most ``size`` bytes, with a mark when something is cut."""
    if weight(text) <= size:
        return text
    while weight(text) > size - len(GAP):
        text = text[: len(text) * 9 // 10]
    return text + GAP


def license_url(license: str | None) -> str | None:
    """Address of a Creative Commons license named as CC0-1.0 or CC-BY-NC-4.0."""
    if license == "CC0-1.0":
        return "https://creativecommons.org/publicdomain/zero/1.0/"
    named = re.fullmatch(r"CC-(BY[-A-Z]*)-(\d\.\d)", license or "")
    return f"https://creativecommons.org/licenses/{named[1].lower()}/{named[2]}/" if named else None


def source(authors: str | None, journal: str | None, year: int | None) -> str | None:
    """Who wrote an article, where and when, as far as it is known."""
    names = (authors or "").split("; ")
    who = ", ".join(names[:NAMED]) + " et al" * (len(names) > NAMED)
    return shortened(". ".join(x for x in (who, ", ".join(str(x) for x in (journal, year) if x)) if x), CREDIT) or None


def joined(passages: list[str], kept: list[int]) -> str:
    """The passages kept, with a mark wherever others are left out."""
    out, last = [], -1
    for i in [*kept, len(passages)]:
        out += [GAP] * (i > last + 1) + passages[i : i + 1]
        last = i
    return "\n\n".join(out)


class Methods:
    """Read side of the index."""

    def __init__(self, path: str | Path):
        self.db = sqlite3.connect(f"{Path(path).resolve().as_uri()}?mode=ro", uri=True, check_same_thread=False)
        found, = self.db.execute("pragma user_version").fetchone()
        if found != VERSION:
            raise sqlite3.DatabaseError(f"the file has version {found} and this server reads version {VERSION}")
        self.needs: dict[int, list[str]] = {}  # article -> the needs of its part 1, the last one first: several agents can read it at once
        self.domains = [d for d, in self.db.execute("select distinct collection from card order by collection")]
        self.owner = dict(self.db.execute("select id, article from passage"))
        self.with_text = set(self.owner.values())
        self.holders: dict[int, list[int]] = {}
        for card, article in self.db.execute("select card, article from holds order by article"):
            self.holders.setdefault(card, []).append(article)

    def _best(self, need: str, *tables: str) -> list[int]:
        """Rows from best to worst, their points added over the tables."""
        asked, points = " OR ".join(f'"{w}"' for w in first_words(need)), Counter()
        for table in tables if asked else ():
            for row, score in self.db.execute(f"select rowid, bm25({table}) from {table} where {table} match ?", (asked,)):
                points[row] -= score
        return sorted(points, key=lambda row: (-points[row], row))

    def _by_card(self, need: str) -> dict[int, tuple[int, int]]:
        """Article -> its rank and its best card. The articles of one card share its rank."""
        out: dict[int, tuple[int, int]] = {}
        for card in self._best(need, "head_words", "page_words"):
            rank = len(out) + 1
            for article in self.holders[card]:
                out.setdefault(article, (rank, card))
        return out

    def _by_text(self, need: str) -> dict[int, int]:
        """Article -> its rank by its best passage."""
        out: dict[int, int] = {}
        for passage in self._best(need, "passage_words"):
            out.setdefault(self.owner[passage], len(out) + 1)
        return out

    def find(self, need: str, limit: int = CANDIDATES) -> list[dict]:
        """Articles from the best fit to the worst, each with its abstract, or with the sentence of its best card when it has none.

        An article ranks by its best card and by its best passage, and both ranks count the same. One whose text is not here
        ranks by its card twice.
        """
        cards, texts = self._by_card(need), self._by_text(need)

        def points(article: int) -> float:
            by_card = cards[article][0] if article in cards else len(cards) + 1
            by_text = texts.get(article, len(texts) + 1) if article in self.with_text else by_card
            return 1 / (FUSED + by_card) + 1 / (FUSED + by_text)

        ranked = sorted(cards.keys() | texts.keys(), key=lambda a: (-points(a), a))[:limit]
        return [self._proposed(a, cards[a][1] if a in cards else None) for a in ranked]

    def _proposed(self, article: int, card: int | None) -> dict:
        """What helps to choose one article: its abstract, or the situation that its best card is written for."""
        abstract, = self.db.execute("select abstract from article where id = ?", (article,)).fetchone()
        out = self._credit(article) | {"text": article in self.with_text, "abstract": abstract and shortened(abstract, ABSTRACT), "use_when": None, "card": None}
        if card is not None:
            collection, slug, use_when = self.db.execute("select collection, slug, description from card where id = ?", (card,)).fetchone()
            out |= {"use_when": None if abstract else shortened(use_when, ABSTRACT), "card": {"collection": collection, "slug": slug}}
        return out

    def _credit(self, article: int) -> dict:
        """What an open license asks to say of an article: its title, its authors, its address and its license."""
        doi, title, license, *rest = self.db.execute("select doi, title, license, authors, journal, year from article where id = ?", (article,)).fetchone()
        return {"doi": doi, "title": title, "source": source(*rest), "license": license, "license_url": license_url(license)}

    def read(self, doi: str, need: str = "", part: int = 1, size: int = SIZE) -> dict:
        """The text of one article, whole when it fits in ``size`` bytes, otherwise in parts, the passages closest to the need first.

        An article whose text is not here gives its abstract, if any, then its page of method, or its cards, in parts too.
        Every part follows the need given with a part 1, the closest to its own words, so that nothing is repeated or lost between them.
        The note comes before the text: a shell that cuts a long reply keeps its beginning.
        """
        found = self.db.execute("select id, doi, title, abstract, free, whole, page from article where doi = ?", (bare(doi),)).fetchone()
        if not found:
            return {"found": False, "note": "No article with this DOI here: take one from the list of methods."}
        article, doi, title, abstract, free, whole, page = found
        if part == 1:
            self.needs[article] = [need, *(n for n in self.needs.get(article, []) if n != need)][:READINGS]
        need = self._followed(article, need)
        out = {"found": True} | self._credit(article)
        if article in self.with_text:
            return out | self._text(article, title, need, part, size)
        note = [FIT, "The text of this article is not in this index."]
        if free:
            note.append(f"A free copy is on record: read it if you can, at https://doi.org/{doi} or by its title. It says more than what is given here.")
        if not abstract:
            note.append("Its abstract is not here either: look it up.")
        if page:
            note.append("The page gives, in our own words, the choices of the article that decide a result, in the order of the method. A condition can be missing: check in the article what decides yours.")
            return out | {"note": " ".join(note), "text": None, "abstract": abstract, "page": f"# {title}\n\n{page}"}
        note.append(
            "The cards were written from the article but can miss a value, a condition or an exception: check there what decides the result."
            if whole
            else "The cards may have been written without the whole article, from its abstract and software pages: do not rely on them for a value or a rule."
        )
        cards, more = self._cards(article, need, part, size - weight(abstract))
        return out | {"note": " ".join(note + more), "text": None, "abstract": abstract, "cards": cards}

    def _followed(self, article: int, need: str) -> str:
        """The need of the reading that this part continues: the one that shares the most words with it, or the last one."""
        asked = set(words(need))
        return max(self.needs.get(article, [need]), key=lambda first: len(asked & set(words(first))))

    def _text(self, article: int, title: str, need: str, part: int, size: int) -> dict:
        """The whole text of an article, or one part of it."""
        shown = [f"[{heading or 'untitled'}]\n{text}" for heading, text in self.db.execute("select heading, text from passage where article = ? order by id", (article,))]
        head = f"# {title}\n\n"
        whole = head + "\n\n".join(shown)
        if weight(whole) <= size:
            return {"note": f"{FIT} {EXTRACTED}", "whole": True, "text": whole}
        points, once = scores(need, shown), {s: i for i, s in reversed(list(enumerate(shown)))}  # a repeated passage counts once
        around = len(GAP) + 2 * 4 - 2  # a passage can bring a mark and two blank lines, and is not quoted alone
        room = size - weight(head) - weight(GAP)
        parts = portions([weight(s) + around for s in shown], sorted(once.values(), key=lambda i: -points[i]), room)
        if not 1 <= part <= len(parts):
            return {"note": f"This article has {len(parts)} parts.", "whole": False, "text": None}
        note = f"{FIT} {said(part, parts, len(once), 'passages', need if article in self.needs else None)} {GAP} marks what is left out. {EXTRACTED}"
        return {"note": note, "whole": False, "text": head + joined(shown, sorted(parts[part - 1]))}

    def _cards(self, article: int, need: str, part: int, size: int) -> tuple[list[dict], list[str]]:
        """One part of the cards of an article, the closest to the need first, and what the note says of the others."""
        rows = self.db.execute("select id, collection, slug, text from card join holds on card = id where article = ? order by id", (article,))
        held = {row: {"collection": c, "slug": s, "text": t} for row, c, s, t in rows}
        order = [row for row in self._best(need, "head_words", "page_words") if row in held]
        cards = [held[row] for row in dict.fromkeys([*order, *held])]
        parts = portions([weight(c) + 30 for c in cards], range(len(cards)), size)  # thirty bytes for the spaces before its lines
        if not 1 <= part <= len(parts):
            return [], [f"Its cards come in {len(parts)} parts."]
        alone = len(parts) == 1 and len(parts[0]) == len(cards)
        return [cards[i] for i in parts[part - 1]], [] if alone else [said(part, parts, len(cards), "cards", need if article in self.needs else None)]
