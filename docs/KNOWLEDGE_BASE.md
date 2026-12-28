# Phase 8 — Validated resolution knowledge base

## Demonstrate the feedback loop

1. Generate new synthetic incidents with `python SetupDemo.py`, open Streamlit, and select **Scan logs**.
2. Choose **Offline reference** and investigate D001 (SubscriptionBilling).
3. Review the diff and enter a reviewer name and notes. Approve isolated testing only in a disposable offline environment. The expected result is 2/3 passing before and 3/3 after; the original source stays unchanged.
4. Open **Knowledge Center**. A learned resolution and its provenance are now searchable by project.
5. Run `python SetupDemo.py` again to generate a fresh instance. Scan again and choose **Local + knowledge only**. Investigate the new D001 incident.
6. Confirm the investigation route is **Validated knowledge**, model requests = 0, recorded tokens = 0, and the fix is still only a proposal. Repeat the review and validation. The Knowledge Center counts its reuse and revalidation separately.

No Claude key is needed for this demonstration. The reference answer is deterministic; it does not represent a live Claude result. Existing historical reviews are not imported automatically. The automated reference smoke-test identity is explicitly excluded from learning.

## Guardrails

- SQLite stores reviewed resolutions locally in `Output/Knowledge/knowledge.sqlite3`, outside Git.
- Learn only after a persisted hash-bound review with successful existing regression validation or accepted evidence-only diagnosis. Reviewer labels are self-attested in this single-user POC, not authenticated identities.
- Automatic proposal reconstruction requires one unambiguous, active, validated code fix for the same project and incident fingerprint; exact source and test bytes plus case/contract identity; and freshly retrieved matching required diagnostic evidence.
- Historical diagnoses can be searched but never generate automatic repairs. Reconstructed code is subject to existing read-only proposal checks and fresh developer review/tests. Rejection or failed revalidation disables the reused entry. Changed evidence or source prevents reuse.
- Smart mode routes to the local diagnosis, then exact knowledge, then budget-controlled Claude. Local + knowledge only never calls Claude and stops if neither safe route is available.
- Keyword search is always local and project scoped. Similarity is advisory and cannot authorize reuse.
- Optional semantic search: install `requirements-knowledge.txt`, provide an already acquired, approved compatible local SentenceTransformer model via `WATCHBUG_EMBEDDING_MODEL` (its local directory), and enable semantic search in the Knowledge Center. FAISS ranks local matches; the feature disables remote code and model downloading and falls back to lexical search for unavailable dependencies/model. Do not point it at a model you do not trust. This optional path has not been runtime-tested.
- Knowledge and trace data are not tamper-proof. Do not use with production code, logs, personally identifiable information, or credentials. No automatic patch applies, system changes, or business execution. The regression runner is not a hardened security sandbox.

## Acceptance checks

Run `python KnowledgeSmokeTest.py`. It uses a disposable copy of the source fixtures and a mocked Claude-client guard; it never touches the existing local reports or knowledge database.

| Check | Expected result |
|---|---|
| Automated smoke identity | No resolution learned |
| Reviewed valid patch + search | Learned once; other projects cannot retrieve it |
| Repeat incident | Zero-API candidate; new review; 2/3 → 3/3 tests; original files untouched |
| Mismatched evidence/source identity | Changed tests, evidence, fingerprint or project prevent reuse |
| Rejected reuse | Learned entry disabled; another incident cannot reuse it |
| Evidence-only diagnosis | Searchable; never used for automatic code proposals |

The measured zero tokens apply to this exact offline reuse test. No inference quality, invoice savings, production recovery, or enterprise deployment claim is made. Live Claude, Windows browser rendering, and optional embedding runtime require separate validation.
