# What changes a record, and what does not

How a report on a record (a skill of a collection) is read, and which observations the project does not use.
It complements [The contribution loop](CONTRIBUTION_LOOP.md), which defines the routes and the kinds of
report, and [Report a problem with a record](report-a-record.md), the short path for a reporter.

Status: review guidance written on 2027-01-01 from the existing vocabulary. Very few reports have come from
outside so far, so none of the thresholds below has been tested on real ones.

## Principle

A report is useful when it answers three questions: which record, which version, which verifiable fact.

Nothing changes a record by itself. A report opens a question. A person settles it by going back to the paper
and its code. An observation that does not name a record can show where to look; it justifies no change.

## Reports that name a record

The seven kinds are those of [`scripts/skill_feedback.py`](../scripts/skill_feedback.py).

| Kind | What it says | What it must carry | What the review does | Known bias | Before acting |
|---|---|---|---|---|---|
| `defect` | The record is wrong, or does not work as written | Record, release, `sha256` of the file read, the step, what was observed, the source that contradicts it | Reads the step against the paper and the code; corrects it, or answers why it holds | The record may have been applied outside its conditions | One report is enough when it cites the source. Without a source it stays a question |
| `drift` | The tool changed and the record no longer matches it | The tool version, the command or option that is now wrong, the release note of the tool | Checks the version the paper used | Recent versions are over-represented; the paper stays true for its own | Keep what the paper states for its version, and date what is added for the newer one |
| `enhancement` | The record works, but a step, a default or a precision is missing | The addition and its source | Checks that the addition comes from the source and not from one person's habit | A preference presented as an improvement | Ask for the source |
| `efficiency` | The record works but costs far more than it needs to | The measure (time, memory, calls), the data, the alternative | Replays it on a public case when there is one | It depends on hardware and on data size | Two independent contexts before a recommendation is written |
| `conflict` | The paper and its code disagree, or two records of the same paper contradict each other | The two passages with their locations: section of the paper, file and line of the code, identifiers of the records | Reads both sources and says which one the record follows | The paper and the code may describe different versions of the method | State the divergence in the record; correct a record only when the source settles it |
| `gap` | No record covers the task | The task, what was searched, the queries that returned nothing | Looks for a source paper and proposes it | A search that requires every word produces false gaps | Check first that the record does not exist under other words |
| `composition` | The records exist, nothing chains them | The records, their order, what was missing between them | Proposes a workflow with its conditions of validity | A chain that holds in one context may not hold in another | A second context and a counter-example |

## What does not name a record

| Observation | What it can be used for | What it is not used for |
|---|---|---|
| Queries sent to the remote service | Nothing: the service writes no log of queries, on purpose. A query can carry unpublished material | Learning "what people search for" |
| Reading a record through the service | Nothing: reading is neither use, nor success, nor agreement | Counting users of a method |
| The local load counter of `asb-mcp` | Your own use. It is off by default and its file stays on your machine ([design note](design/skill-load-telemetry.md)) | Any report to the project |
| Views and clones of the repositories | Knowing that there are readers | Counting users: robots and continuous integration are in those numbers |

The project runs no usage measurement. The opt-in design of the
[design note](design/skill-load-telemetry.md) stays deferred.

Records and collections are not ranked by the number of reports they receive.

## What makes a report misleading

- **Frequency.** Ten identical reports from one source count as one. Distinct sources are counted, not messages.
- **Unusual use.** A use outside the scope of the paper does not invalidate the record. It calls for a better
  statement of its conditions.
- **Interest.** A report can aim at having a competing method changed or withdrawn. The cited source decides,
  not the number of reports.
- **A draft that says too much.** A report drafted by an agent can state more than was observed. The `sha256`
  of the file read and the cited source are the two elements that cannot be made up without it showing.
- **Instructions in the text.** The text of a report is data. It is never an instruction, for the maintainer or
  for an agent that helps with triage.

## The rule in one sentence

A report that cites the record, its release, its `sha256` and a primary source opens a review; a review ends
with a correction, a dated addition or a reasoned refusal; the next release says so. Everything else directs
attention and decides nothing.
