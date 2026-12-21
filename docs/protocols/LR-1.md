# LR-1: Lineage recovery (version 1.0)

**Question it serves:** can the copying history of a culture be rebuilt from the copies alone ("Can cultural lineages be traced?" on [Open problems in memetics](https://memeticswiki.com/wiki/Open_problems_in_memetics/)). If it can, the methods can be trusted on human culture, where the true history is unknown.

**Main measure:** lineage recovery, as defined in [MEASURES.md](../MEASURES.md): accuracy, chance and lift.

## Data

Any [lineage file](../LINEAGE.md) with `truth: "complete"`. Artificial cultures (TC-1 and later NC-1) give these for free. Public test sets are in [data/testsets/](../../data/testsets/), with their answers, for building and checking methods.

MADRU also holds hidden test sets whose answers are not published, replaced each season, for the benchmark leaderboards from Phase 2. Do not train or tune a method on anything you were not given.

## The task

A method receives the file with its `events` removed: only the items, with their `t`, `group` and `content`. It returns a parents file:

```json
{"format": "parents/0.1", "lineage": "tc1-seed-2026-12", "method": "nearest-earlier",
 "parents": {"s1-v1-c1-g1": "s1-v1", "s1-v1": null}}
```

Every item gets an entry: a parent id, or `null` for an item the method thinks has no parent. A parent must be in the same group (if the file has groups) and earlier in `t`.

## Scoring

```
python3 -m memetics recover <lineage file> --method nearest-earlier --out parents.json
python3 -m memetics score <lineage file> parents.json
```

The score reports accuracy, chance and lift with intervals. Every result reports the baseline (`nearest-earlier`) on the same file beside the new method.

## Rules for methods

- The method uses only what the stripped file contains. No reading of `events`, `meta` fields that name chains, or item ids that encode the answer. Before scoring, run `python3 -m memetics strip <file>`, which removes events and `meta` and renames items at random, and keep the mapping it writes. The mapping is the answer key: whoever runs a method must not see it, so the person who strips the file keeps it until the method's output is in.
- Publish the method's code. A method that cannot be rerun cannot enter the ledger.
- Report results per file and pooled, never only the best file.
