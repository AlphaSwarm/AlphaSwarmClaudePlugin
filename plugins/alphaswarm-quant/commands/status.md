---
description: Check Python, server, CLI and workspace access
---

Check `python3 --version` in Bash. On this plugin's `quant` server call `sample_catalog` without arguments and `client_status` without arguments. Do not show catalog entries. A missing tool may mean the server failed to start. Even on success check the status fields below.

Answer in at most eight lines. Use one short line per item, no heading or follow-up.

1. Python version or failure. The server requires Python 3.9 or newer as `python3`.
2. Server response or failure. Label the catalog check “synthetic sample data”.
3. CLI installation and version from `result.cli_installed` and `result.cli_version`.
4. Sign-in from `result.signed_in`. Distinguish `signed_out` from `cli_not_installed`.
5. Active `result.workspace` or the safe `result.reason`.
6. Available features. Local tools need no account. Workspace reads need access.
7. Shell availability. Report `result.shell_uses_same_program` as information only. Preview and manual runs check access in their own shell.
8. Research and simulation for human review. No advice or orders.

Fold `data.label` and `boundary` into these lines once. Include only the relevant `assumptions`. Say “not proven” for unchecked items. Distinguish `not_found` (missing item), `unreachable` (service unavailable) and `not_configured` (no backend) on the affected line. Never read credentials, sign in, install, run examples or change settings.
