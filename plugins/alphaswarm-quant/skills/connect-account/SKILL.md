---
name: connect-account
description: This skill applies when someone wants to connect a workspace, check CLI access or understand why account features are unavailable.
---

# Check access without changing it

Call `client_status` without arguments on this plugin's `quant` server. If the tool is missing, say the server may not have started. It needs Python 3.9 or newer as `python3`. Stop without guessing the account state.

1. Even on `ok: true`, check `result.cli_installed`, `result.cli_version`, `result.signed_in`, `result.workspace` and `result.reason`. Report only the relevant status and workspace. Leave the principal private.
2. If absent or `cli_not_installed`, explain that the person needs the AlphaSwarm CLI for workspace access. Do not install it. If signed out or `signed_out`, explain that the person signs in themselves in their own terminal. Never perform sign-in or ask for, read or display credentials. Stop until the person requests a new check.
3. If no workspace is active, say so and leave selection to the person. Distinguish `not_found` (missing item), `unreachable` (service unavailable) and `not_configured` (no backend). Give the safe reason and stop on failure. Local tools need no account. If connected, offer the `browse-workspace` skill for a read. A sign-in alone proves no further permissions.

State `data.label` and `boundary` once. Include only the `assumptions` that affect the figures shown. For a null number say “not defined” with the stated reason. Never fill it in. Say “synthetic sample data” if referring to demo data. This check is for human review. Give no advice or orders. Stop before any run or configuration change.
