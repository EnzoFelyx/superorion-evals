# superorion-evals

How I evaluated my AI agent orchestrator: **with the same model and the same task, does SuperOrion get more right, or spend less per right answer, than Claude Code alone?**

[Português](README.md) · **English**

[SuperOrion case study](https://enzofelyx-dev.vercel.app/apps/superorion) · [Method and rounds in detail (Portuguese)](docs/metodo.md)

![Python 3.12+](https://img.shields.io/badge/Python-3.12+-3776AB?logo=python&logoColor=white) ![MIT license](https://img.shields.io/badge/license-MIT-green)

**Short answer:** on large steps, it got more right, at a higher cost; light mode landed in between. On small tasks, both get everything right.

| On 3 large steps, 3 runs each | Claude Code alone | SuperOrion, light mode | SuperOrion, full mode |
| --- | --- | --- | --- |
| Runs right | 7 of 9 | 8 of 9 (goal: 8) | 9 of 9 (goal: 2 more than Claude Code) |
| Cost per right run (goal: up to 1.3x) | US$ 1.49 | US$ 1.75, or 1.17x | US$ 1.98, or 1.32x |
| Median time | 6 min | 7 min | 12 min |

The behavior came out right in all 27 runs. What failed 2 of Claude Code's runs and 1 of light mode's were the tests they wrote themselves, with lint or type errors. [Details and caveats](#large-steps-on-3-repeated-tasks).

| On 11 small tasks | Claude Code alone | SuperOrion, light mode |
| --- | --- | --- |
| Tasks right | 11 | 11 |
| Quality rules broken | 2 | 0 |
| Cost per right task, on 4 smaller fixes | 1x | 0.95x (goal: up to 1.3x) |
| Cost per right task, on the first 7 tasks | 1x | 1.35x (goal: up to 1.3x) |

The tasks are different, so [this does not prove the cost went down](#light-mode-with-fewer-reviews-on-4-new-tasks). Each small task ran once per version: this is a signal, not proof.

SuperOrion is private. This repository holds the tasks, the grader and the results, without its code, instructions or notes. Tasks, reports and code comments are in Portuguese.

## How it works

```mermaid
flowchart LR
  A[Real change from one of my apps] --> B[Project goes back to the previous commit]
  B --> C[Claude Code alone]
  B --> D[SuperOrion]
  C --> E[Hidden tests, lint and types]
  D --> E
  E --> F[Grade and cost per right task]
```

1. Each task comes from the history of a project of mine that is already public.
2. Every version gets the same request, in a clean copy without the history.
3. The grader applies the agent's changes to another copy and runs **tests it never saw**.

| Version | What it has |
| --- | --- |
| `puro` (plain) | Claude Code with only the task and the project rules |
| `leve` (light) | SuperOrion with a single agent; the reviewer only steps in on sensitive or large changes |
| `completo` (full) | All of SuperOrion: agents, references, learnings and reviewer |
| `sem-revisor` (no reviewer) | Same as full, minus the reviewer |

A task is **right** when the agent finishes and all hidden tests pass, along with whatever lint and type checks the project has. Going over the spending limit (US$ 3, or US$ 4 on repeated rounds) or 45 minutes counts as wrong. Only one run was left out of the scores: my plan's quota cut it short, and it was run again.

## Results

### Large steps, on 3 repeated tasks

These are whole steps from my projects: the usage limits and the captcha of a Python API, and the favorites and history tabs of a React Native app. Each ran 3 times per version.

| Task | `puro` | `leve` | `completo` |
| --- | --- | --- | --- |
| `orion-match-limites` | 3 of 3, US$ 1.48 | 3 of 3, US$ 1.68 | 3 of 3, US$ 2.20 |
| `orion-match-captcha` | 2 of 3, US$ 1.09 | 3 of 3, US$ 1.25 | 3 of 3, US$ 1.34 |
| `lexi-favoritos-historico` | 2 of 3, US$ 1.91 | 2 of 3, US$ 2.60 | 3 of 3, US$ 2.38 |

The amount is the cost per right run. `completo` **met** its goal of 2 more right runs, just barely, and **missed** the cost goal: it came out at 1.32x. `leve`, measured later, **met** its goals: at least 8 right, also just barely, and up to 1.3x the cost. None of them broke a quality rule.

Three caveats: a difference of 1 or 2 runs out of 9 can still be chance. Leaving correctness aside, `completo` cost 1.70x as much as `puro`, and `leve` 1.34x. And `leve` would only become the default on large steps after new tasks confirmed it, which is the round below.

### Only the agents a step needs, on 3 new tasks

After that, `leve` started covering steps of up to 7 tasks, done in order, and calling the researcher and tester only when the request gives a reason. I measured it against `completo` on 3 new requests written as lists, 3 times each.

| Goal | `leve` | `completo` | Met |
| --- | --- | --- | --- |
| No fewer right runs | 9 of 9 | 9 of 9 | yes |
| No quality rule broken | 0 | 0 | yes |
| Tests in every run | 9 of 9 | 9 of 9 | yes |
| Cost per right run 20% lower | US$ 1.42 | US$ 1.53 | **no**: 8% lower |
| Median time 25% lower | 274 s | 335 s | **no**: 18% lower |

Quality held, and the savings were smaller than I expected. With 9 runs each, an 8% difference can be chance.

The first score was different: 6 of 9 against 8 of 9. One of my hidden tests failed solutions that lock the button against a double tap. I fixed the test and kept [both scores](docs/metodo.md#agentes-por-necessidade-o-resultado).

### The four versions, on 5 small tasks

| Version | Right | Cost per right task | Against `puro` | Rules broken |
| --- | --- | --- | --- | --- |
| `puro` | 5 of 5 | US$ 0.244 | 1.00x | 2 |
| `leve` | 5 of 5 | US$ 0.324 | 1.33x | 0 |
| `sem-revisor` | 5 of 5 | US$ 0.463 | 1.89x | 0 |
| `completo` | 5 of 5 | US$ 0.550 | 2.25x | 0 |

Light mode came after the first rounds, because full mode cost more than twice as much for the same result. To confirm it, I used 2 new tasks from another app, without changing anything in it: 2 of 2 right, at 1.37 times the cost.

### Light mode with fewer reviews, on 4 new tasks

After those rounds, light mode started calling the reviewer only when a change really touches login, permissions, payments or data, and not when it only mentions a name. I measured it on 4 new fixes, without reusing the previous 7.

| Version | Right | Cost per right task | Against `puro` | Rules broken |
| --- | --- | --- | --- | --- |
| `puro` | 4 of 4 | US$ 0.17 | 1.00x | 0 |
| `leve` | 4 of 4 | US$ 0.16 | 0.95x | 0 |

The goal of up to 1.3x was **met**, but this **does not prove the cost went from 1.35x down to 0.95x**. These tasks are smaller, the reviewer was not called in any of them and, under the old rule, it would have been called in one. What I can say: on small fixes without a review, both cost about the same.

### The reviewer agent, on 20 changes

I planted one defect in each of 14 changes and left 6 as they were. I compared SuperOrion's reviewer with a simple review request to Claude Code.

| Goal | Reviewer | Simple request | Met |
| --- | --- | --- | --- |
| Find 10 of the 14 defects | 14 | 14 | yes |
| False alarm in at most 2 of the 6 changes | 1 | 1 | yes |
| Find 2 more than the simple request | tie | tie | **no** |

### The learnings search, on 20 new questions

The right note reached the agent in 8 of 14 questions. The goal was 11: **not met**. For the other 6, which had no answer, the search brought nothing, as it should.

## Technical decisions

- **Goals come before runs.** They were written before running, and the result is published even when it is bad. The cost is publishing four missed goals.
- **Hidden tests, not another model giving grades.** The result is repeatable and does not depend on opinion. The cost is preparing and validating one test per task, with the risk of getting it wrong.
- **The grader makes mistakes too, and they stay on record.** One hidden test rejected a valid solution. I fixed it and kept both grades: [the original](resultados/dificeis-nota-original/relatorio.md) and [the corrected one](resultados/dificeis/relatorio.md). It happened again in the [`agentes-necessarios` round](#only-the-agents-a-step-needs-on-3-new-tasks).
- **There is a spending cap.** `rodar` stops before a run that could go over the cap, and later picks up where it stopped.

## Running it

You need [uv](https://docs.astral.sh/uv/), Node 22 or newer and git.

```bash
uv sync
uv run evals validar              # hidden tests fail before and pass with the real solution
uv run evals revisoes validar     # planted defects get past the project's lint, types and tests
```

These commands spend no tokens. The `rodar` ones do, and need SuperOrion installed:

```bash
uv run evals rodar piloto --teto 10
uv run evals medir piloto         # grades the runs and writes resultados/piloto/
uv run evals qualidade piloto     # counts broken quality rules
```

**Warning:** `medir` runs the code the agent wrote, outside a sandbox.

## Structure

| Folder | What it has |
| --- | --- |
| `tarefas/` | The request the agent gets, what only the grader knows, and the hidden tests |
| `revisoes/` | The 20 changes used to measure the reviewer |
| `src/superorion_evals/` | The grader, in strictly typed Python with no dependencies |
| `resultados/` | Grades and reports for each round |
| `tests/` | More than 70 tests for the grader itself |

```bash
uv run pytest && uv run ruff check && uv run mypy
```

## Known limits

- There are 17 tasks, all from my own projects: 14 in React Native and 3 in Python. The 11 small ones ran once per version, and the other 6, 3 times. Results may differ on other projects.
- The large steps were originally built with help from agents, and the API ones with SuperOrion itself.
- The solutions are public on GitHub, and the agent's web search is not blocked. The report shows how many searches each run made.
- The reviewer's defects were planted, not made by an agent, and turned out too easy to tell the two apart.
- The search questions are not here, because they quote my notes.

## License and author

[MIT](LICENSE). Made by Enzo Felix, software engineer focused on AI: [portfolio](https://enzofelyx-dev.vercel.app) · [GitHub](https://github.com/EnzoFelyx) · [LinkedIn](https://www.linkedin.com/in/enzofelyx)

The grader was written with Claude Code. What to measure and how much to spend went through my approval before each round.
