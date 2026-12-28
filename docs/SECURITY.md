# Safety and data boundaries

- Work with synthetic data by default. Only explicitly authorized, sanitized log excerpts may be sent to the configured model. External log analysis does not access or edit source.
- The local project allow-list limits the synthetic tool scope. Approved diagnostics are read-only. No automatic deployment or business actions.
- Before isolated testing, the existing workflow binds the review to the exact candidate report hash, verifies source hashes and preserves original source. Do not run untrusted generated code on a host with credentials or network access. A temporary directory is not a secure sandbox.
- Reviewer identities in this POC are self-entered; local artifacts are not tamper-proof. Enterprise deployment requires separate authorization, access control, approved infrastructure and hardened sandboxing.
- Keep API credentials in environment variables or password input, never in repository files. Do not commit generated Config.xlsx, Output/, actual logs, fixtures, databases, credentials, or company material.
- This personal portfolio repository should remain private until its contents and publication permissions are reviewed. It intentionally excludes private live-selector and driver-mutation experiments.
