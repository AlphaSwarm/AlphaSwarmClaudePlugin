# What the plugins never do

Results are research or simulation for human review. They give no investment
advice. They never recommend buying, selling or holding anything. They do not
promote a strategy or claim that past results will continue.

- No order is placed. There is no direct broker contact, paper trading or live trading.
- Nothing is deployed. The plugins do not change platform settings.
- The plugins never ask for, read, print or store sign-in secrets or credential
  files. Sign in yourself in your terminal.
- The quant server and its guard make no network calls themselves. Workspace
  tools run a fixed set of read-only `alphaswarm-cli` commands. The CLI itself
  talks to your deployment. It may start a local controller and cache results
  as it does when you run it directly.
- The two manual examples use separate shell commands. They require
  confirmation, can cost money and create a run record. The guard reads the
  literal shell text. It cannot see program names supplied only at run time
  by variables set elsewhere, existing aliases or earlier function definitions.
  Check the command yourself even if the guard stays silent.
- A local price file stays in the project. The quant server reads it locally
  and returns results to Claude. Use only data you can share in those results.

Synthetic sample data must be labelled. Check the source, dates, costs and
assumptions with each result. If a file, tool, sign-in or service is missing,
expect an explanation. A missing result must never be replaced with sample data.
