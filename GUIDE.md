# Football Web Guide

[Back to project overview](./README.md)

A Flask app for football standings, player and team profiles, top scorers, assists, and honours. It reads football data from FotMob and uses MongoDB for cache and honours data.

## Statistics and competition coverage

The **Team Stats** page shows FotMob's published team-level stat leaderboards for the selected league and season. It includes available attacking, defending, discipline, and general metrics; individual stat feeds can be unavailable independently. Use the league and season selectors on the page to compare competitions and seasons.

In **League only** mode, Top All Leagues includes each player's average FotMob rating for the selected league season on the Scorers, Assists, and G+A tabs. Ratings use the shared league-stat cache, do not change the ranking, and exclude cup matches. Missing ratings are shown as `—`; rating request failures are logged without hiding the other statistics.
Ratings above 8 use a solid green badge; ratings above 7 up to 8 use a light green badge.
G+A shows the `(goals+assists)` breakdown only when both values are available, including actual zero values. If either is missing, only the total is displayed.

Use the **League only / All club competitions** switch in the Top All Leagues header to include official cup matches. The selected scope is preserved across the three tabs and the season selector. All-club mode includes only contributions for clubs in that season's Top 5 league tables, including cup-only scorers; national teams, friendlies, and contributions for clubs outside those tables are excluded.

Coverage includes domestic cups, league cups, supercups, UEFA competitions and their separately available qualifying rounds, the Club World Cup, and the FIFA Intercontinental Cup where FotMob provides player statistics. The page lists included competitions and explicitly warns about omitted or temporarily unavailable feeds; these are **partial totals**, not a guarantee of complete cup coverage. A competition with no matches played by eligible clubs is not counted yet. Supercups and calendar-year editions are assigned by the first fixture date within July–June; the whole Club World Cup edition belongs to the season in which it starts, even if its final is in July.

When a supercup has no competition-level player feed, completed eligible fixtures are read from FotMob's match-details API and cached individually. Goals, assists, minutes, and rated appearances are normalized into the same season totals without fetching player profiles or counting a match twice. Match identity, lineup coverage, and goals are validated against the final score. Unused substitutes do not add appearances; own goals and shootout goals do not add player goals. Missing xG/xA values remain unavailable rather than becoming zero. Failed or incomplete match data remains visible in the coverage warning and is retried rather than cached as a complete result.

All-club rating is an approximate weighted mean of published competition averages, using the number of rated appearances rather than an unweighted mean. Unrated matches are excluded. Minutes, appearances, xG, and xA show `—` when coverage cannot establish a full total. All three tabs share a season-total cache (15 minutes for the current season, 24 hours for past seasons); cold loads fetch competition datasets with at most five workers rather than fetching individual player profiles. The independent Transfermarkt worker refreshes the current season every 10 minutes and historical seasons every 24 hours through shared MongoDB. The app remains available while those background warm-ups run. Incomplete aggregates are cached for the same TTL, then retried on the next worker refresh.

## Run with Docker Compose (Atlas or local MongoDB)

1. Copy `.env.example` to `.env`.
2. Choose one MongoDB target:
   - **Atlas:** keep `MONGO_URI`, set it to your Atlas connection string, and set `MONGO_DB_NAME` to the intended database. URL-encode special characters in the connection string's username and password. Alternatively, for the existing `cluster0.wbx8bpm.mongodb.net` cluster, keep `username` and `password` and leave `MONGO_URI` and `MONGO_HOST` unset; the code constructs the Atlas URI and escapes credentials automatically.
   - **Local:** comment out or remove `MONGO_URI`, then set `MONGO_HOST=mongodb`, `MONGO_PORT=27017`, `MONGO_USER`, and `MONGO_PASS`. Compose uses the same username and password to initialize a local MongoDB admin user and connect the app. This initialization only happens when `data/` is empty; if it already contains a database created without authentication, create the user in that database rather than deleting the data. Compose starts the local `mongo:4.4.29` service only when its `local-mongo` profile is enabled. MongoDB files are stored in the host-side `data/` directory next to `docker-compose.yml`, mounted at `/data/db`; the directory is excluded from Git. MongoDB 4.4 is end-of-life; use this only when that version is specifically required, not for a new production deployment.
3. Replace the admin credentials and `FLASK_SECRET_KEY` placeholders. Set `COOKIE_SECURE=false` for local HTTP testing; use `true` behind HTTPS in production.
4. Start the app with Atlas:

   ```bash
   docker compose up --build
   ```

   Or start it with local MongoDB:

   ```bash
   docker compose --profile local-mongo up --build
   ```

5. Open [http://127.0.0.1:5001](http://127.0.0.1:5001). `/healthz` reports process liveness; `/readyz` checks MongoDB connectivity.

Compose starts the app and a separate Transfermarkt worker, loading `.env` for both with `env_file`. Both use the selected MongoDB target. `MONGO_USER` and `MONGO_PASS` are used for local MongoDB; when `MONGO_URI` is set for Atlas, its credentials must be included in that URI and these two variables do not override it. The worker image includes Playwright, Chromium, and BeautifulSoup. It stores a daily top-30 snapshot in MongoDB, matches names to FotMob profiles where possible, and prewarms current-season all-club statistics every 10 minutes. Player headshots and main league logos are preloaded by the worker; other FotMob player, club, and league images are cached on first request in the host-side `media-cache/` directory, shared by both containers and excluded from Git. Set `MEDIA_CACHE_GID` in `.env` to the host's group ID (`id -g`), then make the cache directory host-owned and group-writable/setgid (the Quick start commands do this); both containers receive that group, allowing host-run and container-run processes to share cached files. The app displays the player list on the Transfermarkt page and exposes JSON at `/api/transfermarkt/players`. `.env` remains excluded from the image and Git.

## Run without Docker

For Atlas, configure `MONGO_URI` in `.env`. For local MongoDB, comment out or remove `MONGO_URI` and set `MONGO_USER` and `MONGO_PASS`. Start only the MongoDB service from Compose; its port is published to `127.0.0.1` for the host app:

```bash
docker compose --profile local-mongo up -d mongodb
```

Set `COOKIE_SECURE=false` for local HTTP. Install dependencies, then run against local MongoDB with a host override (`mongodb` is the Compose service name and is only resolvable inside Docker):

```bash
pip install -r requirements.txt
MONGO_HOST=127.0.0.1 python3 app.py
```

The development server binds to `127.0.0.1:5001` and has debugging disabled. Ensure `media-cache/` is writable by the host user running both the app and worker.
Run `python transfermark_worker.py` in a separate terminal before or alongside `python app.py`. The worker requires `requirements.transfermark.txt` and a locally installed Playwright Chromium browser. It prewarms the current season and all historical seasons listed by FotMob; allow the worker time to fill the cache before opening those pages. Both processes must use the same MongoDB database; the in-memory fallback cache is not shared across processes.

```bash
pip install -r requirements.transfermark.txt
python -m playwright install chromium
python transfermark_worker.py
```

In another terminal, run `python app.py`.

The existing `username` and `password` configuration works in both development and production when neither `MONGO_URI` nor `MONGO_HOST` is set. It targets `cluster0.wbx8bpm.mongodb.net`; use `MONGO_URI` for another Atlas cluster. `MONGO_URI` always takes priority. `MONGO_USER` and `MONGO_PASS` belong to the separate host-based MongoDB configuration and are not needed for Atlas.

## Production notes

- Rotate any credentials or API keys that may have been exposed. Keep `.env` out of Git and Docker build contexts.
- Configure the intended Atlas connection using `MONGO_URI` or the existing `username`/`password` settings described above, and set `MONGO_DB_NAME`. Configure Atlas network access and a database user with only the required permissions. Changing a connection string does not copy data or rotate the database user's password.
- When running the image without Compose, inject configuration with a private runtime env file, including `APP_ENV=production`, `FLASK_SECRET_KEY`, `ADMIN_USER`, `ADMIN_PASS`, and the Atlas settings; use `COOKIE_SECURE=true` behind HTTPS.
- `docker compose` runs Gunicorn as an unprivileged user. The app port is bound to localhost; put Caddy or another HTTPS reverse proxy in front of it.
- Keep `COOKIE_SECURE=true` in production and protect `/admin` behind VPN or an IP allowlist in addition to its login.
- After 1 August UTC each year, the next visit to a player profile schedules a background Wikipedia check for individual awards. Verified profiles are not refreshed; for other profiles, only new awards and years are added, without deleting existing honours. For players without a saved Wikipedia page, a newly found page is used only if its birth date matches FotMob. Refresh is best effort: failures or a busy worker are retried on a later visit, and the visitor may need to reload to see completed updates. Awards announced after the annual check may not appear until the next check or a manual edit. The admin form still supports explicit seeding and can overwrite all honours.
- Individual awards include Premier League Player of the Season, Premier League Playmaker of the Season, and club Player/Players' Player of the Year or Season awards when listed on the player's Wikipedia honours page. Monthly awards, team-of-the-year selections and runners-up remain excluded. Updates to the supported award rules trigger one additional check on the next visit, even for an already-checked season; verified profiles remain protected.
- FotMob data is fetched from public pages/endpoints and may change or become unavailable. The app returns a temporary-unavailable response when upstream requests fail.
- Season selection uses FotMob's available seasons. If it is unavailable, the fallback assumes European seasons change in August.
- League pages and statistics are cached for 15 minutes for the current season and 24 hours for older seasons. If FotMob does not provide usable season metadata, the shorter TTL is used. G+A results are cached only when all supplemental requests succeed; requests after expiry trigger refresh rather than a background scheduler.

### HTTPS and admin access

For a server reached directly by clients, configure DNS to point to it, allow inbound ports 80/443, and use a reverse proxy such as Caddy. Replace the domain and documentation IP address below with your own:

```caddyfile
football.example.com {
    @admin_denied {
        path /admin /admin/*
        not remote_ip 203.0.113.10
    }
    respond @admin_denied 403
    reverse_proxy 127.0.0.1:5001
}
```

Caddy provisions HTTPS certificates when the domain and ports are reachable. The `remote_ip` check uses the direct peer; when another proxy or CDN is in front, configure trusted proxies and client-IP matching correctly or enforce the allowlist at that proxy. Verify admin access from both an allowed and a denied network before exposing the service. Keep the application and MongoDB ports private.

### Backups

Configure and verify an Atlas backup strategy supported by your cluster tier. Keep encrypted off-host exports where appropriate and test restoration to a separate database, not production. Treat connection strings and backup files as secrets; do not commit them or paste them into logs or command-line arguments.

## Tests

```bash
python -m unittest discover -s tests -v
```

Set `MONGO_TEST_URI` to an isolated disposable MongoDB instance to run the integration test. It creates and removes a uniquely named test database. GitHub Actions runs this test against a temporary MongoDB service.

## Features

- League standings and season statistics
- Player and team profiles
- Top scorers, assists, and goals-plus-assists
- Admin-managed player honours
- MongoDB-backed data cache with an in-memory fallback

## License

MIT
