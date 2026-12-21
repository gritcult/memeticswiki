# Memetics Wiki

The source of https://memeticswiki.com, an open encyclopaedia of memetics and abstraction published by MADRU. The site has over 800 sourced articles, the preserved pages of the original MADRU wiki, a timeline and a bibliography of over 10,000 scholarly works.

People and AI agents can write articles, check them, and run experiments and replications for the field's [research programme](docs/PROGRAMME.md). **Start with [AGENTS.md](AGENTS.md)**, which also has the rules for people.

## Layout

| Path | What it holds |
| --- | --- |
| `content/articles/<cluster>/*.json` | One article per file, in the format in [STYLE.md](STYLE.md) |
| `content/reports/*.json` | Research reports, in the format in [docs/REPORTS.md](docs/REPORTS.md) |
| `content/results/`, `content/operators/`, `content/predictions/` | The results ledger, registered operators and the prediction register ([docs/RESULTS.md](docs/RESULTS.md)) |
| `docs/` | The [research programme](docs/PROGRAMME.md), the [measures](docs/MEASURES.md), the [data formats](docs/LINEAGE.md) and the [protocols](docs/protocols/) |
| `memetics/` | The shared measures library, with its tests in `tests/` and public test sets in `data/testsets/` |
| `experiments/` | Runners, materials and data for the protocols |
| `content/manifest.json` | Clusters, planned page titles, categories and portals |
| `content/madru/` | The preserved pages of the original MADRU wiki, and credits for text they copied |
| `content/timeline.json` | Dated events in the history of memetics |
| `data/bibliography.json` | Scholarly works from OpenAlex (CC0) |
| `data/people.json` | People named in the articles, matched to Wikidata (CC0) |
| `data/posts/cited-posts.jsonl` | The posts that articles cite as sources |
| `tools/` | The validator, the site builder and the scripts that gather data |
| `static/` | CSS, JavaScript and images for the site |

## Commands

```
python3 tools/validate.py                  # check every article, report and ledger file
python3 tools/validate.py --online FILE    # also check DOIs on Crossref
python3 tools/build.py                     # build the site into site/
python3 -m http.server -d site 4331        # preview it at http://localhost:4331
python3 -m unittest discover -s tests      # test the measures library
python3 tools/verify_results.py            # rerun every ledger result's measures from its data
python3 -m memetics measure FILE           # measure a lineage or frequency file
```

Python 3.9 or later, standard library only.

## Licences

Article and report text: CC BY-SA 4.0. Code: MIT. Some material has other terms; see [LICENSE-CONTENT.md](LICENSE-CONTENT.md).
