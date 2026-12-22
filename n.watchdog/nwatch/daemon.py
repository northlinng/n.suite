"""Служба n-watchdog (работает от root): принимает сеансы от рекордеров, пишет их и показывает наблюдателям.

Кто подключился, служба узнаёт у ядра (SO_PEERCRED), поэтому пользователь не может подделать своё имя.
Управлять и смотреть может только root (или тот же пользователь, под которым запущена служба: нужно для проверок).
"""
from __future__ import annotations

import base64
import os
import pwd
import socket
import socketserver
import threading
import time
from typing import Any, Dict, List, Optional

from . import proto, store

BACKLOG_BYTES = 1_500_000          # сколько хвоста записи отдаём наблюдателю, подключившемуся позже


class Sess:
    def __init__(self, sid: str, user: str, uid: int, info: Dict[str, Any], cast: store.Cast, conn: socket.socket) -> None:
        self.id, self.user, self.uid = sid, user, uid
        self.ip = str(info.get("ip", ""))[:64]
        self.cmd = str(info.get("cmd", ""))[:500]
        self.tty = str(info.get("tty", ""))[:32]
        self.cols, self.rows = int(info.get("cols") or 0), int(info.get("rows") or 0)
        self.start = cast.start
        self.last = time.time()
        self.cast = cast
        self.conn = conn
        self.lock = threading.RLock()
        self.subs: List[socket.socket] = []
        self.dec_o, self.dec_i = store.Decoder(), store.Decoder()
        self.tracker = store.CmdTracker()
        self.ncmds, self.last_cmd = 0, ""
        self.connected = True

    def meta(self, **extra: Any) -> Dict[str, Any]:
        m = {"id": self.id, "user": self.user, "uid": self.uid, "ip": self.ip, "cmd": self.cmd, "tty": self.tty,
             "cols": self.cols, "rows": self.rows, "start": self.start, "active": True,
             "ncmds": self.ncmds, "last_cmd": self.last_cmd, "truncated": self.cast.truncated}
        m.update(extra)
        return m

    def live(self) -> Dict[str, Any]:
        return self.meta(last=self.last, watchers=len(self.subs), connected=self.connected)

    def broadcast(self, ev: Dict[str, Any]) -> None:
        dead = []
        for s in list(self.subs):
            try:
                proto.send(s, ev)
            except OSError:
                dead.append(s)
        for s in dead:
            self.drop(s)

    def drop(self, s: socket.socket) -> None:
        with self.lock:
            if s in self.subs:
                self.subs.remove(s)
        try:
            s.close()
        except OSError:
            pass


class Daemon:
    def __init__(self) -> None:
        self.sessions: Dict[str, Sess] = {}
        self.lock = threading.Lock()
        self.started = time.time()
        self.admin_uids = {0, os.getuid()}
        self.cfg = store.load_config()

    # ───── сеансы ─────
    def open_session(self, conn: socket.socket, uid: int, msg: Dict[str, Any]) -> Optional[Sess]:
        try:
            user = pwd.getpwuid(uid).pw_name
        except KeyError:
            user = f"uid{uid}"
        resume = str(msg.get("resume") or "")
        cap = int(self.cfg.get("max_mb", 100)) * 1024 * 1024
        if resume:
            meta = store.read_meta(resume)
            if not (store.valid_id(resume) and meta and meta.get("active") and meta.get("uid") == uid and resume not in self.sessions):
                return None
            hdr, _ = store.read_cast(resume, tail_bytes=1)
            cast = store.Cast(resume, {"timestamp": meta.get("start", time.time())}, append=True, cap_bytes=cap)
            s = Sess(resume, user, uid, meta, cast, conn)
            s.start = float(meta.get("start", s.start))
            s.cast.start = s.start
            s.ncmds, s.last_cmd = int(meta.get("ncmds", 0)), str(meta.get("last_cmd", ""))
            s.cast.event("m", "служба n-watchdog восстановила связь")
        else:
            sid = store.new_id(user)
            now = time.time()
            header = {"version": 2, "width": int(msg.get("cols") or 80), "height": int(msg.get("rows") or 24), "timestamp": now,
                      "env": {"TERM": str(msg.get("term", ""))[:32]},
                      "nwatch": {"id": sid, "user": user, "uid": uid, "ip": str(msg.get("ip", ""))[:64],
                                 "cmd": str(msg.get("cmd", ""))[:500]}}
            cast = store.Cast(sid, header, cap_bytes=cap)
            s = Sess(sid, user, uid, msg, cast, conn)
        with self.lock:
            self.sessions[s.id] = s
        store.write_meta(s.id, s.meta())
        return s

    def feed(self, s: Sess, msg: Dict[str, Any]) -> bool:
        """Событие от рекордера. False — сеанс завершён."""
        kind = msg.get("e")
        s.last = time.time()
        with s.lock:
            if kind in ("o", "i"):
                try:
                    raw = base64.b64decode(msg.get("d", ""), validate=False)
                except ValueError:
                    return True
                if kind == "o":
                    text = s.dec_o.feed(raw)
                    ek = "o"
                elif msg.get("p"):
                    text = "*" * len(s.dec_i.feed(raw))
                    ek = "p"
                else:
                    text = s.dec_i.feed(raw)
                    ek = "i"
                if not text:
                    return True
                t = s.cast.event(ek, text)
                if ek == "i":
                    for line, _approx in s.tracker.feed(text):
                        s.ncmds += 1
                        s.last_cmd = line[:200]
                s.broadcast({"e": ek, "t": t, "d": text})
            elif kind == "r":
                s.cols, s.rows = int(msg.get("c") or s.cols), int(msg.get("r") or s.rows)
                t = s.cast.event("r", f"{s.cols}x{s.rows}")
                s.broadcast({"e": "r", "t": t, "c": s.cols, "r": s.rows})
            elif kind == "end":
                self.finish(s, "ended", code=msg.get("code"))
                return False
        return True

    def finish(self, s: Sess, state: str, code: Any = None) -> None:
        with s.lock:
            s.broadcast({"e": "end", "state": state, "code": code})
            for sub in list(s.subs):
                s.drop(sub)
            s.cast.close()
            store.write_meta(s.id, s.meta(active=False, end=time.time(), state=state, code=code))
        with self.lock:
            self.sessions.pop(s.id, None)

    # ───── запросы администратора ─────
    def listing(self, limit: int = 200, show_short: bool = False) -> List[Dict[str, Any]]:
        with self.lock:
            live = {sid: s.live() for sid, s in self.sessions.items()}
        rows = list(live.values())
        for m in store.list_meta():
            if m["id"] not in live:
                if m.get("active"):
                    m = dict(m, state="waiting")      # рекордер ещё может переподключиться
                rows.append(m)
        rows = store.visible(rows, float(self.cfg.get("min_secs", 3)), show_short)
        rows.sort(key=lambda m: m.get("start", 0), reverse=True)
        return rows[:limit]

    def admin(self, conn: socket.socket, msg: Dict[str, Any]) -> None:
        op = msg.get("op")
        if op == "ls":
            proto.send(conn, {"ok": True, "items": self.listing(int(msg.get("limit") or 200), bool(msg.get("all")))})
        elif op == "status":
            with self.lock:
                n = len(self.sessions)
            proto.send(conn, {"ok": True, "active": n, "uptime": time.time() - self.started, "users": self.cfg["users"]})
        elif op in ("kill", "say"):
            s = self.sessions.get(str(msg.get("id", "")))
            if not s or not s.connected:
                proto.send(conn, {"ok": False, "error": "Сеанс не найден или уже закрыт."})
                return
            cmd = {"c": "kill"} if op == "kill" else {"c": "msg", "text": str(msg.get("text", ""))[:500]}
            try:
                with s.lock:
                    proto.send(s.conn, cmd)
                    if op == "say":
                        t = s.cast.event("m", "администратор: " + cmd["text"])
                        s.broadcast({"e": "m", "t": t, "d": "администратор: " + cmd["text"]})
            except OSError:
                proto.send(conn, {"ok": False, "error": "Не удалось передать команду рекордеру."})
                return
            proto.send(conn, {"ok": True})
        elif op == "watch":
            self.watch(conn, str(msg.get("id", "")))
        else:
            proto.send(conn, {"ok": False, "error": "Неизвестная команда."})

    def watch(self, conn: socket.socket, sid: str) -> None:
        s = self.sessions.get(sid)
        if not s:
            proto.send(conn, {"ok": False, "error": "Сеанс не идёт. Для завершённых: nwatch replay ID."})
            return
        with s.lock:                                   # пока читаем хвост, новых событий не добавят
            try:
                s.cast.f.flush()
                hdr, events = store.read_cast(sid, tail_bytes=BACKLOG_BYTES)
            except OSError:
                events = []
            conn.settimeout(3)
            proto.send(conn, {"ok": True, "watch": True, "meta": s.live()})
            for t, k, d in events:
                if k in ("o", "i", "p", "m"):
                    proto.send(conn, {"e": k, "t": t, "d": d, "back": True})
                elif k == "r":
                    c, _, r = d.partition("x")
                    proto.send(conn, {"e": "r", "t": t, "c": int(c or 0), "r": int(r or 0), "back": True})
            proto.send(conn, {"e": "live"})
            s.subs.append(conn)
        # дальше события шлёт broadcast; здесь ждём, пока наблюдатель не отключится
        try:
            conn.settimeout(3)                         # тот же таймаут защищает запись от «зависшего» наблюдателя
            while True:
                try:
                    if not conn.recv(4096):
                        break
                except socket.timeout:
                    continue
        except OSError:
            pass
        s.drop(conn)

    # ───── служебное ─────
    def janitor(self) -> None:
        while True:
            time.sleep(30)
            try:
                if time.time() - self.started > 90:
                    for m in store.list_meta():
                        if m.get("active") and m["id"] not in self.sessions:
                            m.update(active=False, end=time.time(), state="lost")
                            store.write_meta(m["id"], m)
                if int(time.time()) % 3600 < 30:
                    store.purge(int(self.cfg.get("keep_days", 30)), int(self.cfg.get("short_keep_days", 1)), float(self.cfg.get("min_secs", 3)))
            except Exception:  # noqa: BLE001
                pass


class Handler(socketserver.BaseRequestHandler):
    server: "Server"

    def handle(self) -> None:
        d = self.server.daemon
        conn: socket.socket = self.request
        try:
            uid = proto.peer_uid(conn)
        except OSError:
            return
        rd = proto.Reader(conn)
        msg = rd.next(10)
        if not msg:
            return
        try:
            if msg.get("op") == "rec":
                self.record(d, conn, rd, uid, msg)
            elif uid in d.admin_uids:
                d.admin(conn, msg)
            else:
                proto.send(conn, {"ok": False, "error": "Только root."})
        except OSError:
            pass
        finally:
            try:
                conn.close()
            except OSError:
                pass

    def record(self, d: Daemon, conn: socket.socket, rd: proto.Reader, uid: int, msg: Dict[str, Any]) -> None:
        s = d.open_session(conn, uid, msg)
        if s is None:
            proto.send(conn, {"ok": False, "error": "Сеанс не найден."})
            return
        proto.send(conn, {"ok": True, "id": s.id, "banner": bool(d.cfg.get("banner", True))})
        conn.settimeout(None)
        try:
            while True:
                for ev in rd.lines():
                    if not d.feed(s, ev):
                        return
                if not rd.fill():
                    break
        except OSError:
            pass
        # связь оборвалась без «end»: сеанс может возобновиться, если рекордер жив (перезапуск службы)
        s.connected = False
        with s.lock:
            s.cast.event("m", "связь с рекордером потеряна")
            store.write_meta(s.id, s.meta())
            s.cast.close()
            for sub in list(s.subs):
                s.drop(sub)
        with d.lock:
            if d.sessions.get(s.id) is s:
                d.sessions.pop(s.id)


class Server(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, path: str, daemon: Daemon) -> None:
        self.daemon = daemon
        super().__init__(path, Handler)


def serve() -> int:
    path = proto.sock_path()
    os.makedirs(os.path.dirname(path), mode=0o755, exist_ok=True)
    os.makedirs(store.sessions_dir(), mode=0o700, exist_ok=True)
    try:
        os.unlink(path)
    except OSError:
        pass
    d = Daemon()
    srv = Server(path, d)
    os.chmod(path, 0o666)                 # подключиться может любой, но смотреть и управлять — только root
    threading.Thread(target=d.janitor, daemon=True).start()
    store.purge(int(d.cfg.get("keep_days", 30)), int(d.cfg.get("short_keep_days", 1)), float(d.cfg.get("min_secs", 3)))
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0
