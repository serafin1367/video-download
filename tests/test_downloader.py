import argparse
import unittest
from unittest.mock import patch
from downloader import (
    Blocked, Candidate, DiscoveryError, blocked_message, choose_candidate,
    format_selector, main, media_kind, parse_args, validate_url,
)


class DownloaderTests(unittest.TestCase):
    def test_media_types(self):
        self.assertEqual(media_kind("https://example.org/a.m3u8?x=1", ""), "HLS")
        self.assertEqual(media_kind("https://example.org/manifest", "application/dash+xml"), "DASH")
        self.assertEqual(media_kind("https://example.org/movie.mp4", "video/mp4"), "MP4")
        self.assertEqual(media_kind("https://example.org/movie.webm", ""), "WebM")
        self.assertIsNone(media_kind("https://example.org/segment.m4s", "video/mp4"))
        self.assertIsNone(media_kind("https://example.org/image.jpg", "image/jpeg"))

    def test_url(self):
        for url in ("file:///etc/passwd", "ftp://example.org", "https://u:p@example.org", "https://"):
            with self.assertRaises(argparse.ArgumentTypeError):
                validate_url(url)
        self.assertEqual(validate_url("https://example.org/video"), "https://example.org/video")

    def test_formats(self):
        self.assertEqual(format_selector(None), "bv*+ba/b")
        self.assertEqual(format_selector(720), "bv*[height<=?720]+ba/b[height<=?720]")
        self.assertEqual(format_selector(None, "18"), "18")

    def test_blocked_messages(self):
        for message in ("DRM protected", "HTTP Error 403", "Premium only", "login required"):
            self.assertTrue(blocked_message(message))
        self.assertFalse(blocked_message("No video formats found"))

    def test_candidate(self):
        c = Candidate("https://example.org/video.mp4", "MP4")
        args = parse_args(["https://example.org", "--candidate", "1"])
        self.assertEqual(choose_candidate([c], args), c)
        with self.assertRaises(DiscoveryError):
            choose_candidate([], args)

    @patch("downloader.discover_browser")
    @patch("downloader.probe_video", side_effect=Blocked("DRM"))
    def test_no_fallback_on_block(self, probe, browser):
        self.assertEqual(main(["https://example.org/video"]), 1)
        browser.assert_not_called()

    @patch("downloader.download")
    @patch("downloader.discover_browser")
    @patch("downloader.probe_video", side_effect=[DiscoveryError("No formats"), {}])
    def test_fallback(self, probe, browser, download):
        c = Candidate("https://example.org/video.mp4", "MP4")
        browser.return_value = [c]
        self.assertEqual(main(["https://example.org/video"]), 0)
        download.assert_called_once()
        self.assertEqual(download.call_args.args[0], c.url)


if __name__ == "__main__":
    unittest.main()
