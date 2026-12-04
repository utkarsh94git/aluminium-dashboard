# Aluminium procurement dashboard (free, self-updating where possible)

## Set up (about 10 minutes)
1. Create a **public** GitHub repo and upload everything in this folder (keep `.github/workflows/update.yml`).
2. Settings -> Pages -> Deploy from branch `main`, folder `/ (root)`. Your dashboard is at `https://<user>.github.io/<repo>/`.
3. Actions tab -> "Update dashboard data" -> Run workflow. Then it runs Mon-Fri 10:00 IST by itself.
4. Open the run log. It prints which fetches failed. A failed fetch keeps the last manual value and shows a warning on the page.

## What updates itself vs not
- Automatic (only one source is wired up): **USD/INR** from the free Frankfurter API (ECB reference rate, daily, not live market). Its prior value comes from the previous day. The INR/kg conversion, basis, backwardation, change %, signals, staleness flags and overall tally are recomputed on every run.
- **Not automatic:** LME, MCX, stocks, alumina, IEX, Coal India, China data and Indian premiums. I could not verify a free, machine-readable, permitted source for them, so they live in `inputs.json`. Edit values and dates there (GitHub web editor works); the next run, or a manual run, rebuilds the page.
- To automate more: add an entry to `sources.json` (type `json` or `regex`), test with `python fetch_data.py --test <id>`, then set `"enabled": true`. Check each site's terms first. The `mcx` entry is an untested template.
- Prices behind paywalls (BigMint, Argus, Fastmarkets) cannot be collected for free.

## Known limits
- Scheduled workflows on public repos are disabled after 60 days without repository activity; re-enable if the page warns that data is old.
- The page warns when data.json is over 3 days old, when a monthly/weekly item is stale, or when a fetch failed.
- Signals use simple thresholds (`sign`, `threshold_pct` in inputs.json). Items marked "analyst-set" carry a hand-written signal and reason.
