# Football Web

A Flask app for football statistics powered by FotMob, with MongoDB-backed caching and honours data.

## Features

- Standings and season statistics for Europe's Top 5 leagues.
- Team-stat leaderboards by league and season, including clean sheets, cards, xG, possession, and defensive metrics.
- Top scorers, assists, G+A, and player ratings.
- League-only or all-club-competitions rankings, with explicit data-coverage notices.
- Player and team profiles, plus admin-managed honours.
- Transfermarkt market values refreshed by a separate scheduled worker.

## Quick start

1. Copy [`.env.example`](./.env.example) to `.env`, choose MongoDB Atlas or local MongoDB as described in the [Compose guide](./GUIDE.md#run-with-docker-compose-atlas-or-local-mongodb), and replace all placeholder credentials and secrets.
2. Set `COOKIE_SECURE=false` for local HTTP.
3. Before the first Compose start, set `MEDIA_CACHE_GID` in `.env` to the host user's group ID (`id -g`), then prepare the shared media directory:

   ```bash
   mkdir -p media-cache
   docker compose build app
   docker compose run --rm --no-deps --user root app chown -R "$(id -u):$(id -g)" /football-web/media-cache
   chmod -R g+rwX media-cache
   find media-cache -type d -exec chmod g+s {} +
   ```

4. Start the app:

   ```bash
   docker compose up --build
   ```

5. Open [http://127.0.0.1:5001](http://127.0.0.1:5001).

Docker runs the app and a separate Transfermarkt worker independently. The worker's image includes Playwright and Chromium; the app image does not. It refreshes the top 30 players daily, matches names to FotMob profiles where possible, and stores the latest successful snapshot in MongoDB. It also prewarms current-season all-club statistics every 10 minutes and historical seasons every 24 hours in the shared MongoDB cache. The app can start and serve other pages while the worker fills that cache. Matched players link to their in-app profiles and use FotMob headshots; unmatched players remain unlinked. FotMob player, club, and league images are served through local media routes and cached in the shared `media-cache/` directory; the worker preloads top-player headshots and the main league logos, while other images are cached on first use. Failed Transfermarkt refreshes are retried hourly. Open **Transfermarkt Top 30** from Home or use `/api/transfermarkt/players` for JSON. Both containers use the MongoDB settings supplied through `.env`. For production, configure HTTPS, Atlas network access, and restricted admin access before exposing the app.

When running without Docker, start `python transfermark_worker.py` in one terminal and `python app.py` in another. The worker needs `requirements.transfermark.txt` and the Playwright Chromium browser installed. Both processes must use the same MongoDB database so the app can read the worker's cached seasons.

## Documentation

See [GUIDE.md](./GUIDE.md) for:

- [Statistics, ratings, competition coverage, and caching](./GUIDE.md#statistics-and-competition-coverage)
- [Docker Compose with Atlas or local MongoDB](./GUIDE.md#run-with-docker-compose-atlas-or-local-mongodb), or [running without Docker](./GUIDE.md#run-without-docker)
- [Production, HTTPS, admin access, and backups](./GUIDE.md#production-notes)
- [Running tests](./GUIDE.md#tests)

## License

[MIT](./LICENSE)
