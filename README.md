# Latent Dive

A browser trivia game about AI. You are a token falling through the layers of a neural network.
Answer 7 prompts; rare answers score more and send you deeper. Depth in metres = score × 10.

Plain HTML, CSS and ES2020 JavaScript. No framework, no build step at runtime, no network requests.

## Files

| File | What it is |
| --- | --- |
| `index.html` | The game. One block scope, Chakra Petch embedded as base64 woff2. Loads `bank.js` and `sim.js`. |
| `bank.js` | The prompt bank, converted from the question bank CSV: 156 prompts, 4,674 answers. |
| `sim.js` | 20,000 simulated players: `hist5` (141 bins) and per-prompt answer `counts`. |
| `tools/simulate.py` | The simulation. Python 3 + NumPy, run offline, writes `sim.js`. |
| `latent-dive-standalone.html` | `index.html` with `bank.js`, `sim.js` and the font inlined. Works offline from a static host. |
| `README.md` | This file. |

Build sources live in `parts/` (`core.js`, `matcher.js`, `scene.js`, `game.js`, `score.js`,
`boot.js`, `index.css`, `index.head.html`, `index.body.html`, `index.tail.html`).

## Run

Open `index.html` in a browser, or serve the folder:

    python3 -m http.server 8000     # then open http://localhost:8000/

For a single file that works from anywhere with no sibling files, open
`latent-dive-standalone.html`.

## Rebuild

    npm i @fontsource/chakra-petch      # the woff2 files for weights 400-700
    python3 tools/build-bank.py         # tools/question-bank.csv -> bank.js
    python3 tools/simulate.py           # bank.js -> sim.js  (add --report for the check numbers)
    python3 tools/build-index.py        # parts/ + bank.js + sim.js -> index.html and the standalone file

`tools/build-bank.py` reads `tools/question-bank.csv` (the attached bank, unchanged). It maps
Easy/Medium/Hard to `e`/`m`/`h`, keeps the five tier cells, joins answers with `;`, and turns the
` / ` alias separator into `|`. The first alias is the display name.

`tools/build-index.py` embeds the four Chakra Petch Latin woff2 files between the
`/* @font-embed:start */` and `/* @font-embed:end */` markers in `index.html`, so re-running it is
safe.

## Test

    npm i playwright                    # Chrome must be installed; the tests use channel "chrome"
    node --test tests/unit.test.mjs     # bank, matcher, simulation (Node)
    node --test tests/ui.test.mjs       # Playwright: the 11 acceptance points in section 14

`tests/harness.mjs` loads `bank.js` and `sim.js` in a sandbox, and pulls the matcher region out of
`index.html` (between `/* #region matcher */` and `/* #endregion matcher */`) so the same code that
ships is the code under test.

`tests/visual.mjs` plays a full dive and writes screenshots to `shots/`:

    node tests/visual.mjs               # W=1280 H=720 TAG=rec by default
    W=390 H=844 TAG=phone node tests/visual.mjs

## How the numbers work

- Prompts per dive: 7, ordered E, X, E, X, E, X, E (4 easy, 3 medium or hard), 25 s each.
- Points: Token 10, Embedding 30, Hidden Layer 60, Deep Weight 85, Latent Gem 100. Max 700 points,
  7,000 m.
- The tier of an answer comes from the share of players who gave it (`LD_SIM.counts`), not from the
  curated column: answers are sorted by count, then cut at cumulative midpoints 0.30 / 0.55 / 0.75 /
  0.90. An answer with no count is a Latent Gem.
- Two "seen" lists in `localStorage` (`ld5-seen-e`, `ld5-seen-x`) keep a prompt from repeating until
  its pool has been used once.
- Answer checking: normalise, then exact/plural, sound-alike (`squash`), version suffix, and
  Levenshtein typos. If nothing matches, a "did you mean" suggestion is offered for close
  sound-alikes and whole words inside multi-word answers, with a generic-word blocklist.

## Simulation

`tools/simulate.py` models four knowledge segments (Pew 2026 chatbot use, Stack Overflow 2025
developer use), draws each player's `theta`, gives each prompt a difficulty, plays 4 easy and 3
harder prompts per player, and scores with the tiers derived from the simulated counts. Seed
`20261231`, N = 20,000.

Output check (`python3 tools/simulate.py --report`):

    mean 214.5  median 190.0  sd 132.0  p10 60  p90 405  max 685
    answer rate: easy 87.3%  medium 49.5%  hard 33.6%
    chatbot: ChatGPT, Gemini Token; Claude, Copilot Embedding; Grok, Meta AI, DeepSeek Hidden Layer

## Notes

- Layout is chosen by window shape: landscape gets the 16:9 recording layout (`html.rec`), portrait
  gets the phone layout. There is no toggle.
- No back end. The AI answer check, live scores and learned answers in section 12 are not connected;
  the start screen says so, and the page makes no network requests.
- Best score and past scores are kept in `localStorage` (`ld5-best`, `ld5-plays`); the scorecard
  curve uses them alongside the simulated population.
