# 10 — Evaluation & Evidence Plan

The hackathon rubric rewards **practical value, a justified AI design, observed functionality and design quality**. Every claim in the submission needs evidence from this doc.

## 1. Dataset

- **Target:** 120 labelled solutions (range 100–150), with ~30 also in handwritten image form.
- **Location:** `datasets/labelled_solutions/<concept>/<id>.json`, images in `datasets/handwriting_samples/`.
- **Owner:** M4 (author) · M3 (reviewer).
- Mix and schema: see [plan/phase-7-testing.md#t71](plan/phase-7-testing.md) and `datasets/labelled_solutions/SCHEMA.md`.

## 2. Metrics

| Metric | Definition | Target (aspirational; report actuals honestly) |
|---|---|---|
| Expression recognition accuracy | % lines where OCR LaTeX is SymPy-equivalent to the truth (image subset) | measure |
| Confirmation rate | % lines sent to the learner for confirmation | measure (lower is nicer, but safety first) |
| **False-incorrect rate** | % correct solutions labelled `incorrect` by the system | **0% target**; any case is a bug |
| First-error localization | % error items where `first_error_step` matches the label | ≥ 80% on typed input |
| Inconclusive rate | % steps returned `inconclusive` | report |
| Error classification accuracy | LLM `error_type` vs label | report + confusion matrix |
| Schema-valid rate | % LLM responses passing validation on first try / after retry | ≥ 95% after retry |
| Override rate | % LLM status disagreeing with SymPy | report |
| Explanation validity (human) | mean 1–3 rating, 2 raters, 30 items | ≥ 2.3 |
| Hint usefulness (human) | mean 1–3, and "does not reveal the answer" % | ≥ 2.3; ≥ 90% |
| Latency | p50 / p95 per stage and end-to-end on the demo laptop | p50 end-to-end < 20 s |
| Resource use | peak RAM / CPU% with model loaded | report |
| Cost per evaluation | incremental cost under local execution | $0 (hardware/electricity disclosed) |

## 3. R2 — Functionality test cases

| Case | Input | Expected | Evidence | Status |
|---|---|---|---|---|
| R2-A | Correct linear equation, e.g. `3x + 5 = 20 → 3x = 15 → x = 5` | All steps supported; accepted result | `docs/evidence/R2-A/` | ✅ pass |
| R2-B | Different problem with an algebraic error, e.g. `2(x-3)=10 → 2x-3=10 → …` | First incorrect = step 2; red annotation on that region; hint | `docs/evidence/R2-B/` | ✅ pass |
| R2-C | Repeat R2-A ×3 | Same correct result each time | `docs/evidence/R2-C/` | ✅ pass |
| R2-D | Multi-step quadratic with an inserted mistake, e.g. `x^2-5x+6=0 → (x-2)(x+3)=0 → …` | First supported error located; relevant intervention | `docs/evidence/R2-D/` | ✅ pass (AI text wrong, see notes) |

## 4. R3 — Failure demonstrations

| Case | How to trigger | Expected | Evidence | Status |
|---|---|---|---|---|
| R3-1 OCR uncertainty | Upload a messy handwriting sample | "Check recognition" panel; original kept; correct/retry path works; **no incorrect verdict before confirmation** | `docs/evidence/R3-1/` | 🟡 mock OCR only |
| R3-2 Model unavailable | Stop Ollama (`ollama stop` / kill the service) and submit | Work preserved; "AI explanation unavailable"; SymPy checks still shown | `docs/evidence/R3-2/` | ✅ pass |

## 5. Evidence folder format

```
docs/evidence/<case-id>/
├── notes.md          # input, expected, observed, PASS/FAIL, date, commit hash, device
├── screenshot-1.png
└── clip.mp4          # or clip-link.txt if > 20 MB
```

## 6. Results (filled in T7.2 / T8.2)

Measured 2026-11-28/29 on one laptop (Intel Core Ultra 5 125U, 15.4 GB RAM, CPU only; see
[ENVIRONMENT.md](../ai/benchmarks/ENVIRONMENT.md)). LLM = `qwen2.5:3b` via Ollama. The 40-item LLM set is a subset of
the 120 labelled solutions (22 of the 40 have a step error).

| Metric | Value | Dataset size | Model | Date | Report link |
|---|---|---|---|---|---|
| **False-incorrect rate** (correct work marked `incorrect`) | **0 %** (none) | 120 (52 correct) | SymPy only | 2026-11-28 | [sympy-only](../ai/evaluation/reports/2026-11-28-sympy-only.md) |
| First-error localization | **100 %** | 120 (68 with an error) | SymPy only | 2026-11-28 | same |
| Correct solutions fully confirmed | 93.3 % | 120 | SymPy only | 2026-11-28 | same |
| Inconclusive rate (items) | 2.5 % | 120 | SymPy only | 2026-11-28 | same |
| First-error localization while the LLM loads every core | 100 % (95.5 % before the parse retry) | 40 | SymPy + qwen2.5:3b | 2026-11-29 | [v5 run 2](../ai/evaluation/reports/2026-11-29-qwen2.5-3b-reviewer_v5-run2.md), [v5](../ai/evaluation/reports/2026-11-29-qwen2.5-3b-reviewer_v5.md) |
| Schema-valid rate (after one retry) | 95–100 % (one item failed twice in v5 run 2) | 40 | qwen2.5:3b, `reviewer_v5` | 2026-11-29 | [v5 run 2](../ai/evaluation/reports/2026-11-29-qwen2.5-3b-reviewer_v5-run2.md) |
| Override rate (LLM status disagreed with SymPy) | 0 % in v5 run 2; SymPy wins whenever it happens | 40 | qwen2.5:3b, `reviewer_v5` | 2026-11-29 | same |
| Error classification accuracy | 72.7–73.9 % (`reviewer_v5`, 2 runs); v4 73.9 %, v3 63.6–65.2 %, v1/v2 52.2 % | 22–23 errors with valid output | qwen2.5:3b | 2026-11-28/29 | [v1](../ai/evaluation/reports/2026-11-28-qwen2.5-3b.md), [v3](../ai/evaluation/reports/2026-11-29-qwen2.5-3b-reviewer_v3-run2.md), [v4](../ai/evaluation/reports/2026-11-29-qwen2.5-3b-reviewer_v4.md), [v5](../ai/evaluation/reports/2026-11-29-qwen2.5-3b-reviewer_v5-run2.md) |
| Explanation validity / hint usefulness (human) | **not measured yet** (T7.2 ratings) | — | — | — | — |
| Verify stage latency | p50 91 ms, p95 616 ms | 40 | SymPy | 2026-11-29 | [v5 run 2](../ai/evaluation/reports/2026-11-29-qwen2.5-3b-reviewer_v5-run2.md), [performance.md](../ai/benchmarks/performance.md) |
| AI explanation latency | p50 32–40 s, p95 60–97 s; first call after a cold start 1–2 min | 40 | qwen2.5:3b, CPU | 2026-11-29 | same |
| Resource use | backend 97 MB peak RSS; Ollama ~1.8 GB for the model | — | qwen2.5:3b | 2026-11-28 | [performance.md](../ai/benchmarks/performance.md) |
| Expression recognition accuracy / confirmation rate | **not measured** (no real pix2tex run on handwriting yet; R3-1 used mock OCR) | — | — | — | — |
| Cost per evaluation | ₹0 / $0 incremental (everything local) | — | — | — | — |

Confusion matrix (v5 run 2, label → predicted): `sign_error` 4/5 right (1 → `arithmetic_slip`); `missing_prerequisite`
3/3; `algebraic_transformation` 7/10 (2 → `arithmetic_slip`, 1 → `sign_error`); `arithmetic_slip` 2/3; the one
`incomplete` item got no label. Labels are only half the story: explanations of sign errors are still often wrong
([R5](08-risks-and-limitations.md)).
