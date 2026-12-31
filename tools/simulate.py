#!/usr/bin/env python3
"""Simulate 20,000 Latent Dive players and write sim.js.

Model and constants follow section 8 of the build prompt. Run offline:

    python3 tools/simulate.py            # writes sim.js
    python3 tools/simulate.py --report   # also prints the check numbers
"""
import json
import sys

import numpy as np

SEED = 20261231
N = 20000
SEGMENTS = [
    ("Curious public, rarely uses AI", 0.30, -1.0, 0.55),
    ("Everyday AI chatbot user", 0.35, -0.2, 0.55),
    ("Tech worker or developer", 0.25, 0.6, 0.55),
    ("AI or ML practitioner", 0.10, 1.4, 0.50),
]
TIER_W = [1.0, 0.35, 0.12, 0.045, 0.015]
DIFF_B = {"e": -1.7, "m": -0.1, "h": 0.6}
CUT = [0.30, 0.55, 0.75, 0.90]
POINTS = [10, 30, 60, 85, 100]
NOTE = "Based on 20,000 simulated players with different levels of AI knowledge"


def load_bank(path="bank.js"):
    """Read the rows out of bank.js so the simulation always matches the shipped bank."""
    rows = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line.startswith("["):
                continue
            rows.append(json.loads(line.rstrip(",")))
    bank = []
    for row in rows:
        cells = row[3:8]
        answers = []  # display name, curated tier, position inside the tier cell
        for t, cell in enumerate(cells):
            if not cell:
                continue
            for k, item in enumerate(cell.split(";")):
                if not item:
                    continue
                aliases = item.split("|")
                answers.append({"name": aliases[0], "tier": t, "k": k})
        bank.append({"id": row[0], "diff": row[1], "prompt": row[2], "answers": answers, "group": row[8]})
    return bank


def tiers_from_counts(counts, curated):
    """Section 7: tier each answer from the share of players who gave it."""
    order = sorted(range(len(counts)), key=lambda i: (-counts[i], curated[i]))
    total = float(sum(counts))
    out = [4] * len(counts)
    if total <= 0:
        return out
    cum = 0.0
    for i in order:
        share = counts[i] / total
        mid = cum + share / 2.0
        if mid < CUT[0]:
            tier = 0
        elif mid < CUT[1]:
            tier = 1
        elif mid < CUT[2]:
            tier = 2
        elif mid < CUT[3]:
            tier = 3
        else:
            tier = 4
        out[i] = tier
        cum += share
    return out


def main():
    report = "--report" in sys.argv
    bank = load_bank()
    rng = np.random.default_rng(SEED)

    # Segments and knowledge values.
    seg_parts, theta_parts = [], []
    for name, share, mean, sd in SEGMENTS:
        n_s = int(round(share * N))
        theta_parts.append(rng.normal(mean, sd, n_s))
    theta = np.concatenate(theta_parts)
    assert len(theta) == N, len(theta)

    # Prompt difficulty, drawn once for each prompt.
    b = np.array([DIFF_B[p["diff"]] + rng.normal(0, 0.3) for p in bank])

    easy = [i for i, p in enumerate(bank) if p["diff"] == "e"]
    hard = [i for i, p in enumerate(bank) if p["diff"] in ("m", "h")]

    # Each player plays 4 random easy prompts and 3 random harder prompts, no repeats.
    pick_e = rng.random((N, len(easy))).argsort(axis=1)[:, :4]
    pick_h = rng.random((N, len(hard))).argsort(axis=1)[:, :3]
    dive = np.concatenate([np.array(easy)[pick_e], np.array(hard)[pick_h]], axis=1)

    counts = [np.zeros(len(p["answers"]), dtype=np.int64) for p in bank]
    picks = np.full((N, 7), -1, dtype=np.int32)

    for slot in range(7):
        for pi in range(len(bank)):
            players = np.nonzero(dive[:, slot] == pi)[0]
            if players.size == 0:
                continue
            answers = bank[pi]["answers"]
            if not answers:
                continue
            chance = 1.0 / (1.0 + np.exp(-1.7 * (theta[players] - b[pi])))
            who = players[rng.random(players.size) < chance]
            if who.size == 0:
                continue
            # Choice weights: base weight by tier and cell position, tilted by knowledge.
            base = np.array([TIER_W[a["tier"]] * (0.82 ** a["k"]) for a in answers])
            tier = np.array([a["tier"] for a in answers], dtype=float)
            w = base[None, :] * np.exp(0.5 * theta[who][:, None] * tier[None, :])
            w = w / w.sum(axis=1, keepdims=True)
            cum = np.cumsum(w, axis=1)
            choice = (cum < rng.random(who.size)[:, None]).sum(axis=1)
            choice = np.minimum(choice, len(answers) - 1)
            np.add.at(counts[pi], choice, 1)
            picks[who, slot] = choice

    # Score the players with the tiers that come from the simulated counts.
    tiered = [tiers_from_counts(list(c), [a["tier"] for a in p["answers"]])
              for p, c in zip(bank, counts)]
    score = np.zeros(N)
    for slot in range(7):
        for pi in range(len(bank)):
            players = np.nonzero(dive[:, slot] == pi)[0]
            if players.size == 0:
                continue
            got = picks[players, slot]
            mask = got >= 0
            if not mask.any():
                continue
            t = tiered[pi]
            score[players[mask]] += np.array([POINTS[t[i]] for i in got[mask]])

    hist5 = np.bincount((score / 5).astype(int), minlength=141)[:141]

    out = {
        "n": N,
        "note": NOTE,
        "segments": [[name, share] for name, share, _m, _s in SEGMENTS],
        "hist5": [int(v) for v in hist5],
        "counts": {p["id"]: [int(v) for v in c] for p, c in zip(bank, counts)},
    }
    body = json.dumps(out, separators=(",", ":"))
    with open("sim.js", "w", encoding="utf-8") as fh:
        fh.write("// Generated by tools/simulate.py from bank.js. Do not edit by hand.\n")
        fh.write("window.LD_SIM=" + body + ";\n")

    if report:
        easy_rate = []
        mid_rate = []
        hard_rate = []
        for slot in range(7):
            for pi in range(len(bank)):
                players = np.nonzero(dive[:, slot] == pi)[0]
                if players.size == 0:
                    continue
                rate = (picks[players, slot] >= 0).mean()
                d = bank[pi]["diff"]
                (easy_rate if d == "e" else mid_rate if d == "m" else hard_rate).append(rate)
        print("mean %.1f median %.1f sd %.1f p10 %.0f p90 %.0f max %d"
              % (score.mean(), np.median(score), score.std(), np.percentile(score, 10),
                 np.percentile(score, 90), score.max()))
        print("answer rate: easy %.1f%% medium %.1f%% hard %.1f%%"
              % (100 * np.mean(easy_rate), 100 * np.mean(mid_rate), 100 * np.mean(hard_rate)))
        for pid in ("chatbot",):
            pi = next(i for i, p in enumerate(bank) if p["id"] == pid)
            print(pid, [(a["name"], tiered[pi][i], int(counts[pi][i])) for i, a in enumerate(bank[pi]["answers"])][:10])
        print("wrote sim.js %d bytes" % len(body))


if __name__ == "__main__":
    main()
