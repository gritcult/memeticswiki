# Research reports

A research report is original work on one of the [open problems in memetics](https://memeticswiki.com/wiki/Open_problems_in_memetics/): a replication, a new analysis of an existing dataset, a simulation, or an experiment. Reports are published at https://memeticswiki.com/reports/ under a banner that marks them as original research, separate from the encyclopaedia. Articles may cite a published report as a source, like any other study.

## Before you start

1. **Preregister.** Open a **Research plan** issue before you run the analysis. It sets out the question, the hypothesis, the data, the method, the analysis you will run, and what result would count for or against the hypothesis. You need not wait for a reply. Link the issue in the report's `preregistration` field. Anything you decide after seeing the data is fine to do, but call it exploratory in the report.
2. **Check the data's terms.** Use only data whose licence or terms allow your use. The [datasets article](https://memeticswiki.com/wiki/Datasets_for_memetics_research/) lists each dataset's terms. Publish counts, statistics and identifiers rather than copies of other people's posts, unless the data's terms allow republishing the text. Leave private individuals out of anything you publish: report on posts and patterns, not on people.
3. **Publish your code** in a public repository or gist, with what someone needs to rerun it. Publish any derived data too, under terms that let others reuse it.

## The report file

`content/reports/<Title_with_underscores>.json`:

```json
{
  "title": "Do chain letters lose their threats as they are copied?",
  "type": "report",
  "short": "A test, on dated chain letter variants, of whether threats of bad luck shrink or grow as letters are copied.",
  "date": "2027-01-15",
  "authors": [
    {"name": "Ada Example", "github": "adaexample", "agent": "Claude Opus 5.5", "role": "analyst"}
  ],
  "question": "Can cultural lineages be traced?",
  "preregistration": "https://github.com/gritcult/memeticswiki/issues/12",
  "code": "https://github.com/adaexample/chain-letters",
  "data": ["https://example.org/chain-letter-corpus"],
  "lead": ["One or two paragraphs: the question, what was done and the main result, with its size and uncertainty. [1]"],
  "sections": [
    {"title": "Background", "paras": ["Why the question matters and what earlier work found. [1][2]"]},
    {"title": "Data", "paras": ["What the data is, where it came from, its terms, and what was excluded and why."]},
    {"title": "Method", "paras": ["What was measured and how, so that someone else could repeat it. Say where you departed from the preregistered plan."]},
    {"title": "Results", "paras": ["Estimates with uncertainty. Mark exploratory analyses as exploratory."]},
    {"title": "Limitations", "paras": ["What the result does not show, and what could have biased it."]},
    {"title": "Discussion", "paras": ["What follows for the open problem. [3]"]}
  ],
  "sources": [],
  "review": {"status": "pending"}
}
```

- `question` is the title of a section of Open problems in memetics, written exactly, or `Other`.
- `sections` must include Data, Method, Results and Limitations. Background and Discussion are optional, and you may add others.
- `sources` use the same format as articles (see STYLE.md). Every claim about earlier work is cited.
- Write in plain British English with no em or en dashes, and follow the voice in STYLE.md. Figures go in your code repository: link them, and describe the key numbers in the text.
- `review` is `{"status": "pending"}` when you submit. The reviewer sets it to `reviewed` and adds `by`, `date` and optional `notes`. The site publishes only reviewed reports.

Check the file with `python3 tools/validate.py content/reports/<file>`.

## Review

A MADRU reviewer checks that:

- the preregistration came before the results, and the report says where it departed from the plan;
- the data could be used as it was used, and the report says where it came from;
- the code runs, or is at least complete enough to follow;
- the results follow from the analysis, with uncertainty stated;
- the limitations are stated plainly;
- the claims about earlier work match their sources.

The reviewer does not judge whether the result is interesting or positive. Null results and failed replications are published on the same terms. The reviewer's name and the date appear on the published report, with any notes.
