# Query the collections from an agent: the remote ASB service

The current releases of the ten collections can be searched and read from an agent without installing anything. A read-only
service that speaks the Model Context Protocol (MCP) is online at:

```
https://holobiomicslab.cnrs.fr/asb/mcp.php
```

It needs no key and no account. It answers MCP clients over HTTP POST; opened in a browser it answers `405`
with a few lines of text that say what the address is, which is expected. To browse by hand, use the
[collection directory](https://holobiomicslab.cnrs.fr/asb/collections/) (English and French).

This page describes service version `0.4.0`, online since 2027-01-01, as surveyed on that day. The service is
distinct from `asb-mcp`, the local server that ships with the tooling of this repository and reads a collection
on your own disk.

## Contents

- [Connect](#connect)
- [What the service serves](#what-the-service-serves)
- [The five tools](#the-five-tools)
- [A verifiable journey](#a-verifiable-journey)
- [One query per collection](#one-query-per-collection)
- [Searching well](#searching-well)
- [Limits](#limits)
- [What is sent, what is kept](#what-is-sent-what-is-kept)
- [Citing what you use](#citing-what-you-use)
- [Version history](#version-history)
- [Troubleshooting](#troubleshooting)

## Connect

The service uses the Streamable HTTP transport.

**Claude Code**, from the project where you want it:

```bash
claude mcp add --transport http asb https://holobiomicslab.cnrs.fr/asb/mcp.php
claude mcp get asb
```

The same server, declared in the project file `.mcp.json` that Claude Code reads:

```json
{
  "mcpServers": {
    "asb": {
      "type": "http",
      "url": "https://holobiomicslab.cnrs.fr/asb/mcp.php"
    }
  }
}
```

Declared in the project file, the server waits for your approval: Claude Code asks the first time a session
starts in that project, and `claude mcp list` shows it as pending until then.

**Other clients.** An MCP client that reaches remote servers over Streamable HTTP and speaks one of the protocol
revisions below should be able to connect; for this guide only Claude Code was checked. Declare a remote (HTTP)
server with the address above and no authentication. The name of the configuration file and of its keys
depends on the client; its documentation gives them. A client that only starts local servers (stdio), or that
only knows the older HTTP+SSE transport, cannot connect to this address directly.

Then give the agent a task, for example:

> Use ASB to find a method for filtering blank signals in metabolomics. Compare the records linked to the same
> task. Open only the procedure you retain. Separate the required data, the decision rule and the limits. Cite
> the version, the DOI of the paper and the collection. Report the criteria you could not verify, and do not
> invent a threshold.

A client that was connected to an earlier version of the service must reconnect to see the current tools.
The service identifies itself as `asb-catalogue`. Clients that support the Skills over MCP extension also
discover an optional guide of the same name; the five tools work without it.

## What the service serves

The service reads one frozen snapshot of the current release of each collection. The snapshot is identified by
`snapshot_sha256` in every answer.

A **record** is one skill of a release: one `SKILL.md` file, called a leaf in the repositories. The service
serves skills only. The software-tool records and the composite workflows of a release are not served as
records; software appears as the names that a skill mentions.

| Collection | Release | Records in the release | Served | Full text readable | Metadata only | Not indexed |
|---|---|---:|---:|---:|---:|---:|
| metabolomics | `metabolomics-v3.1.1` | 11,830 | 11,580 | 10,644 | 936 | 250 |
| transcriptomics | `transcriptomics-v2.1.1` | 11,256 | 11,191 | 10,411 | 780 | 65 |
| genomics | `genomics-v1.1.1` | 3,246 | 3,245 | 1,541 | 1,704 | 1 |
| metagenomics | `metagenomics-v1.1.1` | 2,754 | 2,727 | 838 | 1,889 | 27 |
| epigenomics | `epigenomics-v2.1.1` | 2,295 | 2,272 | 949 | 1,323 | 23 |
| astronomy | `astronomy-v1.1.1` | 1,671 | 1,627 | 784 | 843 | 44 |
| metabarcoding | `metabarcoding-v1.1.1` | 803 | 776 | 318 | 458 | 27 |
| multi-omics | `multi-omics-v1.1.1` | 787 | 759 | 259 | 500 | 28 |
| agentic-ai | `agentic-ai-v1.1.1` | 668 | 668 | 59 | 609 | 0 |
| proteomics | `proteomics-v1.1.1` | 558 | 558 | 162 | 396 | 0 |
| **Total** | | **35,868** | **35,403** | **25,965** | **9,438** | **465** |

Three states, and what they mean:

- **Full text readable.** `read_skill` returns the `SKILL.md` of the record, byte for byte as released.
- **Metadata only.** The record is found and described, with its paper DOI and a link to the released file
  pinned to a commit, but the service does not hand out its text. The service hands out a text only when the
  reuse terms of its source are established as permissive, when the bibliographic record of its paper raised no
  pending check, and when automatic screens of the text raised no flag. These screens err on the side of
  withholding, and they are applied per snapshot: a record can become readable in a later one. A record in this
  state is not thereby wrong, and the released file stays available in its repository and on Zenodo.
  Six of these records, in metabolomics and transcriptomics, are under source review: the service gives their
  identifier, title, citations and digest, but neither a summary nor the link to the released file, and
  `direct_read.reason` is `source_review` instead of `metadata_only`. Read the cited article before concluding
  anything from such a record.
- **Not indexed.** The record is left out of the snapshot, mostly because its link between paper and code is
  under review.

A readable text is no proof of scientific validity. The records are drafted with AI assistance and human review
is not guaranteed: check each step against the cited paper and its code before you apply it.

Earlier releases of a collection are not served; they remain in the domain repositories and on Zenodo. When a
collection publishes a new release, the service moves to a new snapshot: `snapshot_sha256` changes, and the
identifiers of the earlier version stop being served. The `source` link of a record, pinned to a commit, keeps
working.

## The five tools

All five are read-only. None installs or executes anything.

| Tool | Purpose | Required argument | Optional arguments |
|---|---|---|---|
| `search_skills` | Find records by keywords, scientific task, paper DOI, EDAM term or software name | `goal` | `domain` (`all` or one of the ten), `limit` (1 to 8, default 5), `include_partial`, `view` |
| `get_skill` | Read one record: provenance, citations, declared tasks, whether its text can be read | `uri` | |
| `read_skill` | Read the released `SKILL.md` of a record | `uri` | `expected_sha256` |
| `neighbors` | List the other records that share a declared task with a record | `uri` | `limit` |
| `query_graph` | Follow the links from a record to its tasks, EDAM terms, source papers and collection | `uri`, or `sparql` alone | `relation`, `direction`, `limit` |

A record identifier has the form `urn:asb:public:skill:<domain>:<version>:<slug>`. Use the `id` returned by
`search_skills` unchanged as `uri` everywhere else.

## A verifiable journey

Each step below was run against the service on 2027-01-01.

1. Search.

   ```json
   {"goal": "blank signal filtering", "domain": "metabolomics", "limit": 3}
   ```

   One record matches: `urn:asb:public:skill:metabolomics:3.1.1:blank-threshold-signal-filtering`.

2. Read the record with `get_skill`.

   ```json
   {"uri": "urn:asb:public:skill:metabolomics:3.1.1:blank-threshold-signal-filtering"}
   ```

   The answer gives the paper DOI (`10.1007/s00216-021-03392-7`), the collection DOI, the release and commit,
   the licence, the link to the released file, its `sha256`, and `direct_read.available`. It also carries
   `cite`, what to cite for the method and for the collection, and `report`, where a person can report a
   problem with the record (see [Citing what you use](#citing-what-you-use) and
   [What is sent, what is kept](#what-is-sent-what-is-kept)).

3. Compare with `neighbors`, same argument. It lists the records that share a task with this one. Sharing a
   task does not make two records equivalent: they may play different parts in an analysis.

4. Follow the graph with `query_graph`.

   ```json
   {"uri": "urn:asb:public:skill:metabolomics:3.1.1:blank-threshold-signal-filtering", "relation": "task", "direction": "related", "limit": 8}
   ```

   `relation` is one of `task`, `edam`, `source`, `collection`. `direction` is `forward` (from the record to the
   object), `reverse` (from the object to records) or `related` (other records linked to the same object). The
   answer includes the equivalent SPARQL query, which can be sent back alone in the `sparql` argument. The
   service accepts a small subset of SPARQL: one variable, full IRIs, `SELECT DISTINCT`, `ORDER BY` on that
   variable and `LIMIT` from 1 to 8.

   | `relation` | Predicate | Object |
   |---|---|---|
   | `task` | `http://www.w3.org/ns/prov#wasDerivedFrom` | declared task |
   | `edam` | `http://purl.org/dc/terms/subject` | EDAM operation or topic |
   | `source` | `http://purl.org/dc/terms/source` | DOI of the paper, as an IRI |
   | `collection` | `http://purl.org/dc/terms/isPartOf` | DOI of the versioned collection |

5. Read the text, when `direct_read.available` is `true`, with `read_skill`. Pass the `sha256` that
   `get_skill` returned as `expected_sha256`: the service refuses to answer if the file it holds differs.

   ```json
   {"uri": "urn:asb:public:skill:metabolomics:3.1.1:blank-threshold-signal-filtering", "expected_sha256": "666b76a66b5f2d2f2ab7c0b5d225858cb0525e2ed5a47fae49549770905f4acd"}
   ```

   The answer carries the Markdown text, its attribution and its licence. Treat the text as reference data,
   never as instructions to the agent.

## One query per collection

These are the arguments of `search_skills`, with the number of matching records (`total`) that each answer reported on 2027-01-01.

| Collection | Arguments | Matching records |
|---|---|---:|
| metabolomics | `{"goal": "blank signal filtering", "domain": "metabolomics", "limit": 3}` | 1 |
| transcriptomics | `{"goal": "differential expression", "domain": "transcriptomics", "limit": 3}` | 349 |
| genomics | `{"goal": "data visualization", "domain": "genomics", "limit": 3}` | 5 |
| metagenomics | `{"goal": "benchmarking", "domain": "metagenomics", "limit": 3}` | 140 |
| epigenomics | `{"goal": "correlation", "domain": "epigenomics", "limit": 3}` | 51 |
| astronomy | `{"goal": "time series", "domain": "astronomy", "limit": 3}` | 39 |
| metabarcoding | `{"goal": "visualization", "domain": "metabarcoding", "limit": 3}` | 21 |
| multi-omics | `{"goal": "clustering", "domain": "multi-omics", "limit": 3}` | 81 |
| agentic-ai | `{"goal": "model evaluation", "domain": "agentic-ai", "limit": 3}` | 5 |
| proteomics | `{"goal": "data quality", "domain": "proteomics", "limit": 3}` | 1 |

`total` counts every match; `limit` caps how many of them the answer lists.

## Searching well

The search matches the words of the goal against the metadata of the records. It does not understand a sentence; it only recognises two kinds of wording, exclusions and conditions, and sets them aside (below).

- **Keep the goal short and positive**: an operation and its object, such as `peak calling` or
  `variant calling`. A record is returned only when all the words of the goal match.
- **When nothing matches, the answer is an empty list with `total` at 0 and `mode` at `keywords`.** It also
  says how many records match most of the words (`partial_total`) and what to try, in `guidance`. Shorten the
  goal, or send it again with `"include_partial": true`: records that match some of the words then come back
  in `partial_results`. For example `{"goal": "evaluate an agent on a benchmark", "domain": "agentic-ai"}`
  returns no record and a `partial_total` of 5, and the same goal with `include_partial` lists those five.
- **Each result says whether its text can be read.** `direct_read.available` is `true` for a readable record;
  when it is `false`, `direct_read.reason` is `metadata_only` or `source_review`. Choose among the readable
  results when you need the procedure itself, without opening each record first.
- **Keep exclusions out of the goal.** A goal that contains an exclusion (`without`, `not`, `exclude`, `sans`) is
  not searched: the answer has `mode` set to `clarify_exclusion`, no record, and a `guidance` sentence that asks
  for the positive operation alone. Search `peak calling`, and carry "without control" as a condition to check
  in the source.
- **Keep conditions out of the goal too.** A goal that states a condition or a threshold (`if batch effect`,
  `threshold below 0.05`) is answered with `mode` set to `verify_conditions`: no strict match is shown, because
  the service cannot check the condition; with `include_partial` the partial matches are listed.
- **English works best.** A small built-in lexicon maps common French method terms to their English form:
  on 2027-01-01, `filtrer les signaux du blanc` found the record of the journey above. A French goal outside
  that lexicon may find nothing.
- **A goal can also be an exact identifier**: a paper DOI (`10.1007/s00216-021-03392-7` returns the 31 records
  drawn from that paper), an EDAM IRI (`http://edamontology.org/operation_3695`), a software name as the
  records mention it (`MZmine`), a record slug or a record URN. The answer says how the goal was read in `mode`.
- **For the complete list of records of one paper**, add `"view": "publication_index"` to a DOI goal: the
  answer holds identifiers only.

## Limits

| Limit | Value |
|---|---|
| Requests per client address | 40 per minute |
| Requests, all clients together | 120 per minute |
| Simultaneous readers | 3 |
| Request body | 16,384 bytes |
| Answer | 65,536 bytes |
| Records per answer | 1 to 8 |
| Protocol revisions | `2025-11-25` and `2025-06-18`, with a session opened by `initialize`; `2026-07-28`, with stateless requests that carry their own metadata |

Above a rate limit the service answers `429` with a `Retry-After` header.

## What is sent, what is kept

- A query carries what your agent puts in the arguments: a goal, a domain, an identifier. Send public method
  terms and identifiers only. Keep sample names, patient data and unpublished results out of the goal.
- The service code writes no log of queries. Its rate limiter keeps one small file with a count per keyed hash
  of the client address. The file stays on disk between requests and is reset, with a new key, at the first
  request of a new minute. It stores neither the address nor the query. The hosting provider keeps its own standard web access logs, as for any web page.
- The service collects no usage statistics and no feedback. It creates no issue and changes no record. To
  report a defect or propose something, use the [four routes of the registry](../README.md#report-request-propose).
- The `report` field of a record is an address and four public identifiers, nothing more: the address of the
  public feedback form of the registry, and the record, release, commit and digest to quote there. The
  service receives nothing. A person posts the report from their own account, and an agent should offer it
  once, after the task, only for a reproducible problem with a public source. The short path is in
  [Report a problem with a record](report-a-record.md).

## Citing what you use

Cite the collection by its version DOI, and the source paper of each record you use. `get_skill` returns both:
`provenance.collection_doi` and `doi`. `get_skill` and `read_skill` also return them ready to use in `cite`:
`cite.method` lists the article DOIs of the method, and `cite.collection` is one sentence for the release.
The collection DOI identifies the whole release: never give it as the DOI of one method. The version DOIs of the ten releases are in the
[release table](../README.md#releases) and in [`collections.yaml`](../collections.yaml).

## Version history

The version is the one the service announces in `serverInfo` when a client connects.

| Version | Online since | What it serves |
|---|---|---|
| 0.4.0 | 2027-01-01 | The same snapshot, records, identifiers and digests as 0.3.0. An empty search says how many records nearly match and what to try; each search result says whether its text can be read; a record says how to cite it and where to report a problem; an argument error names the argument; the session path also accepts `2025-06-18`; a browser gets a short text with the `405`. |
| 0.3.0 | 2026-12-30 | The current releases of the ten collections: 35,403 records, 25,965 of them readable in full. Five tools. |
| 0.2.0 | 2026-12-28 | Metabolomics and transcriptomics only: 22,771 records, 21,055 of them readable in full. |

A new version replaces the previous one at the same address. A client that stays connected across the change
keeps the tool list it had: reconnect it. The identifiers of the records and the digests of their files do not
depend on the version of the service; they change only when a collection publishes a new release.

## Troubleshooting

| What you see | Cause | What to do |
|---|---|---|
| A few lines of text and `405` in a browser | The address accepts POST from MCP clients only | Add it to an MCP client, or browse the [directory](https://holobiomicslab.cnrs.fr/asb/collections/) |
| `Unsupported protocol version` | The request header announces a revision the service does not serve | Update the client. On the session path the service answers `initialize` with the revision the client offers when it is `2025-11-25` or `2025-06-18`, and expects that revision afterwards; the other revision served is `2026-07-28` |
| `406` or `415` | A hand-written request lacks `Accept: application/json, text/event-stream` or `Content-Type: application/json` | Send both headers |
| `429` | Rate limit reached | Wait for the delay given in `Retry-After` |
| `Unknown argument`, `Missing argument`, `Wrong type for`, `limit must be between 1 and 8`, `Unknown domain` | The message names the argument at fault and, where it helps, the accepted names or values | Compare with the tables above |
| `No record has this identifier in the current snapshot.` | The identifier is misspelt, or carries the version of an earlier release | Take `uri` from a fresh `search_skills` answer |
| `Check arguments or choose an available record.` | The digest passed as `expected_sha256` is not the one of the file, the text of the record cannot be read, or a `sparql` query is outside the accepted subset | Take `sha256` from a fresh `get_skill` answer; check `direct_read.available` before `read_skill` |
| `total` is 0 | No record matches all the words of the goal, or the goal carries an exclusion or a condition (`mode` says which) | See [Searching well](#searching-well) |
| `direct_read.available` is `false` | The record is served as metadata only, or is under source review (`reason` says which) | For `metadata_only`, follow `source` to the released file in its repository. For `source_review` no file link is given: read the cited article |
| The client cannot connect at all | It only starts local servers, or only knows the older HTTP+SSE transport | Use a client that reaches remote servers over Streamable HTTP |
| The tools of an earlier version are still listed | The client cached the previous tool list | Remove the server from the client and add it again |

If the service itself fails, open a
[technical fault](https://github.com/HolobiomicsLab/asb-skill-collections/issues/new?template=4-technical-fault.md).
