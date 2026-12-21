# NT-1: Neutral test (version 1.0)

**Question it serves:** does anything more than random copying shape which variants become common ("Selection, drift and fitness" on [Open problems in memetics](https://memeticswiki.com/wiki/Open_problems_in_memetics/)).

**Main measure:** selection, as defined in [MEASURES.md](../MEASURES.md).

Random copying with occasional innovation, the neutral model, already produces striking patterns, such as the long-tailed popularity of baby names. NT-1 asks, for real frequency data, whether the way particular variants rise and fall departs from what that model would produce.

## Data

A [frequency file](../LINEAGE.md#frequency-files-frequencies01): counts of each variant in a population, at a series of times. Good candidates are listed in the [Datasets](https://memeticswiki.com/wiki/Datasets_for_memetics_research/) article, with their terms. Use only data whose terms allow it.

- At least 6 time points.
- Use the counts as published. If you bin time (for example years into decades), say so and bin before looking at the results.
- State which variants you test before you test them: all variants that pass the library's rules (below), or a set you name in the preregistration.

## Analysis

Run `python3 -m memetics measure <file> --measures selection`. The library applies the frequency increment test of Feder, Kryazhimskiy and Plotkin (2014), as used for language by Newberry and colleagues (2017), to each variant:

- a time point is used only where the variant, and the rest of the population, each have a count of at least 10;
- a variant needs at least 5 increments after that, or it is not tested;
- p-values are adjusted for the number of variants tested (Benjamini-Hochberg), and a variant counts as departing from drift at an adjusted p below 0.05.

The library also runs the same test on 200 neutral series of the same length, simulated by random copying with innovation, and reports the share flagged there. That is the false-positive rate on data where there is no selection by construction. A result is only interesting where the share for the real data is clearly above it.

## What a result must report

- the dataset, its URL, its terms and the SHA-256 of the frequency file you analysed;
- how many variants were tested and how many were excluded by the rules above;
- the share departing from drift, with its interval, beside the neutral false-positive rate;
- the variants that depart most, by name, where the data's terms allow naming them.

## Limits

The test asks whether a trajectory is consistent with drift, not why it is not. A variant can depart from drift because of content, prestige, conformity, outside events or a change in how the data were collected. The test is weak with few time points or small counts. Say so in the result.
