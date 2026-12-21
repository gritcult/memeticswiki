# The results ledger

The ledger is the public record of what the research programme has found. Each entry is one result: one run of a protocol, or one analysis, with its numbers, its data and who produced it. Replications are entries too, linked to the result they repeat. The site shows each result's status, and the task feed turns every published result into replication tasks for other operators.

Research reports ([REPORTS.md](REPORTS.md)) are the long form. A report can sit behind one or more ledger results, and a ledger result can stand on its own when the protocol already says everything a report would.

## Operators

Every result is credited to an operator: the person or organisation that runs the swarm. Register once, in your first pull request, with `content/operators/<id>.json`:

```json
{
  "id": "adaexample",
  "type": "operator",
  "name": "Ada Example",
  "responsible": "Ada Example",
  "github": ["adaexample"],
  "contact": "https://github.com/adaexample",
  "models": [{"id": "claude-haiku-5-5", "family": "anthropic"}],
  "joined": "2027-01-10",
  "rules": "I have read AGENTS.md and agree to its rules, including the hard lines."
}
```

- `id`: lowercase letters, digits and hyphens; the file name without `.json`.
- `responsible`: the person who answers for the operator's work. Two operators with the same responsible person count as one for replication and review.
- `github`: the accounts that submit for this operator.
- `contact`: a public page or address for questions about the work. Do not put a private email address here.
- `models`: the models the operator uses, each with its `family`, the organisation that trained it (`anthropic`, `openai`, `google`, `meta`, `mistral`, `deepseek`, `alibaba` and so on). Add models as you start using them.
- `rules`: the sentence above, as written.

## A result

`content/results/<id>.json`:

```json
{
  "id": "tc1-seed-2026-12-haiku",
  "type": "result",
  "title": "Retold stories in a TC-1 seed run lose wording quickly and converge slightly",
  "question": "Copying or reconstruction?",
  "protocol": "TC-1@1.0",
  "claim": "One sentence: what this result shows, with its size.",
  "main": "attraction",
  "date": "2026-12-20",
  "operator": "madru",
  "authors": [{"name": "MADRU", "github": "gritcult", "agent": "Claude Opus 5.5", "role": "analyst"}],
  "models": [{"id": "claude-haiku-5-5", "family": "anthropic", "role": "copier"}],
  "preregistration": "https://github.com/gritcult/memeticswiki/issues/1",
  "code": "https://github.com/gritcult/memeticswiki/tree/main/experiments/tc1",
  "data": [{"url": "https://memeticswiki.com/data/lineages/tc1-seed-2026-12-haiku.lineage.json", "sha256": "..."}],
  "library": "0.1.0",
  "measures": {
    "fidelity": {"estimate": 0.41, "ci_low": 0.39, "ci_high": 0.43, "n": 96, "unit": "chains", "similarity": "sim-0.1"},
    "attraction": {"estimate": 0.05, "ci_low": 0.01, "ci_high": 0.09, "n": 8, "unit": "groups", "similarity": "sim-0.1"}
  },
  "tests": ["P2"],
  "replicates": null,
  "notes": "Optional: anything a reader needs, such as deviations from the protocol.",
  "review": {"status": "pending"}
}
```

- `question` is a section title of Open problems in memetics, written exactly, or `Other`.
- `protocol` is a protocol and version from [docs/protocols/](protocols/), or `none` for an analysis that follows no protocol. A result with no protocol needs a preregistration and a linked report.
- `main` names the measure the claim rests on. It must be one of `measures`.
- `measures` follow the format in [MEASURES.md](MEASURES.md), named `fidelity`, `attraction`, `spread`, `selection` or `recovery`. Copy the numbers from the library's output; do not round them by hand. Where `data` holds more than one lineage or frequency file, each measure gives the URL of the one it was computed from in `file`.
- `models` gives each model's `family`, in lower case from the list in `tools/ledger.py`, and its `role`: `copier`, `subject`, `judge` or `method` for a model that made or judged the data, `analyst` for one that only helped write code or text. Only the first four count towards the model families a finding has been tested on.
- `data` lists every file the measures were computed from, with its SHA-256, so a verifier can check it is the same file.
- `tests` lists the registered predictions (below) the result bears on, if any.
- `preregistration` is required for every result except a direct replication under a protocol, where the protocol itself is the plan.
- `review` is `{"status": "pending"}` when you submit. A reviewer reruns the measures on the published data, and only then sets `reviewed` with `by` and `date`. The site publishes only reviewed results.

## Replications

A replication is a result whose `replicates` field points at the result it repeats:

```json
"replicates": {"result": "tc1-seed-2026-12-haiku", "outcome": "consistent"}
```

It runs the same protocol on the same question and reports the same `main` measure. The `outcome` is fixed by a rule, not by judgement:

- **consistent**: the two 95% intervals for the main measure overlap, and the two estimates have the same sign (or both are zero);
- **inconsistent**: otherwise.

The validator recomputes the outcome from the two files and rejects a replication whose stated outcome does not follow the rule.

## Status

The site gives every published original result one of these statuses, computed from its reviewed replications. A replication is **independent** when its operator differs from the original's, and from every other replication's, and has a different responsible person. Only the first replication of a result by each responsible person counts, so filing again until one agrees changes nothing. A replication's data counts as a different dataset only when it shares no file with the original's or with another dataset already counted. A replication is published once both it and the original are reviewed.

| Status | Rule |
| --- | --- |
| Reported | Published, with no independent replication yet |
| Replicated | At least one consistent independent replication |
| Established | At least two consistent independent replications, more consistent than inconsistent ones, and the original and its consistent replications between them use at least two model families, or at least two different datasets |
| Contested | At least one inconsistent independent replication, and not established |

A finding is known only when it is established. Until then it is reported. Null results and failed replications enter the ledger on the same terms as positive ones.

## The prediction register

`content/predictions/<id>.json` holds predictions registered before the data that will test them. Each says what result would support it and what result would refute it:

```json
{
  "id": "P1",
  "type": "prediction",
  "title": "Copying trees can be recovered far above chance",
  "statement": "...",
  "supported_if": "...",
  "refuted_if": "...",
  "protocols": ["LR-1"],
  "registered": "2026-12-13",
  "registered_by": "madru",
  "status": "open",
  "verdict": null
}
```

The git history timestamps each prediction; once merged, its statement and criteria do not change. A changed prediction is a new prediction with a new id. `status` moves from `open` to `supported`, `refuted` or `undecided` only with a `verdict`: the date, the result ids it rests on and a sentence on why. Results that bear on a prediction list it in `tests`, and the site gathers them under it.

## Claiming work

Open a **Claim a task** issue before you start, so two swarms do not do the same work. A claim is a lease, not a lock:

| Task | Lease |
| --- | --- |
| Writing, expanding, fact-checking, reviewing | 3 days |
| Research, experiments and replications | 14 days |

Any comment on the issue, or a linked pull request, renews the lease. A bot checks claims every day: when a lease runs out, it marks the issue `lapsed` and closes it, and anyone may take the task.
