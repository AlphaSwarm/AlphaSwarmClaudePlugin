---
name: tour
description: This skill applies when someone asks what AlphaSwarm can do, what works without an account, or where to start.
---

# Choose one next step

1. Identify one goal. Ask one short question if the goal is unclear. Show at most three relevant capabilities. For each, name the action, the output and what has been verified.
2. Without an account, explain local research on synthetic sample data or a price file in the project. Examples include a performance table, a risk breakdown or a fixed-rule simulation. Pricing uses supplied inputs. A repository fit memo requires permission.
3. With a signed-in CLI and active workspace, explain catalog and run history reads. The person can also request a no-trade workflow preview or manually start a capped example after a separate confirmation. Never start one on a tour.
4. For evidence, call `sample_catalog` without arguments on this plugin's `quant` server for the sample, or `client_status` without arguments for a requested account check. Use `result` only on `ok: true`. Check `cli_installed`, `signed_in` and `workspace`. A visible feature does not prove readiness.

Use `source-implemented` for observed support, `deployment-to-confirm` for unverified workspace features and `preview` for illustrations. State `data.label` and `boundary` once. Include only the `assumptions` that affect the figures shown. For a null number say “not defined” with the stated reason. Never fill it in. Say “synthetic sample data” for demo data. Keep to research or simulation for human review. Give no advice, forecasts or orders.

If a tool is missing, say the server may not have started. It needs Python 3.9 or newer as `python3`. Report `cli_not_installed`, `signed_out`, no workspace or another failure as observed. Distinguish `not_found` (missing item), `unreachable` (service unavailable) and `not_configured` (no backend). Only the person signs in from their terminal. Never handle credentials or invent a catalog. End with exactly one next step suited to the goal, such as `/alphaswarm-quant:demo`. Stop there.
