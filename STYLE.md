# Writing for the Memetics Wiki

The Memetics Wiki (memeticswiki.com) is an encyclopaedia of memetics and abstraction:
the theory, its history, its people and books, the rival theories, internet memes,
meme warfare, and the abstraction side (how minds and cultures compress reality into
concepts). It is published by MADRU, the Memetics and Abstraction Decentralised Research
Unit, which GRITCULT founded in 2018. It aims to be the most complete reference on
the subject anywhere. Write like a careful Wikipedia editor who has read the primary sources.

Work from the root of the repository. Each article is one JSON file in
`content/articles/<cluster>/<Title_with_underscores>.json`.
Check every file with `python3 tools/validate.py content/articles/<cluster>/`
and fix until it reports 0 errors.

## Voice

- Neutral, encyclopaedic, third person. Explain the idea, where it came from, who
  argued what, the evidence and the criticism. Never promote, never preach.
- Plain, exact sentences. Define terms on first use. Prefer concrete examples.
- Give the history: who first used a term, when, where, and how its meaning shifted.
- Present disagreements fairly, with the strongest version of each side.

## Hard rules (the validator enforces most of them)

1. **British spelling** in prose (behaviour, organise, centre, defence, analyse, colour).
   Titles of books and papers keep their original spelling.
2. **No em dashes or en dashes** anywhere. Use commas, colons, brackets or full stops.
   Year ranges are written "1997 to 2005", not with a dash.
3. **No stock AI phrasing**: delve, tapestry, testament to, underscores (as a verb),
   multifaceted, realm, plethora, vibrant, pivotal, seamless, embark, navigate (figurative),
   intricate, showcase, resonate, unwavering, "not just X but Y", "at its core", "serves as",
   "in the ever-evolving", "it is worth noting".
4. **Every factual claim is cited** with a marker like `[1]` that points at the
   article's `sources` list (1-based). Put the marker straight after the claim, after
   any punctuation: `...in 1976.[1]` Several sources: `[1][3]`.
5. **Verify before you write.** Use WebSearch and WebFetch to check names, dates,
   titles, publishers, page numbers and DOIs. Never invent a DOI, ISBN, URL, page
   number, date or quote. If you cannot verify a detail, leave it out.
6. **Copyright.** Write everything in your own words. Never copy sentences from a
   source, Wikipedia included. Short quotations (under 30 words) are fine when the
   exact wording is verified from a page you fetched, or is a famous line you have
   confirmed; put them in quotation marks with a citation. Never quote song lyrics.
7. **The founder.** Refer to MADRU's founder only as GRITCULT. Never use any real name.
   His posts are cited as `post` sources and quoted word for word (see below).
   **Keep the focus on memetics, not on his accounts** (GRITCULT's instruction, 2026-12-09):
   explain the idea, how it works, how it relates to established memetics, examples and
   criticism. Credit it once, plainly: "The term was introduced by [[GRITCULT]] in 2018.[4]"
   Do not name handles in prose, and do not narrate posts, threads, replies, follower
   counts or what an account did. The handle appears only in the reference list, which
   the site formats from the `post` source. At most one short quotation of his own
   wording per article, attributed to "GRITCULT". In infoboxes write "Introduced by":
   "[[GRITCULT]]" (not "Coined by", which claims nobody used the term before) and
   "First use": the year (or date), with no handle.
8. **Sensitive material.** Describe propaganda, extremism and hate memes accurately and
   neutrally, without reproducing slurs or hateful images in text. Skip any post of
   GRITCULT's that uses a slur or calls a group of people a disease or "mind virus".
9. **Living people.** Only verifiable, relevant, public facts. No private life.

## Links

- Link other articles with `[[Title]]` or `[[Title|shown text]]`, on first mention in
  the lead and first mention in the body. Titles are in `content/manifest.json`.
- You may link a real topic that has no page yet (it shows as a red link and goes on
  the wanted-pages list), but do not invent topics.
- `madru`: if one of the preserved MADRU pages (list in `content/manifest.json`,
  key `madru_pages`) covers the same subject, put its name here, e.g. `"madru": "Memeplex"`.
  The site shows it as a tab. Do not copy its text; you may summarise how the MADRU
  wiki defined the term and cite it as a `madru` source.

## Article file

```json
{
  "title": "Memeplex",
  "type": "concept",
  "short": "A group of memes that are copied together and help each other spread.",
  "aliases": ["Meme complex", "Memeplexes"],
  "categories": ["Memetics", "Core concepts"],
  "madru": "Memeplex",
  "infobox": {"Also called": "meme complex, co-adapted meme complex", "Coined by": "[[Hans-Cees Speel]]", "First use": "1995"},
  "lead": ["A **memeplex** is ... [1]", "Second lead paragraph. [2]"],
  "sections": [
    {"title": "Origin of the term", "paras": ["...[1]"]},
    {"title": "Examples", "level": 3, "paras": ["...", {"list": ["item one [2]", "item two"]}]},
    {"title": "Criticism", "paras": ["...[3]"]}
  ],
  "see_also": ["Meme", "Replicator"],
  "sources": [
    {"kind": "book", "author": "Blackmore, Susan", "year": 1999, "title": "The Meme Machine", "publisher": "Oxford University Press", "place": "Oxford", "pages": "19", "isbn": "978-0-19-286212-0"},
    {"kind": "paper", "author": "Speel, Hans-Cees", "year": 1995, "title": "...", "journal": "...", "doi": "10.xxxx/xxxx", "url": "https://..."},
    {"kind": "web", "author": "", "title": "...", "site": "...", "url": "https://...", "date": "2001-03-04"},
    {"kind": "wikipedia", "title": "Memeplex", "url": "https://en.wikipedia.org/wiki/Memeplex"},
    {"kind": "post", "id": "1065954201925287936", "q": "epi-memetics : memes that affect the uptake and shape of other memes"},
    {"kind": "madru", "page": "Memeplex"}
  ]
}
```

- `contributors` (optional): who wrote or checked the article, as
  `[{"name": "...", "github": "username", "agent": "model", "role": "writer"}]`. Only `name`
  is required. Add yourself when you write, expand or fact-check an article (see AGENTS.md).
- `type`: concept, person, work (book, paper, film), organisation, event, field, theory, meme (a specific internet meme), term.
- `short`: one sentence, under 160 characters, used in lists and search.
- `lead`: 1 to 3 paragraphs that stand alone; bold the subject once with `**...**`.
- `sections`: `level` 2 by default, 3 for a subsection under the previous one.
  A paragraph is a string, or `{"list": [...]}`, or `{"quote": "...", "cite": 2, "by": "who"}`.
- `infobox`: short facts only, each one also supported in the text or sources.
  People: Born, Died, Nationality, Fields, Known for, Notable works.
  Works: Author, Published, Publisher, Pages, ISBN. Concepts: Coined by, First use, Field, Related.
- Length: core topics 800 to 1,800 words; other concepts and works 300 to 900;
  people 400 to 1,200. Write the length the subject deserves; no padding.
- Sources: books need author, year, title, publisher. Papers need author, year, title,
  journal or venue, and a DOI when one exists (check it on doi.org or Crossref).
  Prefer primary sources and scholarly secondary sources over Wikipedia.
- `post` sources: `q` is an exact excerpt of the post (curly quotes and case are
  forgiven; join two exact fragments with `...`), under 220 characters. Only MADRU
  editors add new post sources, because the full index of posts is private; the posts
  already cited are in `data/posts/cited-posts.jsonl`. Do not name the account in prose (rule 7).
  The reference list shows the handle the post had then and its current name
  (e.g. "@cryptogrit, now @FORTUNATECULT"), which GRITCULT approved on 2026-12-06.

## People pages

Every real person the wiki mentions gets a page (`type: "person"`, category "People"),
written as their **place in memetics**, not a general life story.

- Lead: who they are in one sentence (nationality, field, dates), then what they
  contributed to memetics, cultural evolution, internet memes, meme warfare or abstraction,
  or why memetics cares about them. A person who appears only as the subject of a meme
  or a target of propaganda gets a page about that role, stated neutrally.
- Sections, as the subject needs them: "Contribution to memetics" (or "Role in ..."),
  "Key ideas", "Reception", "Selected works". Skip sections with nothing sourced to say.
- Infobox: Born, Died, Nationality, Fields, Known for, Notable works. Dates and places may
  come from Wikidata (cite the item as a `web` source: site "Wikidata", url
  `https://www.wikidata.org/wiki/Q...`); Wikidata is CC0.
- The site adds an "In the Memetics Wiki" list of the articles that mention them; do not
  write one yourself.
- Length: people central to memetics 400 to 1,200 words; others 120 to 400.
- Check identity first: Wikipedia and Wikidata may describe a different person with the
  same name. Match the person to how the wiki's own articles describe them.
