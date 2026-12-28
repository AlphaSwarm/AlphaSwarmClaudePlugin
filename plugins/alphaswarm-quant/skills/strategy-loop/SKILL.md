---
name: strategy-loop
description: This manual skill applies when someone explicitly requests a recorded simulation loop with bounded iterations and out-of-sample evidence.
disable-model-invocation: true
---

# Run one simulation loop

## Verify access and target

Use the same shell for all reads and the run. Keep the program, environment and sign-in unchanged. If the CLI is missing, a read fails, access is unclear or a fresh sign-in is needed, stop and tell the person why. Only the person signs in from their terminal. Never install the CLI, handle credentials, show raw output or change settings.

1. Read `alphaswarm-cli connect status --output json`. A selected connection routes the run to a different backend from the hosted description. Stop if one is selected. The only known no-selection result is exit 2 with “No hosted connection selected.” Stop on any other error.
2. An environment override takes precedence over the saved connection. Never add a connection option. Identify the override variable named under `--connection` in the `agents run` help. Substitute its name for NAME in `test -z "${NAME:-}"`. Require exit zero (empty or unset). Never print the value. Stop on a nonempty or unknown override. With neither selector, the target is the hosted API.
3. Read `alphaswarm-cli context show --output json`. Verify the active identity privately. Require a nonempty `active_context.active_workspace_id` matching `tenancy_headers["X-AlphaSwarm-Workspace"]`. Never substitute a profile default. Stop on missing or conflicting evidence.
4. Read `alphaswarm-cli agents describe backtest.strategy_loop --output json` on the hosted API. Verify the name, simulation-only scope and declared cap of $2.00. Record the version or hash for comparison if supplied. Stop on any discrepancy. The CLI may check `agent:execute` early. The server decides permission.

## Confirm one simulation

Collect the person's thesis and verify suitable historical data in the target workspace. Never substitute a universe, source or vendor. Refuse empty text, a single quote, a line break or a control character and ask the person to rephrase. Preserve all other text. Encode it as a JSON string, escaping backslashes as `\\` and double quotes as `\"`. Put the escaped contents between the template's double quotes. Keep the outer single quotes. Never evaluate the text. Example for the literal thesis null — `--input 'thesis="null"'`. Likewise, [1,2] becomes `--input 'thesis="[1,2]"'`.

Name the target and workspace from these reads. Give the hosted API route and the exact workspace ID. If either read reports the hosted deployment address (for example, `api_url`), name it without credentials or query parameters. Otherwise say the address was not reported. Show the original thesis, data, simulation-only scope and $2.00 cap. Explain the required out-of-sample evidence. This writes a recorded run and may cost money. Data or engine failures are possible. Ask for explicit confirmation of this run and cost in the same conversation. Wait. The initial request and a shell prompt do not count.

Only after confirmation, substitute the validated text below. Repeat all checks in the same shell immediately before submission. Compare the program, identity, target, reported address, workspace, specification, cap and inputs with what was confirmed. If anything differs or cannot be verified, stop and explain. Never transfer approval to a changed run.

Run once in Bash. Respect the permission prompt. Never retry. The CLI itself may ask for a fresh sign-in during the run and may repeat the request once sign-in is granted. If that happens, stop and tell the person. Never complete the challenge or submit another request.

```text
alphaswarm-cli agents run backtest.strategy_loop --input 'thesis="<THESIS>"' --output json
```

Check JSON status even on exit zero. Give status, run ID, cost, version or hash, iterations, strongest reported out-of-sample evidence, stop reason, confidence, rationale and failures. Flag missing evidence. State the workspace source and research boundary once. Include only the relevant assumptions. Label any demo data “synthetic sample data”. For a null number say “not defined” with the stated reason. Never fill in a missing number.

Report any CLI failure safely and stop. Stop at simulation for human review. No verdict, advice, forecasts, orders, paper or live trading, promotion, bots or deployment.
