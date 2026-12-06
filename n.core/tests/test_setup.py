"""Тесты мастера настройки: проверка профиля и порядок команд. Ничего не выполняют."""
import os, sys, unittest

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "n.core"))
sys.path.insert(0, os.path.join(REPO, "n.ui"))

from nsuite import setup  # noqa: E402


class SetupTests(unittest.TestCase):
    def test_default_profile_is_valid_and_changes_nothing_on_server(self):
        p = setup.validate({})
        self.assertEqual(setup.server_steps(p), [])

    def test_bad_values_are_rejected(self):
        for bad in ({"hostname": "a;reboot"}, {"swap_gb": "999"}, {"programs": ["nope"]},
                    {"options": ["panel:nope"]}, {"server": {"firewall": "yes"}}, {"oops": 1}):
            with self.assertRaises(ValueError, msg=bad):
                setup.validate(bad)

    def test_ssh_is_allowed_before_firewall_is_enabled(self):
        os.environ["SSH_CONNECTION"] = "1.2.3.4 5555 5.6.7.8 2222"
        try:
            p = setup.validate({"server": {"firewall": True}})
            cmds = [c for _t, cs in setup.server_steps(p) for c in cs]
        finally:
            del os.environ["SSH_CONNECTION"]
        self.assertLess(cmds.index(["ufw", "allow", "2222/tcp"]), cmds.index(["ufw", "--force", "enable"]))

    def test_config_validates_and_notify_off_stops_events(self):
        import tempfile
        from nsuite import settings
        from nui import events, suite
        old = dict(os.environ)
        os.environ["NSUITE_ROOT"] = tempfile.mkdtemp()
        os.environ.pop("NSUITE_ETC", None)
        os.environ.pop("NSUITE_EVENTS", None)
        try:
            for key, bad in (("domain", "a b"), ("notify", "maybe"), ("nope", "1")):
                with self.assertRaises(ValueError):
                    settings.put(key, bad)
            settings.put("domain", "example.org")
            self.assertEqual(suite.config()["domain"], "example.org")
            settings.put("notify", "off")
            self.assertFalse(events.emit("t", "x"))
            settings.put("notify", "")
            self.assertTrue(events.emit("t", "x"))
        finally:
            os.environ.clear(); os.environ.update(old)

    def test_release_lookup_and_no_downgrade(self):
        import io, urllib.error
        from unittest import mock
        from nsuite import installer, sources
        self.assertLess(installer._ver("1.9.0"), installer._ver("1.10.0"))
        self.assertLess(installer._ver("2.5.2"), installer._ver("1.0+25"))     # новая схема старше прежней
        self.assertLess(installer._ver("1.0+9"), installer._ver("1.0+25"))
        self.assertLess(installer._ver("1.0+25"), installer._ver("1.1+1"))
        with mock.patch("urllib.request.urlopen", return_value=io.BytesIO(b'{"tag_name": "v1.2.3"}')):
            self.assertEqual(sources.latest_release(), "v1.2.3")
        gone = urllib.error.HTTPError("u", 404, "no", {}, None)
        with mock.patch("urllib.request.urlopen", side_effect=gone):
            self.assertIsNone(sources.latest_release(lambda s: None))
        with mock.patch("urllib.request.urlopen", side_effect=OSError("offline")):
            with self.assertRaises(sources.SourceError):
                sources.latest_release()


if __name__ == "__main__":
    unittest.main()
