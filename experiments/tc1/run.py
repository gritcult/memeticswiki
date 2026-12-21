"""Reference runner for TC-1, the transmission chain protocol (docs/protocols/TC-1.md).

    python3 experiments/tc1/run.py --materials experiments/tc1/materials/seed-2026-12.json \
        --model claude-haiku-5-5 --dry-run                       # count calls and estimate the cost
    python3 experiments/tc1/run.py --materials ... --model claude-haiku-5-5
    python3 experiments/tc1/run.py --materials ... --command "my-model-cli" --model my-model --family other

Claude models are called with the official Anthropic SDK (pip install anthropic), which reads
credentials from `ant auth login` or ANTHROPIC_API_KEY. Any other model runs through --command:
a program that reads the prompt on standard input and writes the reply to standard output.

The run is resumable: finished calls are kept in <out>.calls.jsonl, and rerunning the same
command skips them. The output is a lineage file (docs/LINEAGE.md) plus <out>.run.json, the
record of the run that a ledger result must report.
"""
import argparse
import concurrent.futures
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
import threading

PROTOCOL = "TC-1@1.0"
CHAINS, GENERATIONS, WORD_LIMIT, MAX_TOKENS, RETRIES = 3, 10, 100, 1000, 2
PROMPT = ("Here is a story that someone told you.\n\n<story>\n{text}\n</story>\n\n"
          f"Retell the story in your own words to someone who has not heard it, in no more than {WORD_LIMIT} words. "
          "Write only the story, with no title or comments.")
# US dollars per million tokens, input and output, from Anthropic's published prices (November 2026).
# Check current prices before a large run.
PRICES = {"claude-haiku-5-5": (0.10, 0.50), "claude-sonnet-5-5": (2.00, 10.00), "claude-opus-5-5": (4.00, 20.00)}
TOKENS_PER_WORD = 1.4


def reasoning_setting(model):
    """TC-1: reasoning off where the model allows it, otherwise its lowest setting."""
    if model.startswith("claude-haiku-5-5"):
        return {"thinking": {"type": "disabled"}}, "thinking disabled"
    if model.startswith("claude-sonnet-5-5"):
        return {"thinking": {"type": "between_tools"}}, "thinking off (between_tools)"
    if model.startswith("claude-opus-5-5"):
        return {"output_config": {"effort": "low"}}, "thinking cannot be turned off; effort low"
    return {}, "model default"


class Anthropic:
    def __init__(self, model):
        try:
            import anthropic
        except ImportError:
            sys.exit("The Anthropic backend needs the SDK: pip install anthropic")
        self.anthropic = anthropic
        self.client = anthropic.Anthropic()
        self.model = model
        self.extra, self.setting = reasoning_setting(model)

    def __call__(self, prompt):
        """Returns (text or None, reported model, note)."""
        try:
            r = self.client.messages.create(model=self.model, max_tokens=MAX_TOKENS,
                                            messages=[{"role": "user", "content": prompt}], **self.extra)
        except self.anthropic.APIConnectionError as e:
            return None, self.model, f"transient error: {type(e).__name__}"
        except self.anthropic.APIStatusError as e:
            if e.status_code in (408, 409, 429) or e.status_code >= 500:  # rate limits, overload (529), server errors
                return None, self.model, f"transient error {e.status_code}"
            raise SystemExit(f"API error {e.status_code}: {e.message}")
        text = "".join(b.text for b in r.content if b.type == "text").strip()
        if r.stop_reason != "end_turn" or not text:
            return None, r.model, f"stop_reason {r.stop_reason}"
        return text, r.model, ""


class Command:
    def __init__(self, cmd, model):
        self.cmd, self.model, self.setting = cmd, model, "set by the command"

    def __call__(self, prompt):
        try:
            p = subprocess.run(self.cmd, shell=True, input=prompt, capture_output=True, text=True, timeout=300)
        except subprocess.TimeoutExpired:
            return None, self.model, "timed out"
        text = p.stdout.strip()
        if p.returncode != 0 or not text:
            return None, self.model, f"exit {p.returncode}: {p.stderr.strip()[:200]}"
        return text, self.model, ""


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def estimate(materials, chains, generations, model):
    calls = sum(len(s["versions"]) for s in materials["stories"]) * chains * generations
    words_in = len(PROMPT.split()) + WORD_LIMIT
    tin = calls * words_in * TOKENS_PER_WORD
    tout = calls * WORD_LIMIT * TOKENS_PER_WORD
    price = PRICES.get(model)
    cost = (tin * price[0] + tout * price[1]) / 1e6 if price else None
    return calls, int(tin), int(tout), cost


def main():
    ap = argparse.ArgumentParser(description="Run TC-1 transmission chains.")
    ap.add_argument("--materials", required=True)
    ap.add_argument("--model", required=True, help="the model id; with --command, the name to record")
    ap.add_argument("--family", help="the organisation that trained the model (anthropic for Claude)")
    ap.add_argument("--command", help="a program that reads a prompt on stdin and prints the reply")
    ap.add_argument("--out", help="lineage file to write (default experiments/tc1/runs/tc1-<materials>-<model>.lineage.json)")
    ap.add_argument("--workers", type=int, default=4, help="chains run in parallel")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    raw = open(a.materials, "rb").read()
    materials = json.loads(raw)
    if materials.get("format") != "tc1-materials/0.1":
        sys.exit("materials must be tc1-materials/0.1")
    family = a.family or ("anthropic" if a.model.startswith("claude-") and not a.command else None)
    if not family:
        sys.exit("give --family: the organisation that trained the model")
    calls, tin, tout, cost = estimate(materials, CHAINS, GENERATIONS, a.model)
    print(f"{len(materials['stories'])} stories, {calls} calls; about {tin:,} input and {tout:,} output tokens"
          + (f"; about ${cost:.2f} at list prices" if cost is not None else ""))
    if a.dry_run:
        return

    rid = f"tc1-{materials['id']}-{slug(a.model)}"
    out = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), "runs", f"{rid}.lineage.json")
    if not out.endswith(".lineage.json"):
        sys.exit("--out must end in .lineage.json (the run record and call log are written beside it)")
    base = out[:-len(".lineage.json")]
    log, record_path = base + ".calls.jsonl", base + ".run.json"
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    header = {"header": True, "protocol": PROTOCOL, "model": a.model, "materials_sha256": hashlib.sha256(raw).hexdigest()}
    done = {}
    if os.path.exists(log):
        lines = [json.loads(line) for line in open(log, encoding="utf-8") if line.strip()]
        if not lines or lines[0] != header:
            sys.exit(f"{log} is from a different run (model, materials or protocol): move it away or choose another --out")
        for c in lines[1:]:
            done[c["id"]] = c
    else:
        with open(log, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(header) + "\n")
    call = Command(a.command, a.model) if a.command else Anthropic(a.model)
    lock = threading.Lock()
    started = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")

    def run_chain(story, version, c):
        chain = f"{version['id']}-c{c}"
        prev_id, text = version["id"], version["text"]
        for g in range(1, GENERATIONS + 1):
            iid = f"{chain}-g{g}"
            if iid in done:
                if done[iid].get("failed"):
                    return
                prev_id, text = iid, done[iid]["content"]
                continue
            reply, reported, notes, attempts = None, a.model, [], 0
            for _attempt in range(1 + RETRIES):
                attempts += 1
                reply, reported, note = call(PROMPT.format(text=text))
                if reply:
                    break
                notes.append(note)
            rec = {"id": iid, "parent": prev_id, "t": g, "group": story["id"], "chain": chain, "model": reported,
                   "attempts": attempts, "notes": notes}
            if reply:
                rec["content"] = reply
            else:
                rec["failed"] = True
            with lock:
                done[iid] = rec
                with open(log, "a", encoding="utf-8") as fh:
                    fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            if not reply:
                print(f"  chain {chain} broke at generation {g}: {notes[-1] if notes else ''}")
                return
            prev_id, text = iid, reply

    jobs = [(s, v, c) for s in materials["stories"] for v in s["versions"] for c in range(1, CHAINS + 1)]
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as ex:
        for k, _ in enumerate(ex.map(lambda j: run_chain(*j), jobs), 1):
            if k % 12 == 0 or k == len(jobs):
                print(f"  {k}/{len(jobs)} chains")

    items, events = [], []
    for s in materials["stories"]:
        for v in s["versions"]:
            items.append({"id": v["id"], "t": 0, "group": s["id"], "content": v["text"],
                          "meta": {"version": v["id"], "kind": s.get("kind")}})
    ok = sorted((r for r in done.values() if not r.get("failed")), key=lambda r: (r["group"], r["chain"], r["t"]))
    for r in ok:
        items.append({"id": r["id"], "t": r["t"], "group": r["group"], "content": r["content"], "agent": r["model"],
                      "meta": {"chain": r["chain"]}})
        events.append({"child": r["id"], "parent": r["parent"], "t": r["t"], "agent": r["model"]})
    models = sorted({r["model"] for r in ok})
    lineage = {"format": "lineage/0.1", "id": rid,
               "description": f"TC-1 run on materials {materials['id']} with {', '.join(models) or a.model}: "
                              f"{CHAINS} chains per starting version, {GENERATIONS} generations.",
               "source": {"kind": "artificial", "protocol": PROTOCOL, "dataset": None, "licence": materials.get("licence", "CC BY-SA 4.0")},
               "truth": "complete", "items": items, "events": events}
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(lineage, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    broken = sorted({r["chain"] for r in done.values() if r.get("failed")})
    record = {"protocol": PROTOCOL, "materials": materials["id"], "materials_sha256": hashlib.sha256(raw).hexdigest(),
              "models": [{"id": m, "family": family} for m in models], "reasoning": call.setting,
              "started": started, "finished": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
              "calls": sum(r["attempts"] for r in done.values()),
              "retries": sum(r["attempts"] - 1 for r in done.values()), "broken_chains": broken,
              "lineage": os.path.basename(out)}
    with open(record_path, "w", encoding="utf-8") as fh:
        json.dump(record, fh, indent=2)
        fh.write("\n")
    print(f"wrote {out}: {len(ok)} copies, {len(broken)} broken chains")


if __name__ == "__main__":
    main()
