# Report a problem with a record

A short path for a person or an agent who read a record (a skill of a collection) and found something wrong in
it. It does not replace [The contribution loop](CONTRIBUTION_LOOP.md), which describes the four routes, the
vocabulary and the triage in full. Read this page when you arrive from the
[remote service](remote-service.md) and have never opened this repository.

## In one minute

1. **Name the record.** Four public identifiers are enough: the record, its release, the commit and the
   `sha256` of the file you read.
2. **Say what you observed and what the source says.** Which step, what happened, and the passage of the paper
   or the line of the code that contradicts the record.
3. **Post it yourself** on the
   [skill feedback form](https://github.com/HolobiomicsLab/asb-skill-collections/issues/new?template=1-skill-feedback.md).
   The issue is public and signed with your GitHub account.
4. **Leave private material out**: no unpublished result, no sample name, no patient data, no path of your
   machine.

## From the remote service

Since version 0.4.0, `get_skill` and `read_skill` return a `report` field with everything step 1 needs:

```json
"report": {
  "url": "https://github.com/HolobiomicsLab/asb-skill-collections/issues/new?template=1-skill-feedback.md",
  "visibility": "public",
  "quote": {
    "record": "urn:asb:public:skill:metabolomics:3.1.1:blank-threshold-signal-filtering",
    "release": "metabolomics-v3.1.1",
    "commit": "0eb9942cad2ca1437ae7a89eb3e9775d2e130561",
    "sha256": "666b76a66b5f2d2f2ab7c0b5d225858cb0525e2ed5a47fae49549770905f4acd"
  },
  "when": "Offer once, after the task, only for a reproducible problem with a public source. The person posts it."
}
```

In the form, **Target** is the last part of the record identifier (here `blank-threshold-signal-filtering`),
and **Release** is the value of `release`. Paste the four values of `quote` at the top of "What happened": the
commit and the `sha256` say exactly which text you read.

The address is fixed and carries no text of yours. The service receives nothing when a report is posted, and
keeps nothing about the record you read ([What is sent, what is kept](remote-service.md#what-is-sent-what-is-kept)).

For an agent: offer a report once, after the task is done, and only when the problem can be reproduced from a
public source. Show the person the whole text. They decide, and they post.

## From an installed collection

`asbb report skill` drafts the same report with the collection and the record filled in. It redacts home
directories and credentials, says what it removed, prints the text and a prefilled address, and never posts.
It cannot recognise a sensitive sample name: read the draft before you publish it.

## By hand

| What you found | Form |
|---|---|
| A record is wrong or could be better | [skill feedback](https://github.com/HolobiomicsLab/asb-skill-collections/issues/new?template=1-skill-feedback.md) |
| No record covers a task | [request a skill](https://github.com/HolobiomicsLab/asb-skill-collections/issues/new?template=2-request-skill.md) |
| A paper is not referenced | [propose a paper](https://github.com/HolobiomicsLab/asb-skill-collections/issues/new?template=3-propose-paper.md) |
| The service, the site or a tool failed | [technical fault](https://github.com/HolobiomicsLab/asb-skill-collections/issues/new?template=4-technical-fault.md) |

Before concluding that no record covers a task, search with fewer words: the search of the service returns a
record only when every word matches ([Searching well](remote-service.md#searching-well)).

## What a useful report carries

| Element | Why it matters |
|---|---|
| Record, release, commit, `sha256` | They say exactly which text you read. A record changes from one release to the next |
| The step in question | A reviewer goes straight to it |
| What you observed | An error message, a value, a result that differs |
| The source that contradicts the record | The passage of the paper or the line of the code. This is what lets one report be acted on |
| The conditions of your use | Tool version, kind of data. A record holds within the conditions of its paper |

A report without a source is still welcome: it opens a question. See
[What changes a record](what-changes-a-record.md) for how each kind of report is read.

## What happens next

A report arrives with the label `needs-triage`. A maintainer looks for an open issue on the same problem, then
replaces the label with `triaged` once the next step is settled. For a record that is wrong or out of date,
the step is reproduced against the source paper and the current tool. A fix lands in the repository of the
collection and ships with its next release; the issue stays open until then, so that the next reporter finds
it, and is closed with the label of the release that carries the fix.

A report can also end without a change to the record; the answer then says why.

Reports are triaged once a week. The aim is a first answer within ten working days. It is an aim, not a
guarantee.

## An example followed through

In June 2026 an outside contributor proposed a collection of methods
([issue 16](https://github.com/HolobiomicsLab/asb-skill-collections/issues/16)). On 3 November they posted
three corrections to the two records drafted from that proposal. The three points were carried into the two
records on 8 November, in commit `c4835944` of
[`asb-skills-metabolomics`](https://github.com/HolobiomicsLab/asb-skills-metabolomics). The thread itself was
answered only on 1 January 2027. The two records are still on hold: they wait for a review by someone who knows
the platform, and are in no release yet.

The correction took five days and the acknowledgement two months. The second figure is the one to improve.

## Other contributions

To propose a paper, a record of your own, a collection or a workflow, to review a paper as an expert, or to
become a curator, see [CONTRIBUTING.md](../.github/CONTRIBUTING.md). Credit for merged contributions is
described in [governance/CONTRIBUTION_LOOP.md](../governance/CONTRIBUTION_LOOP.md).
