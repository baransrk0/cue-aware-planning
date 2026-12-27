# Cost of the API runs

One row per model and night. Add a row for every new paid run.

| Date | Model (version) | What | New calls | Prompt tokens | Output tokens | Dollars |
|---|---|---|---|---|---|---|
| 2026-12-26 | `gpt-4o-mini` (version not recorded) | Safe Mobile, Mobile, Tabletop, ablations of D18, both safety checks, pilot | 64,752 | 21,175,629 | 536,162 | 3.498 |
| 2026-12-26 | `gpt-6-luna` (version not recorded) | Safe Mobile, safety check, tests of the settings | 8,378 | 2,788,118 | 141,984 | 0.420 |
| 2026-12-26 | `nvidia/nemotron-3.5-lightning-30b-a3b` (version not recorded) | Safe Mobile, Mobile, safety check | 16,561 | 6,491,866 | 247,037 | 0 (free) |
| 2026-12-27 | `gpt-4o-mini` (`gpt-4o-mini-2024-07-18`) | Safe Mobile, `ca_introplan_key` (D30) | 4,259 | 1,566,416 | 37,007 | 0.257 |
| | | **Total** | **93,950** | | | **4.17** |

- **Where the numbers come from.** Calls and tokens are counted in the answer cache, so an answer that several planners share is counted once. Tokens of failed requests are not included.
- **Dollars are computed, not read from the bill:** tokens times the list price of 2026-12-26 (`gpt-4o-mini` $0.15 and $0.60, `gpt-6-luna` $0.125 and $0.50 per million prompt and output tokens),
  without the discount for prompts that the provider had cached. Compare them with the usage page of the provider before you quote them.
- **Commands.** They are in the manifests next to each `results/<model>/*.jsonl` (settings, date and commit).
- **Model version.** Since 2026-12-27 every new API record holds the exact version that the server reports, in the field `model`. Records from before that date have no such field, and the version cannot be recovered.
- **Cost per task.** See "Cost per request" in `results/<model>/report/README.md`.
