# Prompt Version & Honest Evaluation Log

Legacy 40-prompt runs are explicitly labeled as the **Dev Set (used for tuning)** and are not presented as the headline generalization score.

## Version Score History

| Version | Dataset | Score (k/n) | 95% Wilson CI | Avg Latency | Notes |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **v1.0.0** | Dev set (used for tuning) | `72.5%` | — | `4.12s` | Legacy baseline before LangGraph rebuild |
| **v2.0.0** | Dev set (used for tuning) | `87.5%` (n=40) | `[73.89%, 94.54%]` | `28072.32 ms` | Optimized prompt for LangGraph, structured tool-calling, calendar lookup, and rescheduling |
| **v2.0.0** | Held-out (frozen eval) | **`30/35 (85.71%)`** | `[70.62%, 93.74%]` | — | Fresh unseen phrasing |
| **v2.0.0** | Tricky / adversarial | **`14/18 (77.78%)`** | `[54.78%, 91.0%]` | — | Ambiguity, dates, injection, out-of-scope |
