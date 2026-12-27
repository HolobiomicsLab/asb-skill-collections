# Index of methods for `asb-mcp`

A skill card says what a method is for. The exact rule, threshold or formula is often only in the article. With an index of
methods, the server gives an agent two more tools:

| Tool | What it does |
|---|---|
| `find_methods(need)` | Proposes ten published methods for a whole task, found by the skill cards and by the text of the articles |
| `read_method(doi, need, part)` | Gives the article, word for word, when its text is in the index. Otherwise its method in our own words, or its cards |

It also gives the agent one general rule: take the values of a method from the tools, never from memory, and give none when the
method is not found. Without an index the server has neither the tools nor the rule.

**No index is published yet.** It holds the full text of open-access articles, so each license has to be checked first.

## Turn it on

In a checkout of this repository, run `pip install -e ".[mcp]"`. Then start the server with the checkout of a domain repository,
for example `asb-skills-metabolomics`, and with your index:

```bash
ASB_COLLECTIONS_ROOT=/path/to/asb-skills-metabolomics ASB_METHODS_INDEX=/path/to/methods.sqlite asb-mcp
```

If the file cannot be read when the server starts, or was built for another version, it says why on stderr and works without it. The rule reaches the agent with
version 1.3 or later of the `mcp` package.

## Build one

`methods_index.build(path, cards, articles)` writes one SQLite file. It needs no model and no network.

```python
from asb_skill_collections import methods_index

articles = [
    {
        "doi": "10.1234/open", "title": "Peak filling by shifted alignment", "license": "CC-BY-4.0",
        "authors": ["Ada Example", "Alan Sample"], "journal": "Journal of Examples", "year": 2026,
        "abstract": "We fill missing peaks.",
        "passages": [("Abstract", "We fill missing peaks."), ("Methods", "A missing peak is filled when its correlation exceeds 0.8.")],
    },
    {"doi": "10.1234/closed", "title": "Correction of batch effects"},
]
cards = [
    {
        "collection": "metabolomics", "slug": "fill-missing-peaks", "dois": ["10.1234/open"],
        "description": "Use when aligned spectra have missing peaks.",
        "head": "fill missing peaks xcms", "page": "Use when aligned spectra have missing peaks. Align, then fill.", "text": "Align, then fill.",
    },
    {
        "collection": "metabolomics", "slug": "correct-batch-effects", "dois": ["10.1234/closed"],
        "description": "Use when batches differ.",
        "head": "correct batch effects", "page": "Use when batches differ. Fit the drift on the controls.", "text": "Fit the drift on the controls.",
    },
]
methods_index.build("methods.sqlite", cards, articles)
```

**Cards** come from a released collection, in the checkout of its domain repository. This gives those of metabolomics, and an
index that already works, with the cards in place of the articles:

```python
import json
import re
from pathlib import Path

import yaml

from asb_skill_collections import methods_index

root = Path("asb-skills-metabolomics/collections/metabolomics/v3")
articles = [{"doi": p["doi"], "title": p["title"]} for p in yaml.safe_load((root / "corpus.yaml").read_text())["papers"]]
cards = []
for skill in json.loads((root / "skills_index.json").read_text()):
    body = (root / "leaves" / skill["slug"] / "SKILL.md").read_text().split("\n---\n", 1)[1]
    body = re.sub(r"^## Evidence\n.*?(?=^## |\Z)", "", body, flags=re.MULTILINE | re.DOTALL)
    head = " ".join([skill["slug"].replace("-", " "), skill["description"], *skill["tools"]])
    cards.append({"collection": "metabolomics", "slug": skill["slug"], "dois": skill["dois"], "description": skill["description"],
                  "head": head, "page": f"{head} {body}", "text": body})
methods_index.build("metabolomics.sqlite", cards, articles)
```

- `text` is shown for an article whose text is not in the index. Leave out the section `## Evidence`, which quotes the article:
  `build` refuses it.
- `head`, `page` and the passages are all that is searched. `description`, `title` and `abstract` are not, so repeat them there.
  For the search, the file keeps the words of a card in alphabetical order, not its sentences.

**Articles** need every DOI that a card names. `corpus.yaml` of a collection has their titles and the licenses on record.

| Field | Content |
|---|---|
| `license` | `passages` and `abstract` are accepted under `CC0-1.0` or `CC-BY-4.0` (or an earlier CC-BY, as `CC-BY-3.0`) only. Check it on the publisher's page: a repository copy can have another one |
| `authors`, `journal`, `year` | Every reply that repeats a text names the first ten authors, with the DOI and the address of the license, as CC-BY asks. `build` refuses a text without its authors |
| `passages` | `(heading, text)` pairs in the order of the article, without its references. Keep them short, 900 characters at most: a long article is given by its closest passages |
| `free`, `whole` | For an article without passages: a free copy is on record, its cards were written with the whole article at hand |
| `page` | For an article without passages: its method in your own words, once you have checked that it may be shown |

A build that is killed can leave a file that ends in `.part`: delete it before the next one.

## Limits

- Some agent shells cut a tool's reply at 51,200 bytes. A reply stays under it, and a long article comes in parts.
- A need is searched in English, by its letters from a to z and its digits. Write "alpha", not "α", and "naive", not "naïve".
  Singular and plural of a short word are two words: "peak", "peaks".
- One search takes 0.7 s in an unpublished index of the ten collections, with 36,000 cards and 69,000 passages.
- The server remembers the last eight needs given with part 1 of an article, for all the agents that share its connection and
  until it stops. A later part follows the one closest to its own words and says which, or that part 1 has to be read again.
