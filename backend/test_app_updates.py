"""Tests for in-app OTA update endpoints (/api/app/version, /api/app/download, /api/admin/app/release)."""
import io
from pathlib import Path
import tempfile
import unittest

import backend.admin_auth as admin_auth
import backend.app as backend_app
import backend.app_updates as app_updates


class AppUpdatesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        app_updates.set_releases_dir(self.dir)
        self.web = backend_app.app.test_client()

    def tearDown(self):
        app_updates.set_releases_dir(None)
        self.tmp.cleanup()

    def test_no_release_yet_returns_available_false_and_404_download(self):
        res = self.web.get("/api/app/version")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json(), {"available": False})
        self.assertEqual(self.web.get("/api/app/download").status_code, 404)

    def test_publish_release_serves_metadata_sha256_and_apk_binary(self):
        src = self.dir / "source.apk"
        payload = b"PK\x03\x04fake-heatwatch-apk-bytes-1234567890"
        src.write_bytes(payload)

        meta = app_updates.publish_release(
            src,
            version="1.0.2",
            build=2,
            changelog="Dẫn đường kiểu Google Maps và cập nhật OTA",
            mandatory=False,
        )
        self.assertEqual(meta["version"], "1.0.2")
        self.assertEqual(meta["build"], 2)
        self.assertEqual(meta["size_bytes"], len(payload))
        self.assertEqual(len(meta["sha256"]), 64)

        ver = self.web.get("/api/app/version")
        self.assertEqual(ver.status_code, 200)
        body = ver.get_json()
        self.assertTrue(body["available"])
        self.assertEqual(body["version"], "1.0.2")
        self.assertEqual(body["build"], 2)
        self.assertEqual(body["sha256"], meta["sha256"])
        self.assertEqual(body["download_url"], "/api/app/download")

        dl = self.web.get("/api/app/download")
        self.assertEqual(dl.status_code, 200)
        self.assertEqual(dl.data, payload)
        self.assertEqual(dl.mimetype, "application/vnd.android.package-archive")

    def test_download_url_from_release_or_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            apk = Path(tmp) / "a.apk"
            apk.write_bytes(b"PK\x03\x04x")
            app_updates.publish_release(apk, version="1.0.4", build=4)
            self.assertEqual(self.web.get("/api/app/version").get_json()["download_url"], "/api/app/download")
            link = "https://heatwatch.example.ts.net/api/app/download"
            app_updates.publish_release(apk, version="1.0.5", build=5, download_url=link)
            self.assertEqual(self.web.get("/api/app/version").get_json()["download_url"], link)

    def test_admin_upload_requires_admin_and_publishes_apk(self):
        # Chưa đăng nhập admin -> 401
        res = self.web.post("/api/admin/app/release", data={
            "version": "1.0.3",
            "build": "3",
            "apk": (io.BytesIO(b"PK\x03\x04test"), "app-release.apk"),
        }, content_type="multipart/form-data")
        self.assertEqual(res.status_code, 401)

        # Đăng nhập admin -> upload thành công 201
        with backend_app.app.app_context():
            tag = admin_auth.credential_tag()
        with self.web.session_transaction() as sess:
            sess["admin_user"] = backend_app.app.config["ADMIN_USER"]
            sess["admin_tag"] = tag
            sess["csrf_token"] = "csrf-ota"
        res2 = self.web.post(
            "/api/admin/app/release",
            headers={"X-CSRF-Token": "csrf-ota"},
            data={
                "version": "1.0.3",
                "build": "3",
                "changelog": "Bản cập nhật mới nhất",
                "apk": (io.BytesIO(b"PK\x03\x04new-release"), "app-release.apk"),
            },
            content_type="multipart/form-data",
        )
        self.assertEqual(res2.status_code, 201, res2.get_json())
        self.assertEqual(self.web.get("/api/app/version").get_json()["build"], 3)


if __name__ == "__main__":
    unittest.main()
