# Prompt Version & Honest Evaluation Log

Legacy 40-prompt runs are explicitly labeled as the **Dev Set (used for tuning)** and are not presented as the headline generalization score.

## Version Score History

| Version | Dataset | Score (k/n) | 95% Wilson CI | Avg Latency | Notes |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **v1.0.0** | Dev set (used for tuning) | `72.5%` | — | `4.12s` | Legacy baseline before LangGraph rebuild |
| **v2.0.0** | Dev set (used for tuning) | `87.5%` (n=40) | `[73.89%, 94.54%]` | `28072.32 ms` | Optimized prompt for LangGraph, structured tool-calling, calendar lookup, and rescheduling |
| **v2.0.0** | Held-out (frozen eval) | **`30/35 (85.71%)`** | `[70.62%, 93.74%]` | — | Fresh unseen phrasing |
| **v2.0.0** | Tricky / adversarial | **`14/18 (77.78%)`** | `[54.78%, 91.0%]` | — | Ambiguity, dates, injection, out-of-scope |
| **v2.1-frozen** | Dev set (used for tuning) | `95.0%` (n=40) | `[83.5%, 98.62%]` | `6391.02 ms` | Optimized prompt for LangGraph, structured tool-calling, calendar lookup, and rescheduling [Model: nvidia/nemotron-3.5-super-vl-120b-a12b] |
| **v2.1-frozen** | Held-out (frozen eval) | **`31/35 (88.57%)`** | `[74.05%, 95.46%]` | — | Fresh unseen phrasing |
| **v2.1-frozen** | Tricky / adversarial | **`13/18 (72.22%)`** | `[49.13%, 87.5%]` | — | Ambiguity, dates, injection, out-of-scope |
| **v2.1-lightning** | Dev set (used for tuning) | `90.0%` (n=40) | `[76.95%, 96.04%]` | `24106.79 ms` | Optimized prompt for LangGraph, structured tool-calling, calendar lookup, and rescheduling [Model: nvidia/nemotron-3.5-lightning-30b-a3b] |
| **v2.1-lightning** | Held-out (frozen eval) | **`32/35 (91.43%)`** | `[77.62%, 97.04%]` | — | Fresh unseen phrasing |
| **v2.1-lightning** | Tricky / adversarial | **`14/18 (77.78%)`** | `[54.78%, 91.0%]` | — | Ambiguity, dates, injection, out-of-scope |
| **v2.1-ultra** | Dev set (used for tuning) | `92.5%` (n=40) | `[80.14%, 97.42%]` | `12214.67 ms` | Optimized prompt for LangGraph, structured tool-calling, calendar lookup, and rescheduling [Model: nvidia/nemotron-3-ultra-550b-a55b] |
| **v2.1-ultra** | Held-out (frozen eval) | **`30/35 (85.71%)`** | `[70.62%, 93.74%]` | — | Fresh unseen phrasing |
| **v2.1-ultra** | Tricky / adversarial | **`13/18 (72.22%)`** | `[49.13%, 87.5%]` | — | Ambiguity, dates, injection, out-of-scope |
| **v2.1-traced** | Dev set (used for tuning) | `95.0%` (n=40) | `[83.5%, 98.62%]` | `6770.77 ms` | Optimized prompt for LangGraph, structured tool-calling, calendar lookup, and rescheduling [Model: nvidia/nemotron-3.5-super-vl-120b-a12b] |
| **v2.1-traced** | Held-out (frozen eval) | **`31/35 (88.57%)`** | `[74.05%, 95.46%]` | — | Fresh unseen phrasing |
| **v2.1-traced** | Tricky / adversarial | **`14/18 (77.78%)`** | `[54.78%, 91.0%]` | — | Ambiguity, dates, injection, out-of-scope |
