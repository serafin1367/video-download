import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from downloader import main, parse_args
from drive_downloader import is_drive_url, is_folder_url, safe_relative, run_drive

URL = "https://drive.google.com/drive/folders/demo?resourcekey=test"


class DriveTests(unittest.TestCase):
    def test_routing(self):
        self.assertEqual(parse_args([URL]).engine, "gdown")
        self.assertFalse(is_drive_url("https://drive.google.com.example.org/video"))
        self.assertTrue(is_folder_url(URL))
        self.assertEqual(parse_args(["https://example.org/video"]).engine, "auto")

    def test_incompatible_arguments(self):
        for argv in ([URL, "--height", "720"], [URL, "--candidate", "1"],
                     ["https://example.org/video", "--video-only"]):
            with self.assertRaises(SystemExit):
                parse_args(argv)

    def test_unsafe_paths(self):
        for name in ("../a.mp4", "/a.mp4", "C:\\a.mp4", "sub/../../a.mp4",
                     "sub/CON.mp4", "x:evil.mp4"):
            with self.assertRaises(RuntimeError):
                safe_relative(name)

    def test_list_filters_without_writing(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "new"
            gdown = Mock()
            gdown.download_folder.return_value = [
                SimpleNamespace(id="1", path="Film.MKV"),
                SimpleNamespace(id="2", path="notes.txt"),
                SimpleNamespace(id="3", path="sub/movie.mp4"),
            ]
            with patch.dict("sys.modules", {"gdown": gdown}), patch("builtins.print") as out:
                run_drive(parse_args([URL, "--list", "--video-only", "--output", str(root)]))
                rendered = str(out.call_args_list)
                self.assertIn("Film.MKV", rendered)
                self.assertNotIn("notes.txt", rendered)
                self.assertNotIn("sub/movie.mp4", rendered)
            gdown.download.assert_not_called()
            self.assertFalse(root.exists())
            self.assertEqual(gdown.download_folder.call_args.kwargs["url"], URL)

    def test_recursive_skip_and_download(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "already.mp4").write_bytes(b"existing")
            gdown = Mock()
            gdown.download_folder.return_value = [
                SimpleNamespace(id="1", path="already.mp4"),
                SimpleNamespace(id="2", path="sub/movie.mp4"),
                SimpleNamespace(id="3", path="notes.txt"),
            ]
            def download(**kwargs):
                path = Path(kwargs["output"])
                path.write_bytes(b"video")
                return str(path)
            gdown.download.side_effect = download
            with patch.dict("sys.modules", {"gdown": gdown}):
                self.assertEqual(main([URL, "--recursive", "--skip-existing", "--video-only",
                                       "--output", temp]), 0)
            self.assertEqual((root / "sub/movie.mp4").read_bytes(), b"video")
            self.assertEqual((root / "already.mp4").read_bytes(), b"existing")
            self.assertEqual(gdown.download.call_count, 1)
            self.assertEqual(gdown.download.call_args.kwargs["id"], "2")

    def test_single_file_preserves_url(self):
        with tempfile.TemporaryDirectory() as temp:
            url = "https://drive.google.com/file/d/demo/view?resourcekey=test"
            gdown = Mock()
            def download(**kwargs):
                if kwargs.get("skip_download"):
                    return SimpleNamespace(id="demo", path="Original.mp4")
                path = Path(kwargs["output"])
                path.write_bytes(b"video")
                return str(path)
            gdown.download.side_effect = download
            with patch.dict("sys.modules", {"gdown": gdown}):
                self.assertEqual(main([url, "--video-only", "--output", temp]), 0)
            self.assertEqual(gdown.download.call_args.kwargs["url"], url)

    def test_existing_without_skip_fails(self):
        with tempfile.TemporaryDirectory() as temp:
            (Path(temp) / "a.mp4").write_bytes(b"old")
            gdown = Mock()
            gdown.download_folder.return_value = [SimpleNamespace(id="1", path="a.mp4")]
            with patch.dict("sys.modules", {"gdown": gdown}):
                self.assertEqual(main([URL, "--output", temp]), 1)
            gdown.download.assert_not_called()

    def test_failed_transfer_nonzero(self):
        with tempfile.TemporaryDirectory() as temp:
            gdown = Mock()
            gdown.download_folder.return_value = [SimpleNamespace(id="1", path="a.mp4")]
            gdown.download.side_effect = RuntimeError("denied")
            with patch.dict("sys.modules", {"gdown": gdown}):
                self.assertEqual(main([URL, "--output", temp]), 1)


if __name__ == "__main__":
    unittest.main()
