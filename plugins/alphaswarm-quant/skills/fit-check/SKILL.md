---
name: fit-check
description: This skill applies when someone asks what AlphaSwarm could add to the open repository or wants a read-only assessment of project fit.
---

# Write a bounded fit memo in chat

1. Name the open repository and ask for explicit permission to inspect it read-only. Stop without confirmation. Never expand the scope to another root.
2. Inspect file and manifest names only. Limit inspection to 50 files and 2 MiB total. Skip links, version control, dependencies, virtual environments, builds, generated files, binaries and archives. Skip .env files and paths suggesting credentials, keys, tokens, secrets or certificates. Never inspect contents, settings, environment values or stored reports. Run no code, builds or shell commands.
3. Look for signs of existing strengths and possible gaps in data lineage, model routing, agent specifications, approvals and run records. A missing name proves nothing. If listing is unavailable or the tree is empty or unreadable, give one sentence explaining why and zero findings. Stop.
4. State the local evidence label and research boundary once for the memo. Give the scope and limits actually used. Include only the assumptions that affect findings, confidence and what could change the assessment. Give at most five findings, each with all five fields below.

   - Observed signal with a safe file or manifest name.
   - What AlphaSwarm could add.
   - What the person would receive, such as a run record with a stop reason.
   - One evidence tag. Use `source-implemented` for verified implementation, `deployment-to-confirm` for unverified availability or `preview` for an illustration. A filename alone cannot verify implementation.
   - A vendor-neutral pair. Pair the observed product with an equivalent or neutral interface, such as a warehouse connector with a table schema. Omit findings without a pair.

Do not estimate savings, delivery dates, performance or readiness. Give three prioritised review actions when supported and mark exactly one next step. This is research for human review. Give no investment advice or orders. Stop at the memo. Never implement changes, save a report, start a service or open a browser.

No server tool or CLI is needed. If asked about a missing tool, explain that this plugin's `quant` server needs Python 3.9 or newer as `python3`. Report `cli_not_installed` or `signed_out` separately. Only the person signs in from their terminal.
