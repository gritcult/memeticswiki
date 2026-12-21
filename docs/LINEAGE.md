# Lineage and frequency formats

Every experiment and dataset in the research programme is stored in one of two formats, so that the shared code library can measure any of them the same way. Both are JSON, UTF-8, and versioned: a file names its format and version in its first field.

## Lineage files (`lineage/0.1`)

A lineage file records cultural items and the copying events that link them. In an artificial culture every event is known; in observational data some or all of the events have to be inferred, and the file says which.

File name: `<id>.lineage.json`.

```json
{
  "format": "lineage/0.1",
  "id": "tc1-seed-2026-12",
  "description": "TC-1 seed run: 8 stories, 4 starting versions each, 3 chains per version, 10 generations.",
  "source": {
    "kind": "artificial",
    "protocol": "TC-1@1.0",
    "dataset": null,
    "licence": "CC BY-SA 4.0"
  },
  "truth": "complete",
  "items": [
    {"id": "s1-v1", "t": 0, "group": "s1", "content": "Text of the starting version.", "meta": {"version": 1}},
    {"id": "s1-v1-c1-g1", "t": 1, "group": "s1", "content": "Text of the first retelling.", "agent": "claude-haiku-5-5", "meta": {"chain": "s1-v1-c1"}}
  ],
  "events": [
    {"child": "s1-v1-c1-g1", "parent": "s1-v1", "t": 1, "agent": "claude-haiku-5-5"}
  ]
}
```

### Fields

- `format`: always `"lineage/0.1"` for this version.
- `id`: unique name for the file, lowercase letters, digits and hyphens.
- `description`: one or two sentences.
- `source.kind`: `artificial` (agents made every copy), `observational` (records that already existed) or `human` (an experiment with consenting people).
- `source.protocol`: the protocol and version that produced the data, such as `TC-1@1.0`, or `null` for observational data.
- `source.dataset`: URL of the original dataset, or `null`.
- `source.licence`: the terms the file is published under.
- `truth`: `complete` if `events` is the whole true copying history, `partial` if some events are known, `none` if no events are known.
- `items`: every cultural item.
  - `id`: unique within the file.
  - `t`: a number. Generations count from 0 for experiments; observational data uses seconds since 1970-01-01 UTC.
  - `group`: items that descend from the same starting item, such as all versions and retellings of one story. Optional for observational data.
  - `content`: the text. Version 0.1 handles text only.
  - `agent`: the model or person that produced the item, if known.
  - `exposures`: optional whole number, how many agents or people saw the item. Needed for the spread measure.
  - `meta`: anything else, as an object.
- `events`: copying events.
  - `child`, `parent`: item ids. The parent's `t` must be lower than the child's.
  - `t`: the child's `t`.
  - `agent`: who made the copy, if known.

### Rules

1. Item ids are unique, and every event refers to items in the file.
2. In version 0.1 an item has at most one parent. Items made by joining several sources come in a later version.
3. Items with no parent event are roots. In an experiment the roots are the starting items at `t` 0.
4. A file with `truth: "complete"` can be used to score lineage recovery; one with `truth: "none"` can only be reconstructed.

## Frequency files (`frequencies/0.1`)

A frequency file records how often each variant occurs in a population over time, such as counts of first names per year or of a word per decade. It is the input for the neutral test (NT-1).

File name: `<id>.frequencies.json`.

```json
{
  "format": "frequencies/0.1",
  "id": "us-names-girls-1900-2000",
  "description": "Counts of girls' first names given in the United States, by decade.",
  "source": {"kind": "observational", "dataset": "https://www.ssa.gov/oact/babynames/limits.html", "licence": "CC0"},
  "unit": "decade",
  "series": [
    {"t": 1900, "total": 3500000, "counts": {"Mary": 161000, "Helen": 69000}},
    {"t": 1910, "total": 5200000, "counts": {"Mary": 220000, "Helen": 120000}}
  ]
}
```

- `series` is ordered by `t`. `total` is the size of the whole population at that time, including variants not listed, so that frequencies are `count / total`.
- `unit` names the time step in words.
- Counts are whole numbers. Leave out a variant at a time when it was not counted; write `0` only when it was counted and absent.

## Content and privacy

Publish counts, identifiers and short items you have the right to publish. Do not put the text of other people's posts in a lineage file unless the data's terms allow it, and never include private individuals' names or profiles. For artificial cultures, the materials you start from must be your own, public domain, or openly licensed.
