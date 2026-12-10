import logging
import re
import time
from datetime import datetime, timezone
from unicodedata import normalize

from playwright.sync_api import Error as PlaywrightError
from pymongo.errors import PyMongoError
import requests

import club_stats
from media_cache import cache_media
from mongo import my_db
from transfermark import get_most_valuable_players
from fotmob import LEAGUES

logger = logging.getLogger(__name__)

COLLECTION = my_db["transfermark"]
DOCUMENT_ID = "most_valuable_players"
PLAYER_COUNT = 30
REFRESH_INTERVAL_SECONDS = 24 * 60 * 60
RETRY_INTERVAL_SECONDS = 60 * 60
FOTMOB_SEARCH_URL = "https://apigw.fotmob.com/searchapi/suggest"
FOTMOB_IMAGE_URL = "https://images.fotmob.com/image_resources/playerimages/{}.png"
FOTMOB_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
}


def _normalized_name(name):
    ascii_name = normalize("NFKD", name).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]", "", ascii_name.casefold())


def _find_fotmob_player_id(player):
    response = requests.get(
        FOTMOB_SEARCH_URL,
        params={"term": player["player"], "lang": "en"},
        headers=FOTMOB_HEADERS,
        timeout=15,
    )
    response.raise_for_status()
    search = response.json()
    expected_name = _normalized_name(player["player"])
    expected_club = _normalized_name(player.get("club") or "")
    matches = []

    for group in search.get("squadMemberSuggest", []):
        for option in group.get("options", []):
            payload = option.get("payload", {})
            player_id = payload.get("id")
            candidate_name = option.get("text", "").split("|", 1)[0]
            if (
                payload.get("isCoach")
                or not isinstance(player_id, str)
                or not player_id.isdigit()
                or _normalized_name(candidate_name) != expected_name
            ):
                continue

            candidate_club = _normalized_name(payload.get("teamName") or "")
            same_club = bool(
                expected_club
                and candidate_club
                and (
                    expected_club in candidate_club
                    or candidate_club in expected_club
                )
            )
            score = option.get("score", 0)
            matches.append((same_club, score, int(player_id)))

    if not matches:
        return None
    return max(matches)[2]


def _add_fotmob_links_and_images(players):
    for player in players:
        try:
            player_id = _find_fotmob_player_id(player)
        except (requests.RequestException, ValueError) as exc:
            logger.warning(
                "Could not match %s to a FotMob profile: %s",
                player["player"],
                exc,
            )
            continue

        if player_id is not None:
            player["fotmob_id"] = player_id
            player["image_url"] = FOTMOB_IMAGE_URL.format(player_id)


def refresh_market_values():
    players = get_most_valuable_players(top_n=PLAYER_COUNT)
    if len(players) != PLAYER_COUNT:
        raise RuntimeError(
            f"Expected {PLAYER_COUNT} Transfermarkt players, got {len(players)}"
        )

    _add_fotmob_links_and_images(players)
    updated_at = datetime.now(timezone.utc)
    COLLECTION.replace_one(
        {"_id": DOCUMENT_ID},
        {
            "_id": DOCUMENT_ID,
            "players": players,
            "updated_at": updated_at,
        },
        upsert=True,
    )
    for player in players:
        fotmob_id = player.get("fotmob_id")
        if not fotmob_id:
            continue
        try:
            cache_media("player", fotmob_id)
        except (OSError, requests.RequestException, ValueError) as exc:
            logger.warning("Could not cache player image for %s: %s", fotmob_id, exc)
    for league in LEAGUES.values():
        try:
            cache_media("league", league["id"])
        except (OSError, requests.RequestException, ValueError) as exc:
            logger.warning(
                "Could not cache league image for %s: %s",
                league["id"],
                exc,
            )
    logger.info("Saved %d Transfermarkt players at %s", len(players), updated_at.isoformat())


def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    club_stats.start_current_season_refresh()
    club_stats.start_historical_season_refresh()
    while True:
        try:
            refresh_market_values()
        except (PlaywrightError, PyMongoError, RuntimeError):
            logger.exception(
                "Transfermarkt refresh failed; retrying in %d seconds",
                RETRY_INTERVAL_SECONDS,
            )
            time.sleep(RETRY_INTERVAL_SECONDS)
        else:
            time.sleep(REFRESH_INTERVAL_SECONDS)


if __name__ == "__main__":
    main()
