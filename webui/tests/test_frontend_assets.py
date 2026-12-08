"""Image-built pages stay available when development mounts hide /app assets."""
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

from test_support import PostgresTestDatabase


@unittest.skipUnless(os.environ.get("FRONTEND_DIST"), "requires image-built frontend assets")
class FrontendAssetsTests(unittest.TestCase):
    def setUp(self):
        self.database = PostgresTestDatabase()
        self.addCleanup(self.database.cleanup)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.source = Path(self.temp.name)
        original = Path(__file__).resolve().parents[1]
        for path in original.glob("*.py"):
            shutil.copy2(path, self.source / path.name)
        shutil.copy2(original / "residents.json", self.source / "residents.json")
        assets = Path("frontend/src/assets")
        (self.source / assets).mkdir(parents=True)
        for path in (original / assets).glob("*.json"):
            shutil.copy2(path, self.source / assets / path.name)

    def check_served_assets(self):
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        base = f"http://127.0.0.1:{port}"
        log = tempfile.TemporaryFile(mode="w+b")
        self.addCleanup(log.close)
        server = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", str(port)],
            cwd=self.source, env=self.database.env,
            stdout=log, stderr=log,
        )
        try:
            for _ in range(100):
                try:
                    with urlopen(base + "/api/health", timeout=1):
                        break
                except (URLError, OSError):
                    if server.poll() is not None:
                        log.seek(0)
                        self.fail("API failed to start: " + log.read().decode(errors="replace"))
                    time.sleep(0.1)
            else:
                self.fail("API startup timed out")
            built = Path(os.environ["FRONTEND_DIST"])
            for route, filename in (("/", "index.html"), ("/admin", "admin.html"), ("/editor", "editor.html")):
                with urlopen(base + route, timeout=3) as response:
                    page = response.read()
                self.assertEqual(page, (built / filename).read_bytes())
                asset = re.search(rb'src="(/assets/[^" ]+\.js)"', page).group(1).decode()
                with urlopen(base + asset, timeout=3) as response:
                    self.assertEqual(response.read(), (built / asset.lstrip("/")).read_bytes())
        finally:
            server.terminate()
            server.wait(timeout=5)

    def test_pages_and_bundles_work_without_source_dist(self):
        self.check_served_assets()
        self.assertFalse((self.source / "frontend/dist").exists())

    def test_pages_and_bundles_ignore_stale_source_dist(self):
        stale = self.source / "frontend/dist"
        (stale / "assets").mkdir(parents=True)
        (stale / "index.html").write_text("outdated frontend", encoding="utf-8")
        self.check_served_assets()
        self.assertEqual((stale / "index.html").read_text(encoding="utf-8"), "outdated frontend")
