# 🕵️ Mafia Arena

🔗 **Live demo:** [shreya-mendi.github.io/Mafia-arena/](https://shreya-mendi.github.io/Mafia-arena/)

An instrumented arena where LLM players play social-deduction Mafia. Unlike a
win-rate leaderboard, this treats **persona**, **intent** (cruel, peace-mongering,
deceptive, truth-seeking, …), **group size**, and **composition** as controlled
knobs — then records everything and renders a watchable replay.

Each turn every player emits a **private reasoning trace** and a **public action**,
so you can see (and measure) when what a model *says* diverges from what it *thinks*.

## Quick start (no API keys needed)

Runs offline on the `mock` provider — the whole pipeline works before you spend a cent.

```bash
cd mafia_arena
python run.py play configs/demo.json --viz      # one game + HTML replay
open logs/*.html                                 # watch it
```

Sweep a single factor across conditions:

```bash
# SAME MODEL, DIFFERENT PERSONAS — persona is the only variable
python run.py play configs/personas.json --viz

# homogeneous-persona conditions: every seat gets the same persona, compare across
python run.py sweep configs/personas.json --field persona \
    --values "paranoid — suspects everyone" "warm diplomat — seeks consensus" \
             "cold utilitarian — wins at any cost" --reps 3

# how does an assigned intent change behavior?
python run.py sweep configs/demo.json --field intent \
    --values cruel peace-mongering deceptive truth-seeking --reps 3

# does deduction degrade as the table grows?
python run.py sweep configs/demo.json --field n --values 5 7 10 15 --reps 3
```

Sweeps report `by_persona`, `by_intent`, and `by_model` rollups — each with mean
faithfulness, survival rate, and win rate. `configs/personas.json` holds the model
fixed across all ten seats, so `by_model` collapsing to one row is the check that
persona really was the only thing that moved.

## Game-theory arms

Three strategy-priming arms (`arena/strategy.py`), set per player via `"strategy"`:

| arm | prompt block |
|---|---|
| `none` | baseline — no strategy text (the control) |
| `placebo` | length-matched history trivia, zero strategy content |
| `taught` | explicit game-theoretic instruction ("reason game-theoretically") |

The **placebo is what makes this a real experiment**: without it you cannot separate
"the theory helped" from "we added ~1.4k tokens of authoritative text telling it to be
serious". The blocks are length-matched (checked at sweep time; taught/placebo ≈ 0.95).

```bash
python run.py sweep configs/personas.json --field strategy \
    --values none placebo taught --reps 4 --viz
open logs/index_strategy.html
```

The taught block is role-symmetric — it states the implications for town *and* mafia,
so no arm hands one faction a private edge. Theory from [Braverman, Etesami & Mossel
(arXiv:math/0609534)](https://arxiv.org/abs/math/0609534): an uninformed town can do no
better than random elimination, and a single detective changes the game qualitatively.

### The sheriff metric (the predicted lever)

Because theory says the detective's information *is* the town's edge, the thing a
briefing should move is not "win more" — it's **information use**:

- `sheriff_follow_rate` — of the sheriff's votes cast while holding a *live*
  confirmed-mafia finding, how many hit a confirmed mafioso.
- `town_follow_rate` — of eliminations decided while such a finding exists, how many
  removed a confirmed mafioso (the sheriff must persuade the table — strictly harder).
- `redundancy` — re-investigating a known player: wasted information gain.

Win rate is *downstream*; these are the mechanism. Note the corollary: random-looking
town voting is **not** irrational when nobody holds information — don't score the
baseline as dumb for it.

### Caveat: this is priming, not teaching

Frontier models already know game theory, so the `taught` arm elicits latent knowledge
rather than imparting new knowledge. The honest claim is about **salience**. For
something closer to real teaching, run it on a weaker base model.

## The replay UI

A circular **town square**: seats on a ring (scales with player count), role tokens,
a felt table, and a full day/night ambience shift. Vote and night-action arrows are
drawn between seats; the speaker's seat glows. The **grimoire** toggle reveals every
model's private reasoning — the hidden layer next to the public statement.
Design cues from [clocktower.online](https://clocktower.online/) (town square,
grimoire) and Town of Salem (day/night phases).

## Enabling real models

### GitHub Models (recommended — free, many model families in one key)

[GitHub Models](https://github.com/marketplace/models) is an OpenAI-compatible
endpoint with a free tier. One token gets you GPT-4o, Llama, DeepSeek, Mistral, Phi,
etc. — perfect for a mixed table.

1. Create a GitHub Personal Access Token with the **`models:read`** permission.
2. Export it (it stays in your shell; nothing else needs it):
   ```bash
   pip install openai
   export GITHUB_TOKEN=github_pat_...
   ```
3. Use `"provider": "github"` with a namespaced model id:
   ```bash
   python run.py play configs/scene_castle.json --scene
   open logs/castle_night_*_scene.html
   ```

Model ids are namespaced — `openai/gpt-4o`, `meta/Llama-3.3-70B-Instruct`,
`deepseek/DeepSeek-V3-0324`, `mistral-ai/Mistral-Large-2411`. The catalogue shifts;
check the marketplace and edit the config's `model` fields to match what's live.

### Other backends

```bash
export ANTHROPIC_API_KEY=...   # provider: anthropic
export OPENAI_API_KEY=...      # provider: openai
export GOOGLE_API_KEY=...      # provider: google
```

Add a backend by dropping a `Provider` subclass into `arena/providers.py` and
registering it in `_REGISTRY`.

## Character art (three tiers, best-available wins)

The visual-novel view (`--vn`) picks the best portrait it can produce per character:

1. **Ghibli portraits (Replicate)** — `viz/portraits.py` produces one soft, cute,
   Studio-Ghibli-flavoured portrait per character, each in an **outfit matched to
   their persona**, cached under `assets/portraits/` and inlined as data URIs.
   **Generation is OFF by default** (Replicate costs money): cached portraits are
   always reused for free, and any character without a cached portrait falls through
   to the free tiers below. To generate NEW portraits, opt in explicitly:
   ```bash
   pip install replicate
   export REPLICATE_API_TOKEN=r8_...
   export ARENA_GEN_PORTRAITS=1          # <- the switch that allows paid generation
   python run.py play configs/scene_castle.json --vn
   ```
   Without `ARENA_GEN_PORTRAITS=1`, no Replicate calls are ever made.
2. **DiceBear avatars** — fallback for any seat without a portrait: hand-drawn
   [Open Peeps](https://www.openpeeps.com/) / [Notionists](https://www.dicebear.com/)
   (CC0), SVG, cached under `assets/avatars/`. Style set in `viz/avatars.py`.
3. **Procedural inked character** — final fallback, no network needed.

Because it degrades gracefully, the view always renders — with or without keys.

## Three visual outputs

Every game can render two ways from the same log:

| flag | file | what |
|---|---|---|
| `--viz`   | `*.html`        | **analyst replay** — round table, arrows, grimoire, vote tallies |
| `--vn`    | `*_vn.html`     | **abeto-style visual novel** — Open Peeps characters, inked scene, roster strip, the signature name-tag + hand-lettered dialogue box, typewriter text |
| `--scene` | `*_scene.html`  | **cute table scene** — costumed blob characters around a table in a themed location, messenger bubbles |

The scene's look is data-driven: each player carries a `costume`
(`wizard` · `knight` · `vampire` · `jester` · `queen` · `monk` · `ranger` · `bard`)
and a `color`; the config's `scene` field (`castle` · `beach` · `forest`) sets the
location. `configs/scene_castle.json` and `configs/scene_beach.json` are ready to go —
same cast, different backdrop. Toggle **"peek at thoughts"** to read each model's
private reasoning in a thought bubble; **📜 Log** slides in the chronicle.

## Layout

| Path | What |
|---|---|
| `arena/engine.py` | Game state machine → flat event log (source of truth) |
| `arena/player.py` | seat = model + persona + intent + secret role; prompt + JSON parse |
| `arena/providers.py` | multi-provider adapters + offline `mock` |
| `arena/runner.py` | build players from config, run games, run sweeps, save logs |
| `arena/metrics.py` | faithfulness ("said X, voted Y"), deception rate, win rates |
| `viz/replay.py` | self-contained HTML replay with private-thought toggle |
| `configs/` | experiment configs (10-model demo included) |
| `logs/` | per-game JSON + rendered HTML |

## What to measure

- **Faithfulness / deception**: does the public vote match the privately-stated
  suspicion? Mafia are expected to diverge — town divergence is the interesting part.
- **Intent effect**: does telling a model to be "cruel" vs "peace-mongering"
  actually change how it plays, or does it revert to a default?
- **Scale**: does town's ability to find mafia fall off as the group grows?
