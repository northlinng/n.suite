import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from ptydrive import drive  # noqa: E402

ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "n.watchdog"))
sys.path.insert(0, os.path.join(ROOT, "n.ui"))
from nwatch import store  # noqa: E402


class StoreTests(unittest.TestCase):
    def test_commands_reconstruction(self):
        ev = [(1, "i", "ls -la\r"), (2, "i", "cd /etc\x7f\x7fvar\r"), (3, "p", "****"), (4, "i", "sud\x1b[A\r"),
              (5, "i", "rm -rf x\x15echo ok\r"), (6, "i", "a b\x17c\r")]
        got = [(c[1], c[2]) for c in store.commands(ev)]
        self.assertEqual(got, [("ls -la", False), ("cd /evar", False), ("sud", True), ("echo ok", False), ("a c", False)])

    def test_valid_id(self):
        sid = store.new_id("Иван; rm")
        self.assertTrue(store.valid_id(sid), sid)
        self.assertFalse(store.valid_id("../../etc/passwd"))

    def test_decoder_keeps_split_utf8(self):
        d = store.Decoder()
        raw = "привет".encode()
        self.assertEqual(d.feed(raw[:3]) + d.feed(raw[3:]), "привет")


class ShortSessionTests(unittest.TestCase):
    def test_visible_hides_only_finished_short(self):
        items = [{"id": "a", "start": 100, "end": 100.2},          # мгновенный `true`
                 {"id": "b", "start": 100, "end": 160},            # обычный
                 {"id": "c", "start": 100, "active": True}]        # идёт, ещё не ясно
        ids = lambda x: [m["id"] for m in x]
        self.assertEqual(ids(store.visible(items, 3)), ["b", "c"])
        self.assertEqual(ids(store.visible(items, 3, True)), ["a", "b", "c"])
        self.assertEqual(ids(store.visible(items, 0)), ["a", "b", "c"])

    def test_motd_printed_by_recorder(self):
        from nwatch import rec
        d = tempfile.mkdtemp()
        try:
            a, b = os.path.join(d, "dyn"), os.path.join(d, "motd")
            open(a, "w").write("Welcome\n")
            open(b, "w").write("Second\n\n")
            old = os.environ.get("NWATCH_MOTD")
            os.environ["NWATCH_MOTD"] = f"{a}:{b}:{d}/нет"
            try:
                self.assertEqual(rec._motd(), "Welcome\r\nSecond\r\n")
            finally:
                if old is None:
                    os.environ.pop("NWATCH_MOTD", None)
                else:
                    os.environ["NWATCH_MOTD"] = old
        finally:
            shutil.rmtree(d, ignore_errors=True)


class LiveTests(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.env = {"PYTHONPATH": f"{ROOT}/n.watchdog:{ROOT}/n.ui", "NWATCH_SOCK": f"{self.d}/run/sock",
                    "NWATCH_DIR": f"{self.d}/var", "NWATCH_ETC": f"{self.d}/etc", "SHELL": "/bin/bash"}
        e = dict(os.environ); e.update(self.env)
        self.daemon = subprocess.Popen([sys.executable, "-B", "-m", "nwatch", "serve"], env=e,
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(50):
            if os.path.exists(self.env["NWATCH_SOCK"]):
                break
            time.sleep(0.1)

    def tearDown(self):
        self.daemon.kill()
        self.daemon.wait()
        shutil.rmtree(self.d, ignore_errors=True)

    def cli(self, *args):
        e = dict(os.environ); e.update(self.env)
        return subprocess.run([sys.executable, "-B", "-m", "nwatch", *args], env=e, capture_output=True, text=True, timeout=20)

    def test_record_watch_kill_and_password_mask(self):
        res = {}

        def user():
            keys = ["echo hello-$((40+2))\r", "read -s -p 'pw: ' x\r", "topsecret77\r", "echo done-$x\r", 3.0, "exit\r"]
            res["rec"] = drive([sys.executable, "-B", "-m", "nwatch", "rec"], keys, self.env, rows=30, cols=100, delay=0.4)

        t = threading.Thread(target=user)
        t.start()
        time.sleep(2.0)
        ls = self.cli("ls")
        self.assertIn("идёт", ls.stdout, ls.stdout + ls.stderr)
        view = drive([sys.executable, "-B", "-m", "nwatch", "live", os.environ.get("USER", "root")], ["\x1b"], self.env,
                     rows=30, cols=100, delay=1.0, settle=0.5)
        t.join()
        screen, _st, raw = view
        self.assertIn("hello-42", raw)                       # бэклог и живой вывод дошли до наблюдателя
        rec_raw = res["rec"][2]
        self.assertIn("hello-42", rec_raw)
        self.assertIn("записывается", rec_raw)               # предупреждение пользователю
        time.sleep(0.5)
        os.environ["NWATCH_DIR"] = self.env["NWATCH_DIR"]
        metas = store.list_meta()
        self.assertEqual(len(metas), 1)
        m = metas[0]
        self.assertFalse(m["active"])
        _h, events = store.read_cast(m["id"])
        kinds = {k for _t, k, _d in events}
        self.assertIn("p", kinds)                            # ввод пароля замаскирован
        typed = "".join(d for _t, k, d in events if k in ("i", "p"))
        self.assertNotIn("topsecret77", typed)               # пароль не попал в запись ввода
        self.assertTrue("".join(d for _t, k, d in events if k == "p").startswith("*" * 11))
        self.assertIn("echo hello-$((40+2))", [c[1] for c in store.commands(events)])
        out = self.cli("cmds", m["id"])
        self.assertIn("echo hello-$((40+2))", out.stdout)

    def test_kill_and_say(self):
        res = {}

        def user():
            res["rec"] = drive([sys.executable, "-B", "-m", "nwatch", "rec"], ["echo start\r", 6.0], self.env, rows=30, cols=100)

        t = threading.Thread(target=user)
        t.start()
        time.sleep(2.0)
        sid = [ln.split()[0] for ln in self.cli("ls").stdout.splitlines()[1:]][0]
        r = self.cli("say", sid, "привет от админа")
        self.assertIn("Отправлено", r.stdout, r.stdout + r.stderr)
        time.sleep(0.8)
        r = self.cli("kill", sid)
        self.assertIn("завершается", r.stdout)
        t.join()
        self.assertIn("привет от админа", res["rec"][2])
        time.sleep(0.5)
        self.assertNotIn("идёт", self.cli("ls").stdout)

    def test_pipe_session_is_recorded(self):
        """`ssh -T хост` и `bash -s < скрипт` без терминала тоже попадают в запись."""
        e = dict(os.environ); e.update(self.env, SSH_ORIGINAL_COMMAND="bash -s", SSH_CONNECTION="10.1.2.3 5555 10.0.0.1 22")
        r = subprocess.run([sys.executable, "-B", "-m", "nwatch", "rec"], input="echo piped-$((6*7))\nexit 3\n", env=e,
                           capture_output=True, text=True, timeout=20)
        self.assertIn("piped-42", r.stdout)
        self.assertEqual(r.returncode, 3)
        time.sleep(0.5)
        os.environ["NWATCH_DIR"] = self.env["NWATCH_DIR"]
        m = store.list_meta()[0]
        self.assertEqual(m["ip"], "10.1.2.3")
        _h, ev = store.read_cast(m["id"])
        self.assertIn("piped-42", "".join(d for _t, k, d in ev if k == "o"))
        self.assertIn("echo piped-$((6*7))", [c[1] for c in store.commands(ev)])

    def test_short_session_hidden_in_ls(self):
        e = dict(os.environ); e.update(self.env, SSH_ORIGINAL_COMMAND="true", SSH_CONNECTION="10.1.2.3 5555 10.0.0.1 22")
        subprocess.run([sys.executable, "-B", "-m", "nwatch", "rec"], input="", env=e, capture_output=True, text=True, timeout=20)
        time.sleep(0.5)
        self.assertNotIn("10.1.2.3", self.cli("ls").stdout)
        self.assertIn("10.1.2.3", self.cli("ls", "-a").stdout)

    def test_file_transfer_is_metadata_only(self):
        e = dict(os.environ); e.update(self.env, SSH_ORIGINAL_COMMAND="rsync --server --sender . /nonexistent")
        subprocess.run([sys.executable, "-B", "-m", "nwatch", "rec"], input="", env=e, capture_output=True, text=True, timeout=20)
        time.sleep(0.5)
        os.environ["NWATCH_DIR"] = self.env["NWATCH_DIR"]
        m = store.list_meta()[0]
        self.assertIn("rsync", m["cmd"])
        _h, ev = store.read_cast(m["id"])
        self.assertEqual([k for _t, k, _d in ev if k in ("o", "i")], [])

    def test_fail_closed_without_service(self):
        self.daemon.kill()
        self.daemon.wait()
        e = dict(os.environ); e.update(self.env)
        r = subprocess.run([sys.executable, "-B", "-m", "nwatch", "rec"], input="", env=e, capture_output=True, text=True, timeout=20)
        self.assertEqual(r.returncode, 1)
        self.assertIn("не запущена", r.stderr)

    def test_non_root_cannot_control(self):
        # проверка логики: админ-операции доступны только uid из admin_uids (у службы — её собственный и root)
        from nwatch import daemon
        d = daemon.Daemon()
        self.assertIn(0, d.admin_uids)
        self.assertNotIn(65534, d.admin_uids)


class SshdTests(unittest.TestCase):
    def test_render(self):
        from nwatch import cli
        self.assertIn("Match User vasya,petya", cli.render_sshd(["vasya", "petya"]))
        self.assertIn("ForceCommand", cli.render_sshd(["vasya"]))
        self.assertNotIn("Match", cli.render_sshd([]))


if __name__ == "__main__":
    unittest.main()
