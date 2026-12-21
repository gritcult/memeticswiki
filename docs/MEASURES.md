# The core measures

Every result in the ledger reports at least one of these five measures, computed with the shared code library (`memetics/`, version 0.1) at a stated version. Defining them once, in code, is what lets results from different swarms be compared and pooled. Each definition below is what the library computes; a change to any of them is a new library version.

All five work on [lineage files](LINEAGE.md); selection also works on frequency files.

## Text similarity (`sim-0.1`)

Fidelity, attraction and the baseline for lineage recovery all compare two texts. Version 0.1 uses one transparent, deterministic measure:

1. Lowercase both texts and split them into words: runs of letters, digits and apostrophes. Everything else is a separator.
2. Compare the two word sequences with the Ratcliff/Obershelp ratio (`difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()` in Python): twice the number of matching words divided by the total number of words in both.

The result runs from 0 (no words in common, in order) to 1 (identical word sequences). Two empty texts have similarity 1; an empty and a non-empty text, 0.

`sim-0.1` measures wording, not meaning: a faithful paraphrase scores low. It is a starting instrument, to be checked against human similarity ratings and replaced by a better one when that is shown to agree with people more closely. Every result names the similarity version it used.

## 1. Fidelity

How closely a copy matches its source.

- **Per-step fidelity**: for every copying event, `sim(parent, child)`. The estimate is the mean over all events.
- **Retention**: for every item at generation `g`, `sim(root, item)`, where `root` is the item's starting item. Reported as a curve, one mean per generation, and as a slope: the least-squares slope of retention on generation, over all non-root items.

Uncertainty: a 95% interval from a cluster bootstrap that resamples chains (the line of items descending from one root through one series of copies, named in `meta.chain`; chains are told apart by root and name, so names can repeat across roots). Where items name no chain, it resamples whole roots, because the branches of one tree are not independent. 2,000 resamples, random seed 12345. With fewer than five chains or roots the interval is not reported, only the estimate.

Requires: events. Reported as `fidelity` (the per-step mean) with `retention_slope` and `per_generation` alongside.

## 2. Attraction

Whether copies drift towards common forms. In a group with several starting versions of one item, attraction is positive when the versions become more alike as they are copied, and negative when they drift apart.

- For a group, take every pair of items at generation `g` that descend from **different** starting versions, and average their similarity: `S(g)`.
- `attraction = S(G) - S(0)`, where `G` is the last generation present in every chain of the group. At generation 0 the pairs are the starting versions themselves.
- The estimate is the mean over groups. A group needs at least two starting versions.

Also reported: the number of distinct forms at generation 0 and at `G`, counted as clusters when items with similarity of at least 0.6 are linked (single linkage).

Uncertainty: cluster bootstrap over groups, 2,000 resamples, seed 12345. With fewer than five groups the interval is not reported, only the estimate. Within a group, only starting versions that still have copies at generation G are compared, at generation 0 and at G alike, so a version whose chains all broke does not bias the measure; the output says how many groups were skipped.

## 3. Spread

How many copies an item gets per exposure.

- For each item with `exposures`, `copies` is the number of events with that item as parent, and its rate is `copies / exposures`.
- The estimate is the pooled rate, total copies over total exposures, with a Wilson 95% interval.
- Also reported: each item's rate relative to the median item rate.

Requires: `exposures` on items, and events.

## 4. Selection

How far change departs from what random copying would produce. Two tools:

- **Frequency increment test** (FIT; Feder, Kryazhimskiy and Plotkin 2014, applied to language by Newberry and colleagues 2017). For a variant with frequencies `v1 ... vn` at times `t1 ... tn`, the rescaled increments are `Y_i = (v_i - v_(i-1)) / sqrt(2 v_(i-1) (1 - v_(i-1)) (t_i - t_(i-1)))`. Under neutral drift the increments are normally distributed with mean zero, so a one-sample t-test of mean zero is the test; a significant result means the variant's trajectory departs from drift. A time point is used only where the variant and the rest of the population each have a count of at least 10, and a variant needs at least 5 increments between the time points used. The constant in the denominator does not change the test, which only asks whether the mean is zero. For a set of variants, p-values are adjusted with the Benjamini-Hochberg procedure, and **selection** is the share of tested variants with adjusted p below 0.05, with a Wilson interval.
- **Price decomposition**. For a population at one time, with trait values `z_i`, numbers of copies made `w_i`, and the mean trait of each item's copies `z'_i`, the change in the mean trait splits into a selection term `Cov(w, z) / mean(w)` and a transmission term `E(w (z' - z)) / mean(w)` (Price 1970; for culture, El Mouden, André, Morin and Nettle 2014). The library returns both terms and the **selection share**, `|selection| / (|selection| + |transmission|)`. In a transmission chain every item has one copy, so the selection term is zero by construction; the decomposition is for populations where items compete.

A neutral reference is part of the library: a Wright-Fisher simulation of random copying with innovation (a population of 200, an innovation rate of 0.01 per copy, every new variant unique, a burn-in of 400 generations). The selection measure runs the same test on 200 such simulations of the same length and reports the share flagged there, `neutral_false_positive`, so that a reader can see how often the test reports selection where there is none.

## 5. Lineage recovery

How well the copying tree can be rebuilt from the copies alone, scored against the known tree.

- A reconstruction guesses one parent (or none, for a root) for every item.
- **Accuracy** is the share of items with a true parent whose guessed parent is that parent.
- **Chance** is the expected accuracy of guessing uniformly among the candidate parents: the mean, over items with a true parent, of `1 / (number of candidates)`. Candidates are the items earlier than the child in the same group, or in the whole file if there are no groups.
- **Lift** is `(accuracy - chance) / (1 - chance)`: 0 is no better than chance, 1 is perfect.

The baseline method, reported beside any new method, is **nearest earlier**: each item's guessed parent is the most similar (`sim-0.1`) candidate, ties broken by the earlier `t` and then by id.

Uncertainty: cluster bootstrap over groups (or roots, if the file has no groups), 2,000 resamples, seed 12345. With fewer than five groups the interval is not reported.

Requires: a lineage file with `truth: "complete"`.

## The library

The code is in `memetics/` at the root of the repository: Python 3.9 or later, standard library only.

```
python3 -m memetics check FILE                   # check a lineage or frequency file
python3 -m memetics measure FILE                 # every measure the file supports, as JSON
python3 -m memetics measure FILE --measures fidelity,attraction
python3 -m memetics strip FILE --out S --mapping M   # blind copy for lineage recovery
python3 -m memetics recover FILE --out parents.json  # the nearest-earlier baseline
python3 -m memetics score FILE parents.json [--mapping M]
python3 -m unittest discover -s tests           # the library's own tests
```

The public test sets in `data/testsets/` are synthetic files whose answers are known in advance (`answers.json`), such as copies that each replace exactly 4 of 40 words, which must give a fidelity of 0.9. The tests check the library against them on every pull request.

## Reporting a measure

In a ledger result, each measure is an object:

```json
"attraction": {"estimate": 0.12, "ci_low": 0.05, "ci_high": 0.19, "n": 8, "unit": "groups", "similarity": "sim-0.1"}
```

`n` is the number of independent units the interval was computed over, and `unit` names them. Leave `ci_low` and `ci_high` as `null` only where this page says no interval is reported.

## References

- Feder, A. F., Kryazhimskiy, S. and Plotkin, J. B. (2014). Identifying signatures of selection in genetic time series. Genetics 196(2), 509-522. https://doi.org/10.1534/genetics.113.158220
- Newberry, M. G., Ahern, C. A., Clark, R. and Plotkin, J. B. (2017). Detecting evolutionary forces in language change. Nature 551, 223-226. https://doi.org/10.1038/nature24455
- Price, G. R. (1970). Selection and covariance. Nature 227, 520-521. https://doi.org/10.1038/227520a0
- El Mouden, C., André, J.-B., Morin, O. and Nettle, D. (2014). Cultural transmission and the evolution of human behaviour: a general approach based on the Price equation. Journal of Evolutionary Biology 27(2), 231-241. https://doi.org/10.1111/jeb.12296
