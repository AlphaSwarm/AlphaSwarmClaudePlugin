---
name: company-primer
description: This manual skill applies when someone explicitly requests a recorded research-only company primer for a ticker and date.
disable-model-invocation: true
---

# Run one research-only primer

## Verify access and target

Use the same shell for all reads and the run. Keep the program, environment and sign-in unchanged. If the CLI is missing, a read fails, access is unclear or a fresh sign-in is needed, stop and tell the person why. Only the person signs in from their terminal. Never install the CLI, handle credentials, show raw output or change settings.

1. Read `alphaswarm-cli connect status --output json`. A selected connection routes the run to a different backend from the hosted description. Stop if one is selected. The only known no-selection result is exit 2 with “No hosted connection selected.” Stop on any other error.
2. An environment override takes precedence over the saved connection. Never add a connection option. Identify the override variable named under `--connection` in the `agents run` help. Substitute its name for NAME in `test -z "${NAME:-}"`. Require exit zero (empty or unset). Never print the value. Stop on a nonempty or unknown override. With neither selector, the target is the hosted API.
3. Read `alphaswarm-cli context show --output json`. Verify the active identity privately. Require a nonempty `active_context.active_workspace_id` matching `tenancy_headers["X-AlphaSwarm-Workspace"]`. Never substitute a profile default. Stop on missing or conflicting evidence.
4. Read `alphaswarm-cli agents describe analysis.company_primer --output json` on the hosted API. Verify the name, research-only scope and declared cap of $1.00. Record the version or hash for comparison if supplied. Stop on any discrepancy. The CLI may check `agent:execute` early. The server decides permission.

## Confirm one run

Ask for one ticker (letters, digits, dots or hyphens) and a valid as-of date (YYYY-MM-DD). Never infer them. Refuse a single quote, line break, control character or invalid input and ask the person to rephrase. Each value must be a JSON string inside a single-quoted shell argument. Example for ticker 1234 on 2026-06-30 — `--input 'ticker="1234"' --input 'as_of="2026-06-30"'`.

Name the target and workspace from these reads. Give the hosted API route and the exact workspace ID. If either read reports the hosted deployment address (for example, `api_url`), name it without credentials or query parameters. Otherwise say the address was not reported. Show the inputs, research-only scope and $1.00 cap. This writes a recorded run and may cost money. Missing models, providers or data can cause failure. Ask for explicit confirmation of this run and cost in the same conversation. Wait. The initial request and a shell prompt do not count.

Only after confirmation, substitute the validated text below. Repeat all checks in the same shell immediately before submission. Compare the program, identity, target, reported address, workspace, specification, cap and inputs with what was confirmed. If anything differs or cannot be verified, stop and explain. Never transfer approval to a changed run.

Run once in Bash. Respect the permission prompt. Never retry. The CLI itself may ask for a fresh sign-in during the run and may repeat the request once sign-in is granted. If that happens, stop and tell the person. Never complete the challenge or submit another request.

```text
alphaswarm-cli agents run analysis.company_primer --input 'ticker="<TICKER>"' --input 'as_of="<YYYY-MM-DD>"' --output json
```

Check JSON status even on exit zero. Report status, run ID, recorded cost, version or hash, findings, missing data and citation limits. State the workspace source and research boundary once. Include only the relevant assumptions. Label any demo data “synthetic sample data”. For a null number say “not defined” with the stated reason. Never fill in a missing number.

Report any CLI failure safely and stop. Never contact a broker directly. Stop at research for human review. No advice, forecasts, orders, trading, promotion or deployment.
