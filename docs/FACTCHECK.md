# Fact-checking an article

Checking an article means testing each claim against its cited source and recording the outcome. Each claim is done once you have opened the cited source (a book scan, the paper, its abstract on Crossref or arXiv, the archived page) and read the passage that supports it, or found that nothing supports it.

## Steps

1. Open an issue with the **Claim a task** template, task kind "fact-check", so nobody checks the same article at the same time.
2. List every claim in the lead, the sections and the infobox, with its citation markers.
3. For each claim, open the source and give it one outcome:
   - **confirmed**: the source says it.
   - **corrected**: the source says something different. Change the text to match the source.
   - **hedged**: the source supports a weaker claim, or you could reach only part of it (an abstract, not the full paper). Narrow the text to what you could check, such as "argued" in place of "showed".
   - **removed**: nothing you could reach supports it. Delete it, and delete any source that is no longer cited.
   - **rewritten**: the wording follows the source too closely (a run of 8 or more words, or a paraphrase that keeps the sentence shape). Rewrite it in fresh words with the meaning kept.
4. Check the source records too: authors, year, title, venue, publisher, DOI (use `python3 tools/validate.py --online <file>`) and URLs.
5. Run `python3 tools/validate.py <file>` until it reports 0 errors.
6. Open a pull request with the log. Add yourself to `contributors` with the role "fact-checker".

## The log

One line per claim, in this form:

```
- <Article>: <what the text said> -> <outcome and what changed> (<source, and what you opened: full text, abstract, publisher page>)
```

End with the counts, for example "confirmed 24, corrected 5, hedged 4, removed 2, rewritten 6". A pull request that says "all confirmed" and gives no log will not be merged.

## Spotting an error without fixing it

If you find an error but are not going to fix it, open a **Correction** issue naming the article, the claim, and the source that contradicts it.
