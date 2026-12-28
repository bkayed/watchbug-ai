# WatchBug AI

**Evidence-driven incident intelligence for Python automation.**

Detect failures across projects, investigate root causes with scoped diagnostic tools, propose minimal fixes, and validate them before a developer takes action. WatchBug combines deterministic diagnostics with Claude reasoning and bounded evidence collection — without automatically changing production code.

[![Offline tests](https://github.com/bkayed/watchbug-ai/actions/workflows/offline-ci.yml/badge.svg?branch=main)](https://github.com/bkayed/watchbug-ai/actions/workflows/offline-ci.yml)
![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB)
![Streamlit](https://img.shields.io/badge/UI-Streamlit-FF4B4B)
![Status](https://img.shields.io/badge/Status-POC-F79745)

[**Quick start**](#quick-start) · [**Architecture**](#architecture) · [**Validation**](#validation-results) · [**Roadmap**](#roadmap)

## See the workflow

![WatchBug: detection, investigation, patch review, regression validation and local routing](docs/media/watchbug-demo.gif)

*Animated walkthrough based on actual recorded offline reference results. Synthetic cases and deterministic reference answers; not a capture of the live Streamlit UI or a live Claude response.*

[Watch the MP4 walkthrough](docs/media/watchbug-demo.mp4) · [View the recorded test evidence](docs/validation-results.json)

## Why WatchBug?

When many automations fail, developers must manually search logs, identify the affected stage, collect evidence, and decide whether the problem is a code bug or an environmental issue. WatchBug organizes that workflow into a reviewable incident lifecycle.

| Capability | What it delivers |
|---|---|
| **Multi-project discovery** | Scan configured synthetic VM/project folders and correlate related log events. |
| **Root-cause investigation** | Read relevant logs, source and business rules using scoped tools. |
| **Intelligent diagnostics** | Identify browser/version mismatches, missing drivers, connectivity failures, missing/stale input files and schema problems in controlled synthetic fixtures. |
| **Cost-aware agent routing** | Prefer confirmed local diagnosis; limit evidence and tool availability; enforce configurable Claude token budgets when further reasoning is needed. |
| **Controlled fix validation** | Generate minimal code proposals, require review, and compare unchanged regression tests before and after the candidate. |
| **Executive overview & observability** | Track incidents, review status, investigation steps, recorded model usage and estimated costs in Streamlit. |
| **Read-only external log investigation** | Explicit approval and bounded log excerpts; no automatic production changes. |

## Architecture

```mermaid
flowchart TD
    L["Project logs"] --> I["Incident registry"]
    I --> R{"Smart router"}
    R -->|"Evidence confirms diagnosis"| D["Local diagnostics"]
    R -->|"Further reasoning required"| E["Evidence optimizer"]
    E --> B["Token budget"]
    B --> C["Claude + scoped tools"]
    D --> V["Developer review"]
    C --> V
    V --> T["Isolated regression validation"]
    T --> A["Audit, metrics and dashboard"]
```

**Design principles:** evidence before conclusions; local processing before API calls; review before execution; test against the original baseline. The current public baseline is a single-user POC, not an unattended recovery system.

## Quick start

Use **Python 3.12** on a disposable test machine, without company credentials or access.

```bash
git clone https://github.com/bkayed/watchbug-ai.git
cd watchbug-ai
python -m venv .venv

# Activate the virtual environment:
# Windows CMD: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate

python -m pip install -r requirements.txt
python SetupDemo.py
python -m streamlit run Dashboard.py --server.address 127.0.0.1
```

Open [localhost:8501](http://localhost:8501), choose **Scan logs**, then select **Offline reference** to try all synthetic scenarios without a Claude API key. Choose **Local diagnostics only** to test deterministic diagnostics. Smart optimized and Live Claude modes require an approved API key for model calls and explicit consent to send synthetic evidence. Choose a model available to your account.

### Suggested first demo

1. Investigate **D001 — SubscriptionBilling** using Offline reference.
2. Review the proposed missing-payment fix and submit approval for isolated regression testing.
3. Observe **2/3 tests passing before → 3/3 after** with original source preserved.
4. Switch to Local diagnostics only and investigate a supported configuration/data case, such as **D005 — SubscriptionDriverFailure** (synthetic driver-version mismatch).
5. Open **Agent Activity** to inspect actual tool steps and timing.

## Validation results

| Offline test evidence | Result |
|---|---:|
| Synthetic reference scenarios | 16/16 |
| Unit tests | 18/18 |
| Generated synthetic logs | 32 |
| Isolated code-fix validations | 9 |
| Diagnosis acceptances | 7 |
| Incidents diagnosed by deterministic local routing | 6/16 |
| Incidents requiring further reasoning | 10/16 |

Run the automated tests:

```bash
python -m unittest -v test_agent_activity.py Test_Cost_Optimization.py
python SmokeTest.py
python Benchmark_Cost_Optimization.py
```

See [validation-results.json](docs/validation-results.json) for the recorded evidence and [GitHub Actions](https://github.com/bkayed/watchbug-ai/actions) for CI. These are synthetic offline results, not measured production uptime, cost savings, or live Claude quality. The cost benchmark measures evidence size rather than billed tokens. The live Claude and Windows browser paths require separate verification.

## Roadmap

| Capability | Status |
|---|---|
| Discovery, incident grouping and diagnostics | Implemented |
| RCA, developer review and regression tests | Implemented |
| Executive overview and agent activity | Implemented |
| Cost-aware routing and token budgets | Implemented |
| Validated resolution knowledge base | [Implemented on feature branch — review PR #1](https://github.com/bkayed/watchbug-ai/pull/1) |
| Intelligent incident correlation | Planned |
| Automatic multi-VM collection | Planned |
| Business impact and prioritization | Planned |
| Enterprise authorization and deployment | Planned |

The [Knowledge Base feature](https://github.com/bkayed/watchbug-ai/tree/feature/knowledge-base) adds reviewed resolution memory and exact-match, zero-API candidate reuse with fresh validation. It is not yet merged into the public baseline.

## Scope & safety

This is a sanitized portfolio project with generic synthetic examples. It contains no production logs, real customer data, company branding, private operational configurations, or actual credentials. Generated config, logs, reports, and databases are ignored by Git.

No automatic deployment, driver replacement, live locator repair, or business transactions are included in this public baseline. The isolated test runner is **not a hardened security sandbox**; review proposed changes and run synthetic tests in a disposable offline environment. The POC does not include enterprise authentication or tamper-proof audit trails.

See [security notes](docs/SECURITY.md) for restrictions.

---

**Built by [Batool Kayed](https://github.com/bkayed).**  
AI engineering · Agentic workflows · Intelligent automation

Current baseline: **v0.1.0 POC** (development version, not a production release).
