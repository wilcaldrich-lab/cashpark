# CashPark

Idle-cash scoreboard: verified brokerage sweeps, money market funds, T-bills, and FDIC benchmarks.

**Live:** https://cashscoreboard.com/

Not investment advice. Rates change; confirm on issuer pages. See disclosures and methodology pages.

GitHub Pages serves from `main` branch root. On weekday afternoons the Action refreshes T-bill daily quotes from U.S. Treasury Daily Treasury Bill Rates (published XML feed or JSON API, whichever is newer) and auction rows from TreasuryDirect.

`api/` has to stay in this repository. The Vercel download functions (`api/download.js`, `api/download-planner.js`, `api/session.js`) load product and price ids through `require('./catalog.json')` in `api/_lib.js`. Deleting or emptying `api/catalog.json` would break that project. GitHub Pages publishes the repository root, so `https://cashscoreboard.com/api/catalog.json` remains reachable even though `robots.txt` asks crawlers not to fetch `/api/`. The Stripe ids in that file are the public checkout identifiers those functions already send to Stripe. They are not secret keys.
