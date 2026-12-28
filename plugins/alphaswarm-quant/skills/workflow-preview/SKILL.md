---
name: workflow-preview
description: This skill applies when someone asks how the no-trade committee works or wants to inspect its contract without running a workflow.
---

# Inspect the committee contract

Use plain reads in the same shell throughout. If the CLI is missing, a read fails, a fresh sign-in is needed or anything differs from what was named, stop and tell the person why. Only the person signs in from their terminal. Never install the CLI, handle credentials, expose raw output or change settings.

1. Read `alphaswarm-cli connect status --output json` to check the saved connection. Exit 2 with “No hosted connection selected” means none is selected. Stop on any other error. The catalog reads go to the hosted API even if a connection is saved.
2. Read `alphaswarm-cli context show --output json`. Verify the active identity privately. Require a nonempty `active_context.active_workspace_id` matching `tenancy_headers["X-AlphaSwarm-Workspace"]`. Never substitute a profile default. Stop on missing or conflicting evidence.
3. Name the target and workspace from the reads. Give the hosted API route and the exact workspace ID. If either read reports the hosted deployment address (for example, `api_url`), name it without credentials or query parameters. Otherwise say the address was not reported. Respect any permission prompt. The catalog reads incur no run cost. List the first page of up to 50 workflows.

```text
alphaswarm-cli manage workflows list
```

4. If the committee is missing, say it was not visible on this page and stop. This does not prove absence. Only if `committee.investment_review` appears, repeat the connection and context reads. Stop on any change, including a change to the reported address. Then inspect it.

```text
alphaswarm-cli manage workflows get committee.investment_review
```

5. Compare the visible contract with the expected no-trade debate. Bull and Bear present opposing views. A Portfolio-Manager Judge reviews them. Check the two-round bound, $3.00 execution cap, call and time limits, and transcript or event trail. Report differences and unknowns. A preview cannot prove execution readiness.

State the workspace catalog source and research boundary once. Include only the relevant assumptions. Label any demo data “synthetic sample data”. Report a null number as “not defined” with the stated reason. Never fill it in. Stop at research for human review. Never run, replay, create, delete or halt a workflow. No advice, orders, trading or configuration changes.
