# WatchBug AI

**Evidence-driven incident intelligence for Python automation.**

WatchBug is a local-first proof of concept for multi-project log discovery, incident grouping, root-cause analysis, controlled code proposals, regression validation, and agent telemetry. Its Smart mode performs scoped diagnostics locally and calls Claude only when reasoning is required.

## Demo

| Component | What it demonstrates |
|---|---|
| Incident management | Parse and group failures across synthetic VM/project folders |
| Executive overview | Current scenario and review status |
| Agent activity | Actual tool and model activity metadata, durations and returned usage |
| Smart investigation | Local rule-based routing, narrow source windows, scoped tools, configurable token budgets |
| Controlled validation | Reviewer approval and isolated regression tests; never modify original demo source |
| External log RCA | Optional, explicitly approved read-only, bounded log excerpt investigation |

```mermaid
flowchart TD
  L[Demo logs] --> I[Incident registry]
  I --> R{Smart router}
  R -->|Confirmed local evidence| D[Local diagnosis]
  R -->|Further reasoning| E[Evidence optimizer]
  E --> B[Token budget]
  B --> C[Claude]
  D --> V[Review]
  C --> V
  V --> T[Isolated validation]
  T --> A[Audit and metrics]
```

## Run locally

Python 3.12 is the target version. Use a disposable machine without company credentials or access.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
python -m pip install -r requirements.txt
python SetupDemo.py
python -m streamlit run Dashboard.py --server.address 127.0.0.1
```

Open http://localhost:8501 and select **Scan logs**. Local diagnostics and Offline reference mode do not require an API key. For Live Claude or Smart optimized, configure your own approved key via the environment or password input and authorize transmission of synthetic evidence. Choose a model available to your account. Never commit a key.

The application generates local runtime data from synthetic source fixtures; no logs, local paths, real customer data, or credentials are included in this repository.

## Tests

```bash
python -m unittest -v test_agent_activity.py Test_Cost_Optimization.py
python SmokeTest.py
python Benchmark_Cost_Optimization.py
```

- Reference smoke test: 16 synthetic cases and 32 generated logs; nine isolated patch-test validations and seven diagnosis acceptances.
- Smart routing: six of 16 synthetic cases can be diagnosed locally; ten require additional reasoning.
- Unit tests: 18 no-network tests.
- Live Claude API execution and local Windows browser rendering are not verified by these offline tests.

These are synthetic validation results, not production deployment, real-world business impact, or measured API savings.

## Scope and safety

This portfolio version uses generic synthetic business examples. It excludes any proprietary websites, company branding, production data, operational driver replacement, and live locator experiments. It does not deploy patches or run business transactions. The isolated regression runner is not a hardened security sandbox; only review and test generated code in a disposable offline environment. The local single-user POC has no enterprise authentication or tamper-proof audit trail.

Generated configuration, logs, reports, test data, and future knowledge databases are ignored by Git. See [security notes](docs/SECURITY.md).

## Roadmap

- [x] Log discovery, incident grouping, synthetic diagnostic tools
- [x] Root-cause analysis, reviewed proposals, isolated validation
- [x] Executive overview and agent-activity telemetry
- [x] Evidence optimization and token budgets
- [ ] Validated resolution knowledge base
- [ ] Intelligent incident correlation
- [ ] Automatic multi-VM collection
- [ ] Business impact and prioritization
- [ ] Enterprise authorization and deployment

Version: **v0.1.0 POC baseline**. No production readiness claim.
