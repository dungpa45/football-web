import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import app as app_module
import media_cache


class MediaCacheTests(unittest.TestCase):
    def setUp(self):
        app_module.app.config.update(TESTING=True)
        self.client = app_module.app.test_client()
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.cache_dir = Path(self.temp_dir.name)

    def _png_response(self):
        response = Mock()
        response.content = media_cache.PNG_SIGNATURE + b"fixture"
        return response

    def test_media_route_caches_image_and_serves_local_copy(self):
        with patch.object(media_cache, "MEDIA_CACHE_DIR", self.cache_dir), patch.object(
            media_cache.requests, "get", return_value=self._png_response()
        ) as get_image:
            first = self.client.get("/media/player/42.png")
            second = self.client.get("/media/player/42.png")

        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.data, media_cache.PNG_SIGNATURE + b"fixture")
        self.assertEqual(first.mimetype, "image/png")
        self.assertEqual(second.data, first.data)
        first.close()
        second.close()
        get_image.assert_called_once_with(
            "https://images.fotmob.com/image_resources/playerimages/42.png",
            timeout=15,
        )
        self.assertTrue((self.cache_dir / "player" / "42.png").is_file())
        self.assertEqual(
            (self.cache_dir / "player").stat().st_mode & 0o777,
            0o775,
        )
        self.assertEqual(
            (self.cache_dir / "player" / "42.png").stat().st_mode & 0o777,
            0o664,
        )

    def test_invalid_media_id_is_rejected_without_fetching(self):
        with patch.object(media_cache, "MEDIA_CACHE_DIR", self.cache_dir), patch.object(
            media_cache.requests, "get"
        ) as get_image:
            response = self.client.get("/media/player/not-an-id.png")

        self.assertEqual(response.status_code, 404)
        get_image.assert_not_called()

    def test_upstream_failure_redirects_to_fotmob(self):
        with patch.object(media_cache, "MEDIA_CACHE_DIR", self.cache_dir), patch.object(
            media_cache.requests, "get", side_effect=media_cache.requests.Timeout("offline")
        ):
            response = self.client.get("/media/team/20.png")

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            response.headers["Location"],
            "https://images.fotmob.com/image_resources/logo/teamlogo/20.png",
        )
