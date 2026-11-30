from urllib.parse import urljoin

from playwright.sync_api import sync_playwright


DEFAULT_TRANSFERMARKT_URL = (
    "https://www.transfermarkt.com/spieler-statistik/"
    "wertvollstespieler/marktwertetop/plus/0/galerie/0"
    "?ausrichtung=alle&spielerposition_id=alle&altersklasse=alle"
    "&jahrgang=0&land_id=0&kontinent_id=0&jahr=0&yt0=Show"
)


def _parse_player_row(row, page_url):
    cells = row.locator("td").all()
    if not cells:
        return None

    rank_text = cells[0].inner_text().strip()
    if not rank_text.isdigit():
        return None

    profile_link = row.locator('a[href*="/profil/spieler/"]').first
    if profile_link.count() == 0:
        return None

    player_name = profile_link.inner_text().strip()
    player_cell_index = next(
        (
            index
            for index, cell in enumerate(cells)
            if cell.locator('a[href*="/profil/spieler/"]').count()
            and cell.inner_text().strip() == player_name
        ),
        None,
    )
    if player_cell_index is None or player_cell_index + 2 >= len(cells):
        return None

    position = cells[player_cell_index + 1].inner_text().strip()
    age_text = cells[player_cell_index + 2].inner_text().strip()

    club = None
    club_link = row.locator('a[href*="/startseite/verein/"]').first
    if club_link.count():
        club = club_link.get_attribute("title")
        if not club:
            club_image = club_link.locator("img").first
            if club_image.count():
                club = club_image.get_attribute("alt")
        if not club:
            club = club_link.inner_text().strip() or None

    value_link = row.locator('a[href*="/marktwertverlauf/spieler/"]').first
    market_value = (
        value_link.inner_text().strip()
        if value_link.count()
        else cells[-1].inner_text().strip()
    )

    profile_path = profile_link.get_attribute("href")
    return {
        "rank": int(rank_text),
        "player": player_name,
        "position": position,
        "age": int(age_text) if age_text.isdigit() else None,
        "club": club,
        "market_value": market_value,
        "profile_url": urljoin(page_url, profile_path) if profile_path else None,
    }


def get_most_valuable_players(
    top_n: int = 20,
    url: str = DEFAULT_TRANSFERMARKT_URL,
    headless: bool = True,
) -> list[dict]:
    """Lấy danh sách cầu thủ giá trị nhất từ bảng Transfermarkt."""
    if top_n < 1:
        raise ValueError("top_n phải lớn hơn 0")

    players = []
    seen_players = set()
    visited_pages = set()
    current_url = url

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=headless)
        try:
            page = browser.new_page(locale="en-US")
            while len(players) < top_n:
                if current_url in visited_pages:
                    raise RuntimeError("Transfermarkt pagination loop detected")
                visited_pages.add(current_url)

                response = page.goto(
                    current_url,
                    wait_until="domcontentloaded",
                    timeout=60_000,
                )
                if response and response.status >= 400:
                    raise RuntimeError(
                        f"Transfermarkt trả về HTTP {response.status}"
                    )

                table = page.locator("table.items")
                table.wait_for(state="visible", timeout=30_000)

                for row in table.locator("tr").all():
                    player = _parse_player_row(row, page.url)
                    if not player or player["profile_url"] in seen_players:
                        continue
                    seen_players.add(player["profile_url"])
                    players.append(player)
                    if len(players) >= top_n:
                        break

                if len(players) >= top_n:
                    break

                next_page = page.get_by_role(
                    "link",
                    name="Go to the next page",
                )
                if next_page.count() == 0:
                    break

                next_path = next_page.get_attribute("href")
                if not next_path:
                    raise RuntimeError(
                        "Transfermarkt next-page link has no URL"
                    )
                current_url = urljoin(page.url, next_path)
        finally:
            browser.close()

    if not players:
        raise RuntimeError(
            "Không đọc được danh sách cầu thủ. Trang có thể đang yêu cầu "
            "challenge hoặc đã thay đổi cấu trúc."
        )

    return players


if __name__ == "__main__":
    for player in get_most_valuable_players(top_n=20):
        print(
            player["rank"],
            player["player"],
            player["club"],
            player["market_value"],
        )