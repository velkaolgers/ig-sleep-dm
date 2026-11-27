# Instagram comment → DM (The Deep Sleep Method)

When someone comments a keyword (default **SLEEP**) on a recent post or reel, they get one private reply (DM) with the free guide link.

- Official Instagram API (Instagram Login) only.
- Runs free on GitHub Actions every ~10 minutes.
- One DM per comment, only for comments from the last 7 days (Meta's rule).
- `state.json` holds only comment IDs that already got a DM (no names).

## Settings (repo → Settings → Secrets and variables → Actions)
| Name | Type | What |
|---|---|---|
| `IG_TOKEN` | Secret | Long-lived Instagram token |
| `GUIDE_URL` | Variable | Optional, link to the guide (default https://mylife.coach/deep-sleep-guide) |
| `KEYWORDS` | Variable | Optional, e.g. `SLEEP,SLAAP` |
| `DM_TEXT` | Variable | Optional message; `{link}` becomes the guide link |
