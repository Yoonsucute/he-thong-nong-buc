import os
import unittest
from unittest import mock

from backend import ngrok_tunnel


class StartNgrokTests(unittest.TestCase):
    def test_disabled_by_env(self):
        with mock.patch.dict(os.environ, {"NGROK_AUTOSTART": "0"}), \
                mock.patch.object(ngrok_tunnel.subprocess, "Popen") as popen:
            self.assertEqual(ngrok_tunnel.start_ngrok(5000), "disabled")
            popen.assert_not_called()

    def test_skips_when_already_running(self):
        with mock.patch.dict(os.environ, {"NGROK_AUTOSTART": "1"}), \
                mock.patch.object(ngrok_tunnel, "running_tunnels", return_value=["https://x.ngrok-free.dev"]), \
                mock.patch.object(ngrok_tunnel.subprocess, "Popen") as popen:
            self.assertEqual(ngrok_tunnel.start_ngrok(5000), "running")
            popen.assert_not_called()

    def test_missing_binary(self):
        with mock.patch.dict(os.environ, {"NGROK_AUTOSTART": "1", "NGROK_BIN": ""}), \
                mock.patch.object(ngrok_tunnel, "running_tunnels", return_value=None), \
                mock.patch.object(ngrok_tunnel.shutil, "which", return_value=None), \
                mock.patch.object(ngrok_tunnel.subprocess, "Popen") as popen:
            self.assertEqual(ngrok_tunnel.start_ngrok(5000), "missing")
            popen.assert_not_called()

    def test_starts_hidden_with_fixed_domain(self):
        env = {"NGROK_AUTOSTART": "1", "NGROK_BIN": "C:/tools/ngrok.exe", "NGROK_DOMAIN": "abc.ngrok-free.dev"}
        with mock.patch.dict(os.environ, env), \
                mock.patch.object(ngrok_tunnel, "running_tunnels", return_value=None), \
                mock.patch("builtins.open", mock.mock_open()), \
                mock.patch.object(ngrok_tunnel.subprocess, "Popen") as popen:
            self.assertEqual(ngrok_tunnel.start_ngrok(5000), "started")
        args = popen.call_args.args[0]
        self.assertEqual(args, ["C:/tools/ngrok.exe", "http", "--url=abc.ngrok-free.dev", "5000", "--log=stdout"])


if __name__ == "__main__":
    unittest.main()
