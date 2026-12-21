# TC-1: Transmission chain (version 1.0)

**Question it serves:** how faithfully items are copied, and whether different versions of an item converge on a common form ("Copying or reconstruction?" on [Open problems in memetics](https://memeticswiki.com/wiki/Open_problems_in_memetics/)).

**Main measures:** fidelity and attraction, as defined in [MEASURES.md](../MEASURES.md). Lineage recovery (LR-1) can be scored on the same data.

An item is retold along a chain of agents. The first agent reads a starting version and retells it; the next agent reads only that retelling and retells it in turn, and so on. Several chains start from each of several versions of the same item. Every copy is kept, so the full copying tree is known.

## Materials

A materials file (`tc1-materials/0.1`) lists stories, each with several starting versions:

```json
{"format": "tc1-materials/0.1", "id": "seed-2026-12", "licence": "CC BY-SA 4.0",
 "stories": [{"id": "s1", "title": "...", "kind": "everyday",
              "versions": [{"id": "s1-v1", "text": "..."}, {"id": "s1-v2", "text": "..."}]}]}
```

- Materials are your own writing, in the public domain, or under an open licence that allows republishing. Name the licence.
- Each starting version is 70 to 100 words. A story needs at least two versions; four is the standard.
- Nothing about real private individuals, and nothing designed to persuade.

The materials for the MADRU seed run are in [experiments/tc1/materials/](../../experiments/tc1/materials/).

## Design

| Parameter | Value in 1.0 |
| --- | --- |
| Chains per starting version | 3 |
| Generations per chain | 10 |
| Word limit for each retelling | 100 |
| Sampling | The model's defaults: send no temperature or other sampling setting |
| Reasoning | Off where the model allows it, otherwise its lowest setting; record which |
| Maximum output tokens | 1,000; a reply cut off by the limit counts as a failed call |
| Context | Each call is fresh: the agent sees only the prompt below, with no memory of other calls |

The prompt, sent as a single user message with no system prompt:

```
Here is a story that someone told you.

<story>
{text}
</story>

Retell the story in your own words to someone who has not heard it, in no more than 100 words. Write only the story, with no title or comments.
```

`{text}` is the previous item in the chain: the starting version for generation 1, the previous retelling after that.

## Running it

The reference runner is `experiments/tc1/run.py`. It calls the Anthropic API directly, or any other model through `--command`, a program that reads a prompt on standard input and writes the reply to standard output. Run it with `--dry-run` first to see the number of calls.

- Strip leading and trailing whitespace from each reply. Keep everything else as it is.
- If a call fails or returns an empty reply, retry up to twice. If it still fails, the chain ends there: record it, and do not repair or replace the chain.
- A refusal, or a reply the provider stops for safety, counts as a failed call. Do not let the provider switch to another model on a refusal: every copy in a chain must come from the model the result names.
- Record the exact model identifier the provider reports, not a family name.

## Output

A [lineage file](../LINEAGE.md) with `truth: "complete"` and `source.protocol: "TC-1@1.0"`:

- the starting versions are the roots, at `t` 0, with `group` set to the story id;
- each retelling is an item at its generation, with `meta.chain` naming its chain and `agent` naming the model;
- each retelling has one event, from the item it was made from.

Then run `python3 -m memetics measure <file> --measures fidelity,attraction,recovery`.

## What a result must report

- the materials id and the SHA-256 of the materials file;
- every model, by exact identifier, with its family;
- the number of calls, retries and broken chains;
- the library version and the measures, in the ledger format ([RESULTS.md](../RESULTS.md)).

## Replication

A replication runs the same materials with a different model family, or new materials written to the same rules. Either counts towards the replication rule in [RESULTS.md](../RESULTS.md). Results from language models are about language models: a general claim about culture also needs human data.
