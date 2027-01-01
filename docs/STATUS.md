# Release status

Current release state is stated first. The later sections preserve dated
measurements as historical evidence rather than presenting them as current
verification.

Step 2 of the per-domain split was completed on 2026-11-08: this master is the
registry and tooling repository; released content is in the domain
repositories. `collections.yaml` pins repository, commit and tree digest for
each published release. The domain repositories are public; entries below that
call them private were written while they were.

## Update on 2027-01-01

Surveyed from outside, with read-only calls, on 2027-01-01.

- The remote MCP service `asb-catalogue` has been online at `https://holobiomicslab.cnrs.fr/asb/mcp.php`
  since 2026-12-30, in version 0.4.0 since 2027-01-01. It serves one frozen snapshot of the current release of each of the ten collections: 35,403
  of their 35,868 records, of which 25,965 can be read in full and 9,438 are served as metadata only; 465 records
  are not indexed. It exposes five read-only tools and speaks protocol versions `2025-11-25`, `2025-06-18` and `2026-07-28`.
- 75 calls in two runs (one journey per collection, then the published example of each collection) returned no transport error; the median answer took under 0.1 s. One query per collection
  returned records in the ten collections, and the text returned by `read_skill` had the digest announced by
  `get_skill` in the six collections where the first record found was readable. For one record the digest was
  also compared with the released file at its pinned commit, and they agree.
- The search box of the site at `holobiomicslab.cnrs.fr/asb` covers metabolomics and transcriptomics; the other
  eight collections are reached through the service and their page in the collection directory.
- The service collects no usage statistics and no feedback. The opt-in telemetry design of
  [design/skill-load-telemetry.md](design/skill-load-telemetry.md) stays deferred.
- The local `asb-mcp` server of this repository's tooling is a different program and stays experimental.

Guide: [remote-service.md](remote-service.md).

## Update on 2026-11-16

Measured in isolated configuration directories, with evidence kept by the maintainers.

- The eight metabolomics technique packs install from the marketplace with Claude Code 2.1.325 and with Codex CLI
  0.154.0: sixteen exit 0, 2 to 8 s per pack. Each installed pack has the same files and git blob ids as the
  commit pinned by the marketplace; its index, its leaves and the count in its plugin description agree; the
  bundled `bin/search_skills.py` runs from another directory. The packs stay v2-derived, and their routers still
  print `python bin/search_skills.py`, a path relative to the pack root. In a Claude Code session on
  `metabolomics-nmr` that command did not run as written (the working directory is not the pack root, and the
  machine has no `python` executable); the agent ran `python3 "<pack root>/bin/search_skills.py"` by absolute
  path and read the leaf it returned.
- OpenCode 1.19.5 has no marketplace route and no runtime id in `asbb`. It reads `~/.agents/skills`, so
  `asbb install --repo <domain checkout> <unit> --runtime agents` reaches it: with `proteomics` and
  `metabolomics-nmr` installed this way, a session loaded the proteomics router, ran its search and read the leaf.
  OpenCode also registers every `SKILL.md` below the managed snapshot `.asbb-units`: `opencode debug skill` lists
  837 skills (2 routers, 831 leaves, 3 workflows, 1 built-in) and the first request of the session carried
  171,727 input tokens. With `"permission": {"skill": {"*": "deny", "*-router": "allow"}}` in `opencode.json`,
  the same task completed and the first request carried 5,151 input tokens.
- Mistral Vibe 3.1.2 has no marketplace route either. With
  `asbb install --repo <domain checkout> proteomics --dest "${VIBE_HOME:-$HOME/.vibe}/skills"`, Vibe registers the router only;
  a session loaded it, ran its search and read the leaf.
- Remarks returned by the agents: no harness other than Claude Code expands `${CLAUDE_SKILL_DIR}` (the router's
  instruction to substitute the absolute path was followed each time); the entry written by a managed install
  tells the reader to `cd` into the unit while the router says not to `cd`.
- Corrected the same day in `asbb`, then measured again with the same two hosts:
  - `asbb install … --runtime opencode` installs into OpenCode's own skills directory
    (`$XDG_CONFIG_HOME/opencode/skills`), where OpenCode skips the hidden snapshot: `opencode debug skill` lists the
    2 routers and its built-in skill, and the first request of the session carries 5,052 input tokens with no
    skill permission set. OpenCode asks before reading a file outside the project, and a run without a prompt
    refuses; with the `external_directory` permission that the command prints, the session ran the search and
    read the leaf.
  - `asbb install … --runtime vibe` installs into `$VIBE_HOME/skills`.
  - The entry written by a managed install no longer asks for a `cd`: the commands of the router carry the
    absolute path of the installed unit and ran as printed on the first call in both hosts. A router whose
    commands are relative to the pack root keeps the `cd` instruction.
  - The `/ground` command template uses `python3`.
  - The eight packs are at version 0.1.1 (`asb-skills-metabolomics` commit `e2426a076`, pinned by the
    marketplace): routers rendered again with `router_shape.py`, search wrapper refreshed around the selector each
    pack ships (the same 30 hits in the same order on three queries of the NMR pack; a hit prints its tier and
    source DOI), `/ground` with `python3`. Leaves, indexes and `kb_bundle.json` are unchanged
    (`build_packs --check`: 0 of 8 packs differ). In a Claude Code session on the regenerated `metabolomics-nmr`
    the router's search command ran as printed on the first call, with no refused call.
- Not measured: Copilot CLI, Gemini CLI, Cursor, Cline, VS Code; a session on a pack other than
  `metabolomics-nmr`; OpenCode and Vibe on a collection other than proteomics.

## Update on 2026-11-15

- Wording patch release of the ten collections: `v1.1.1` for the seven v1 domains, `v2.1.1` for epigenomics and
  transcriptomics, `v3.1.1` for metabolomics, each a new version of the same Zenodo record (version DOIs
  `10.5281/zenodo.24255450` to `10.5281/zenodo.24255500`). It changes texts only: the report section of the
  routers and the report script no longer call the domain repositories private, the ten deposit metadata files
  carry the same related identifiers, and the astronomy collection has one title. Skills, indexes and the search
  selector are unchanged. The `v1.1.0`, `v2.1.0` and `v3.1.0` rows are listed as superseded in `collections.yaml`.
- The build-capsules records are published, one Zenodo record per domain (`10.5281/zenodo.24261664` to
  `10.5281/zenodo.24261817`), each supplementing the collection version of 2026-11-15. Together they hold 1,393
  builds and their capsules; 9 builds are left out. Their DOIs and counts are under `capsules` in
  `collections.yaml`, and the card [`evaluation-definitions.md`](evaluation-definitions.md) is generated from their
  descriptive files. The evaluation material is definitions only: no validation of it exists.
- Marketplace install of the ten current releases, measured the same day in isolated configuration directories,
  the domain repositories cloned over HTTPS with no credential helper and no token: Claude Code 2.1.325 (`claude plugin marketplace add`, then
  `claude plugin install <domain>@asb-skill-collections`) and Codex CLI 0.154.0 (`codex plugin marketplace add`,
  then `codex plugin add <domain>@asb-skill-collections`), ten exit 0 each, 2 to 32 s per domain. For each of the
  twenty installs: the same files as the registered commit, the same git blob id for every file, the tree digest
  of `collections.yaml`, the plugin version of the marketplace entry, a skills index with the registered count,
  and one search with the bundled `bin/search_skills.py` run from another directory (exit 0). Claude Code clones
  the marketplace repository over SSH first and falls back to HTTPS when no SSH identity is offered (measured on
  a second run, which installed astronomy). In a
  session, the proteomics router was exercised on one task in each harness: Claude Code with the installed tree
  loaded through `--plugin-dir`, Codex CLI on the marketplace install itself. Both ran the router's search command
  and read the leaf it returned. Codex CLI does not expand `${CLAUDE_SKILL_DIR}`; the router's instruction to
  substitute the absolute path was followed. With the ten plugins enabled, Codex CLI reports that it shortens
  skill descriptions to fit its context budget. Not measured that day: the eight technique packs and
  OpenCode (both measured on 2026-11-16, above), and a session on any domain other than proteomics.

## Update on 2026-11-14

- The ten collections are published again, as new versions of the Zenodo record of each: `v1.1.0` for the
  seven v1 domains, `v2.1.0` for epigenomics and transcriptomics, and `v3.1.0` for metabolomics. Their version
  DOIs (`10.5281/zenodo.24224624` to `10.5281/zenodo.24224655`), commits and tree digests are in `collections.yaml`;
  the earlier `v1.0.1`, `v2.0.1` and `v3.0.2` rows are listed there as superseded.
- The ten domain repositories `asb-skills-<domain>` are public. The marketplace entries use `https://` sources, so
  `/plugin install` needs no SSH key.

## State on 2026-11-11 (superseded by the update of 2026-11-14)

- Ten collections are published: `v1.0.1` for seven v1 domains, `v2.0.1` for
  epigenomics and transcriptomics, and `v3.0.2` for metabolomics. Their version
  DOIs, commits and tree digests are in `collections.yaml`.
- A further content release is merged on each private content repository's head
  but is not published or registered. It is not part of the archive, marketplace
  pin or published inventory described here.
- The nine initial domain releases were installed at CLI level on 2026-11-10.
  On 2026-11-11, with the content heads ahead of the registry, a marketplace
  install of proteomics with Claude Code and with the Codex CLI gave the
  registered commit of `v1.0.1` in both: the pinned commit of a marketplace
  entry prevails over its branch. The other nine entries were not reinstalled.
- The most recent recorded external Pages check returned HTTP 200 on 2026-11-10.
  No new live Pages check was made for this revision.
- No validated benchmark, reference results, agent-performance leaderboard,
  capsule record or dataset mirror is published.
- Each collection identifier lands on a generated page under
  `collections/<domain>/v<N>/`. On 2026-11-11 the fourteen identifiers of
  `collections.yaml` answered HTTP 200 on these pages.

Two kinds of historical entry appear below.

- **README (e80767838)** quotes, verbatim, the statement the README carried on
  `main` at `e80767838` before its restructure on 2026-10-30. Nothing here is
  promoted beyond what that README claimed. Quotations keep the original
  punctuation, including dashes.
- **Measured 2026-10-30** records a check run on that date against `main` at
  `e80767838`, with the command used. A measurement of reachability or of a
  dry run is not an end-to-end verification and is not presented as one.

## Dated evidence summary

| Surface | State at the recorded date | Evidence date or source |
|---|---|---|
| Managed install of the full `metabolomics` domain (`--runtime agents`) | verified | 2026-09-13, `int/collections-release-2026-09-13` at `777671bc3` |
| Claude Code, local-checkout marketplace | verified | Claude Code 2.1.241; no date stated |
| Checkout CLI (`asbb search`, `get`, `--list-collections`) | verified | 2026-09-13, shared-selector behaviour at `777671bc3` |
| Claude Code, public GitHub marketplace transport | verified at CLI level, in-session load not exercised | measured 2026-10-30, Claude Code 2.1.304, `main` at `e80767838`; 358 MB on disk |
| Per-technique packs, marketplace install | the eight packs install with Claude Code and with Codex CLI, each equal to its pinned commit file for file; version 0.1.0 printed the older relative search command, corrected in 0.1.1 the same day; one session, on `metabolomics-nmr` | measured 2026-11-16: Claude Code 2.1.325 and Codex CLI 0.154.0, sixteen exit 0; detail in the update of 2026-11-16 above |
| Per-technique packs | `metabolomics-lc-ms` verified at CLI level, in-session load not exercised; the other seven experimental, not installed | measured 2026-10-30, Claude Code 2.1.304 and `--runtime agents`; 29 MB |
| Marketplace install of the ten current releases (`v1.1.1`, `v2.1.1`, `metabolomics-v3.1.1`) | verified at CLI level, the domain repositories cloned with no credentials, each installed tree equal to its registered commit file for file; in a session the proteomics router was exercised once per harness | measured 2026-11-15: Claude Code 2.1.325 and Codex CLI 0.154.0, ten exit 0 each; detail in the update of 2026-11-15 above |
| Marketplace install of the nine initial domains released on 2026-11-09 | verified at CLI level with repository access; in a session the router was exercised on collections loaded with `--plugin-dir`, not on a marketplace install; these checks predate the current patch versions | measured 2026-11-10: Claude Code 2.1.319 (`claude plugin install <domain>@asb-skill-collections`, nine exit 0, installed commit equal to the then-current registry commit) and Codex CLI 0.154.0 (`codex plugin add <domain>@asb-skill-collections`, nine exit 0); the `metabolomics` entry at `metabolomics-v3.0.1` was not re-installed |
| Web UI uploads | experimental, not verified end to end | not exercised |
| Runtime adapters other than `agents` | experimental | not launched |
| Local `asb-mcp` server | pending current verification | pinned release audit; no date stated |
| Remote MCP service | online since 2026-12-30 | surveyed on 2027-01-01; see the update of that date |
| PyPI | not published, by design in v0 | n/a |
| Documentation site (GitHub Pages) | HTTP 200 for the site root and `search.html`; not enabled at the earlier measurement | recorded external check, 2026-11-10 |
| HuggingFace mirror and leaderboard | planned, not yet live | n/a |
| Benchmark and capsules | no validated benchmark published; ten build-capsules records are deposited on Zenodo, one per domain (DOIs under `capsules` in `collections.yaml`), and hold evaluation definitions only | public records read 2026-11-15 |
| `w3id.org/holobiomicslab/` IRIs | resolve; the fourteen collection identifiers land on the generated pages under `collections/<domain>/v<N>/` | collection identifiers measured 2026-11-11; earlier checks below |
| `w3id.org/asb` and `w3id.org/asb/validation` | resolve | since 2026-10-29 |
| Zenodo DOI | metabolomics concept DOI 10.5281/zenodo.20794026 with versions `metabolomics-v0.1.0` (2026-06-22, v2), `metabolomics-v3.0.0` and `metabolomics-v3.0.1` (both superseded) and `metabolomics-v3.0.2`; nine further domain records, each with its concept and version DOI in `collections.yaml` | 2026-06-22 deposit measured 2026-10-30; later records are registry rows of 2026-11-09 |
| Metabolomics v3.0.0 Zenodo deposit | version DOI `10.5281/zenodo.24054446`; publication date 2026-11-09 | record supplied for the 2026-11-09 release |
| Metabolomics v3.0.0 deposit files | `metabolomics-v3.zip`, 37,974,225 bytes, md5 `9fd503cd2361e924c29cf2ba4eedcf04`; `metabolomics-v3-leafemb.npz`, 148,632,620 bytes, md5 `0bc4a202fbe1fe92d8bfd4058a0d2baa` | release record |
| Metabolomics v3.0.0 domain tag | `metabolomics-v3.0.0` at `788df247c887bea90670a4252ab94da36088d2be` in `HolobiomicsLab/asb-skills-metabolomics` | tagged domain checkout |
| Metabolomics v3.0.1 | version DOI `10.5281/zenodo.24093587`; tag `metabolomics-v3.0.1` in `HolobiomicsLab/asb-skills-metabolomics`; replaces v3.0.0 as the v3 row of `collections.yaml`, which lists v3.0.0 as superseded | registry row, 2026-11-09 |
| Patch releases of 2026-11-10 | the ten collections, as `<domain>-v1.0.1` (agentic-ai, astronomy, genomics, metabarcoding, metagenomics, multi-omics, proteomics), `<domain>-v2.0.1` (epigenomics, transcriptomics) and `metabolomics-v3.0.2` (version DOI `10.5281/zenodo.24122117`); each is a new version of the Zenodo record of its collection and the current row of `collections.yaml`, which lists the replaced release as superseded; content change: the two routers and the output of `bin/search_skills.py`, ranking unchanged | registry rows, 2026-11-11 |
| Nine domain releases | agentic-ai, astronomy, genomics, metabarcoding, metagenomics, multi-omics and proteomics (v1); epigenomics and transcriptomics (v2); tags `<domain>-v<N>.0.0`; concept and version DOIs, commits and tree digests in `collections.yaml` | registry rows, 2026-11-09 |

## Verified release perimeter

README (e80767838):

> The release-verified perimeter is the complete `metabolomics` domain installed
> as a managed snapshot, Claude Code from a local-checkout marketplace, and the
> checkout CLI. Exact lifecycle output, uninstall residue and pending surfaces
> are recorded in `<domain checkout>/collections/metabolomics/v2/USAGE.md`, section 1.
> The complete-snapshot and shared-selector behaviour was verified on
> `int/collections-release-2026-09-13` at `777671bc3`; this source revision
> predates those fixes.

Measured 2026-10-30:

- `git merge-base --is-ancestor 777671bc3 e80767838` succeeds, and so does the
  same check for `600f4a5dc`, the source revision that USAGE.md §1 says predates
  the installer fixes. `main` at `e80767838` therefore contains the commit on which
  the fixes were verified. `777671bc3` is dated 2026-09-13 04:06 +0200 (`git log -1`).
- `python3 -m asb_skill_collections.asbb_cli install metabolomics --runtime agents --dry-run`
  with `HOME` set to an empty scratch directory exited 0 and printed
  `would install 3 skill(s) from metabolomics`; nothing was written. The full
  install was not re-run.
- The three checkout CLI commands of USAGE.md §1 (`python3 -m asb_skill_collections.asbb_cli`
  `search ... --k 1`, `get ...`, `search --list-collections`) exited 0. The search returned
  `metabolomics/v2/workflows/untargeted-lcmsms-annotation`, score 4.0, selector
  `asb-keyword` 1.0.0 rule `router`; `--list-collections` printed
  `metabolomics/v2  5859 skills  +workflows`. The interpreter was Python 3.11.15,
  below the `requires-python = ">=3.12"` of `pyproject.toml`.
- `python -m scripts.unit_closure`: `PASS: 0 violation(s) across 9 indexed unit(s).`
- `python scripts/check_advertised_counts.py`: PASS (count claims in README.md,
  AGENTS.md, CLAUDE.md and the unit's Markdown match the on-disk census:
  5,859 leaves, 909 tool records, 566 papers in `corpus.yaml`, 21 `workflow.yaml`).

Current package selector note: `asb_skill_collections/asb_skill_index.py` is
selector 1.0.0 again, byte-identical to the selector the ten released
collections ship. Selector 1.1.0 (description 3, name 2, tool metadata 1, with
a plumbing de-boost) was the package default from 2026-11-08 to 2026-11-11 and
was withdrawn after it lost on the label sets and on known-item retrieval in
eight collections; the measurements are in `docs/selection.md`.

## Claude Code public marketplace

README (e80767838), section labelled "pending verification":

> The equivalent local-checkout marketplace route was exercised with Claude Code
> 2.1.241. The public GitHub transport remains pending because this rehearsal had
> no usable DNS; it is not inferred from the local result. Claude's component
> inventory saw `_router`, `asb-contribute`, `asb-metabolomics` and `ground`.

Measured 2026-10-30, reachability:

- The repository is public (`gh api repos/HolobiomicsLab/asb-skill-collections`:
  `"visibility":"public"`).
- `curl` of `raw.githubusercontent.com/HolobiomicsLab/asb-skill-collections/main/.claude-plugin/marketplace.json`
  returned 200; `git ls-remote` of the public URL returned `e807678383b5…` for `HEAD`.
- `marketplace.json` lists 9 plugins (`metabolomics` and 8 packs), all at version 0.1.0.

Measured 2026-10-30, install at CLI level: verified at CLI level with Claude Code
2.1.304, in-session load not exercised. Each run set `HOME` and
`CLAUDE_CONFIG_DIR` to scratch directories; no model session was run.

- `claude plugin marketplace add HolobiomicsLab/asb-skill-collections` exited 0
  in two runs, in 19.5 s and in 20.8 s; the 20.8 s run recorded that the clone
  went over SSH. In a further run with SSH given no identity, as for a user
  without a key, Claude Code printed `SSH clone failed, retrying with HTTPS` and
  succeeded in 26.2 s.
- `claude plugin install metabolomics@asb-skill-collections` exited 0 in 2.5 s
  and in 3.9 s, at `e80767838`. The plugin cache held 6,866 files.
- Disk cost: the marketplace keeps a shallow clone of this repository, 286 MB
  (of which `.git` is 43 MB), beside the 72 MB plugin cache: 358 MB in all.
- `claude plugin details metabolomics@asb-skill-collections` listed 7 components:
  the skills `_router`, `asb-contribute` and `asb-metabolomics`, and the commands
  `claim-skill`, `ground`, `propose-skill` and `synthesize-meta-skill`, with an
  estimated always-on cost of about 626 tokens.
- `claude plugin validate .` passed with 2 warnings, for the fields
  `schema_version` and `publisher` of `marketplace.json`, which the host does
  not know; both fields were removed on 2026-10-31 and `--strict` passes.
- The cached plugin holds the 5,859 leaves, and its `bin/search_skills.py --query`
  ran from the cache.
- Not exercised: loading the skills in a live Claude Code session, which needs a
  model call.

For comparison, the local-checkout route (`claude plugin marketplace add "$PWD"`,
then the same install) took 1.4 s and 3.8 s and wrote the 72 MB plugin cache
without a clone.

## Per-technique packs

README (e80767838), section labelled "experimental, not verified end to end":

> Packs **overlap** (a multi-technique skill appears in several): install **one** full plugin **or** a few packs, not both. See `<domain checkout>/packs/metabolomics/README.md`.

Measured 2026-10-30: the 8 pack sources exist on disk and `unit_closure` reports
no violation across the 9 indexed units. One pack, `metabolomics-lc-ms`, was
installed at CLI level, in-session load not exercised:

- `claude plugin install metabolomics-lc-ms@asb-skill-collections` exited 0
  (Claude Code 2.1.304, public marketplace). The plugin cache was 29 MB, with
  the components `_router` and `ground` and an estimated always-on cost of about
  141 tokens.
- `asbb install metabolomics-lc-ms --runtime agents` wrote 2,627 files, 29,752 KiB
  on disk ([partial-install.md](partial-install.md#sizes)).

The other seven packs were not installed.

## Web UI

README (e80767838), section labelled "experimental, not verified end to end":

> This route was not exercised for the release and no end-to-end instructions are
> asserted here.

Measured 2026-10-30: nothing. AGENTS.md describes the upload steps; they remain
unverified.

## Runtime adapters

README (e80767838), section labelled "experimental, not verified end to end":

> This behaviour was verified for `--runtime agents`; Codex, Copilot CLI, Gemini
> CLI, Cursor, Cline and VS Code were not launched, so their adapters remain
> experimental.

Measured 2026-10-30: `asbb_cli install --list-runtimes` lists `agents`, `codex`,
`copilot`, `gemini`, `claude`, `cursor`, `cline`, `vscode-copilot` and `--dest DIR`.
No host was launched.

The adapter commands and install behaviour that the README at `e80767838`
documented are kept here verbatim, because the restructured README shows only
the `agents` route. Apart from `--runtime agents`, they are not verified end to end.

**Skill-native runtimes** (read `SKILL.md` directly):

```bash
# Codex + Copilot CLI + Gemini CLI all share ~/.agents/skills — one install:
python3 -m asb_skill_collections.asbb_cli install metabolomics-lc-ms --runtime agents

# Or a specific home: --runtime codex | copilot | gemini
# Vendor into a project for Claude Code: --runtime claude  (add --user for ~/.claude)
```

**Rules/instruction IDEs** (rendered instructions backed by a complete unit — run
from the target project, making the checkout importable and naming it explicitly):

```bash
ASB_COLLECTIONS_REPO=/path/to/asb-skill-collections
export PYTHONPATH="$ASB_COLLECTIONS_REPO${PYTHONPATH:+:$PYTHONPATH}"
python3 -m asb_skill_collections.asbb_cli install metabolomics-lc-ms --repo "$ASB_COLLECTIONS_REPO" --runtime cursor          # .cursor/rules/*.mdc
python3 -m asb_skill_collections.asbb_cli install metabolomics-lc-ms --repo "$ASB_COLLECTIONS_REPO" --runtime cline           # .clinerules/*.md
python3 -m asb_skill_collections.asbb_cli install metabolomics-lc-ms --repo "$ASB_COLLECTIONS_REPO" --runtime vscode-copilot  # .github/instructions/*.instructions.md
```

**Anything else** (pi, Antigravity, or a runtime without a preset):

```bash
python3 -m asb_skill_collections.asbb_cli install metabolomics-lc-ms --dest ~/some/skills/dir
```

Every install copies the pack's shipped files into a managed snapshot under
`<destination>/.asbb-units/`, including its leaves, indexes, helpers and workflows.
Local caches, virtual environments and Git metadata are excluded. The advertised
entries identify this installed root for relative paths and commands, naming it
both absolutely and relative to the entry's own directory, so an installation
that is later moved on disk stays usable — and `uninstall`/`install` accept a
`--dest` naming where it was moved to. Skill-native
entries **symlink** to adapters in the snapshot by default; `--copy` (also used by
`--dest`) creates real adapter directories. Rules targets receive rendered files
with the same root instructions. All modes retain their shipped assets after the
checkout is moved or removed; rerun `install` to refresh the snapshot.

`--dry-run` previews without writing. A conflicting entry requires `--force`,
which records its transfer to the new pack. `asbb uninstall <pack> --runtime <id>`
(or `--dest DIR`) removes only unchanged entries still owned by that pack and its
unchanged managed snapshot. Replaced entries and unsafe paths are preserved and
reported. Versions, content identities and ownership are tracked in
`~/.asbb/installed.json`. Skipped entries retain their assets and receipts for
later cleanup; legacy receipts without ownership evidence require manual review.

## MCP server

README (e80767838), section labelled "pending current verification":

> The pinned release audit records a successful checkout stdio trial. This
> rehearsal could not install the optional `mcp` dependency because PyPI DNS
> resolution failed, so no current handshake or host integration is claimed.

Measured 2026-10-30: the `mcp` package (1.27.2) is installed in the maintainer's
local environment, so a stdio handshake can be re-run; it was not run.

## PyPI

README (e80767838), with the link to the private pipeline repository removed:

> **Not on PyPI in v0.** `asb-skill-collections` is unpublished by
> design decision 5 —
> a `pip install asb-skill-collections` from an index would fetch the CLI without
> the corpus it reads, which is not a working install. Publication is deferred to
> v1, once the corpus ships as package data. Maintainers: the (currently dormant)
> release flow is in [`docs/RELEASING_PYPI.md`](RELEASING_PYPI.md).

Measured 2026-10-30: `https://pypi.org/pypi/asb-skill-collections/json` returned 404.

## Documentation site (GitHub Pages)

Current repository state: `docs-site/` and the Pages workflow remain present.
The most recent recorded external check was on 2026-11-10; no new live check
was made for this revision.

The archived README at `e80767838` linked a Contribute page at
`https://holobiomicslab.github.io/asb-skill-collections/contribute.html`.

Measured 2026-10-30: Pages is not enabled on the repository
(`gh api repos/HolobiomicsLab/asb-skill-collections/pages`: 404; `has_pages: false`).
The Contribute page URL and the site root both returned 404. The site sources
(`docs-site/`) and `.github/workflows/pages.yml` are in the repository. On 2026-11-10 an anonymous request to the site root and to `search.html` returned HTTP 200.
The contribute
page and the paper form are therefore reachable. Reports are drafted with the
site, `asbb report`, `scripts/skill_feedback.py` or
`scripts/make_improvement_report.py`; the `asb-contribute` skill ships only
with metabolomics v2.

## HuggingFace mirror and leaderboard

README (e80767838):

> **HuggingFace mirror & leaderboard** — planned, not yet live.

Measured 2026-10-30: `https://huggingface.co/api/datasets?author=HolobiomicsLab`
returned an empty list; `https://huggingface.co/api/datasets/HolobiomicsLab/asb-metabolomics-v2`
(the name `mirror-to-hf.yml` would use) returned 401, which HuggingFace returns for a
missing or private repository.

## Benchmark and capsules

README (e80767838):

> Only **ASB-Skills** and **ASB-Tools** are published now; the benchmark and capsule
> layers follow (see `<domain checkout>/collections/metabolomics/v2/PROVENANCE.md`).

> **Benchmark / capsules** — to be released later.

Measured 2026-10-30: nothing.

Measured 2026-11-11: no capsules record exists. The deposit path,
`scripts/capsules_deposit.py`, was rehearsed offline on 2026-11-11; the screen rewrites the URLs of private
repositories to their bare names. The path is described in [`capsules-record.md`](capsules-record.md).

Measured 2026-11-15: ten capsules records are public on Zenodo, one per domain, read through the public API;
file names, sizes and md5 match the deposit plans. No benchmark is validated.

## w3id identifiers

Current repository state: every collection identifier has a generated landing
page at `collections/<domain>/v<N>/README.md`. The page reports the registry row
and public archive without linking the content repository. The redirect
rule at w3id.org is unchanged: it always pointed at this path, which held nothing
between the move of the content to the domain repositories and the addition of
these pages. Measured 2026-11-11: the fourteen collection identifiers of
`collections.yaml` answer HTTP 200 on their page.

The following quotation and table are archived evidence. In particular, the
collection target measured on 2026-10-30 predates the generated landing pages
and is not the current repository target.

README (e80767838):

> **`w3id.org/holobiomicslab/…` IRIs** — resolve since 2026-09-14
> ([perma-id/w3id.org#6690](https://github.com/perma-id/w3id.org/pull/6690)). The registry, contributors and leaderboard
> IRIs content-negotiate: `Accept: application/ld+json` gets the raw JSON-LD (303),
> a browser gets the GitHub view (302). A collection IRI redirects to its directory.
> All targets follow `main`, not a release tag.

The `w3id.org/asb` vocabularies were registered by
[perma-id/w3id.org#7017](https://github.com/perma-id/w3id.org/pull/7017), merged
2026-10-29 17:31 UTC (#6690 was merged 2026-09-14 09:22 UTC; `gh pr view`).

Measured 2026-10-30 (`curl -sI -m 20`, first hop unless stated):

| IRI | Request | Result |
|---|---|---|
| `https://w3id.org/holobiomicslab/asb-skill/registry` | browser | 302 to `github.com/.../blob/main/catalogue.jsonld` |
| `https://w3id.org/holobiomicslab/asb-skill/registry` | `Accept: application/ld+json` | 303 to `raw.githubusercontent.com/.../main/catalogue.jsonld` |
| `https://w3id.org/holobiomicslab/asb-skill/contributors` | browser / JSON-LD | 302 / 303, as above, to `contributors.jsonld` |
| `https://w3id.org/holobiomicslab/asb-skill/leaderboard/career` | browser / JSON-LD | 302 / 303, as above, to `leaderboard/career.jsonld` |
| `https://w3id.org/holobiomicslab/asb-skill/collection/metabolomics/v2` | browser | 302 to `github.com/.../tree/main/collections/metabolomics/v2` |
| `https://w3id.org/asb` | `Accept: text/turtle`, following redirects | 301 to `/asb/`, 303 to `holobiomicslab.eu/ns/asb`, 303 to `asb.ttl`, 200 `text/turtle` |
| `https://w3id.org/asb/validation` | `Accept: text/turtle`, following redirects | 303 to `holobiomicslab.eu/ns/asbval`, 303 to `asbval.ttl`, 200 `text/turtle` |

## Zenodo DOI and release tag

README (e80767838) used `10.5281/zenodo.20794026` in the badge and
`10.5281/zenodo.20794027` in the text, and announced `metabolomics-v0.2.0`.

Measured 2026-10-30 (`curl` and the Zenodo REST API, `/api/records/20794027` and
`/api/records/20794027/versions`):

- `10.5281/zenodo.20794026` is the **concept DOI** (`conceptdoi` of record
  20794027). `https://doi.org/10.5281/zenodo.20794026` resolves through
  `zenodo.org/doi/...` to `zenodo.org/records/20794027` (200).
- `10.5281/zenodo.20794027` is the **version DOI** of the only version under that
  concept (`hits.total: 1`): title "ASB Metabolomics Skill Collection v2
  (metabolomics-v0.1.0)", version `metabolomics-v0.1.0`, publication date
  2026-06-22, one file `metabolomics-v2.zip` (19,474,788 bytes). Its description
  gives 5,865 skills, 909 tools and 568 papers.
- At that measurement, the repository held 5,859 skills, 909 tools, 566 papers and 21 workflows
  in `<domain checkout>/collections/metabolomics/v2`. `<domain checkout>/collections/metabolomics/v2/.zenodo.json`
  prepares version `metabolomics-v0.2.0`; no such deposit exists yet.
- `git ls-remote --tags origin` shows one release tag, `metabolomics-v0.1.0`;
  `gh release list` shows one pre-release, "ASB Metabolomics Skill Collection
  v0.1.0", of 2026-06-22. There is no `metabolomics-v0.2.0` tag or release.

## Staged collections

README (e80767838):

> The legacy v1 trees for epigenomics, transcriptomics and metabolomics were
> staged/internal and not part of the public plugin release.

Measured 2026-10-30: marketplace sources were
`<domain checkout>/collections/metabolomics/v2` and
`<domain checkout>/packs/metabolomics/*` only. Private domain repositories
(`asb-skills-<domain>`) exist for metabolomics and nine further domains and are
not public. After step 2, the entries use domain-repository `git-subdir`
sources; the full plugin serves v3 and the packs remain v2-derived.
