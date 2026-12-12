import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from nui import term as ui  # noqa: E402


class WrapTests(unittest.TestCase):
    def test_wrap_fits_width_and_keeps_all_text(self):
        for text in ("короткий текст", "слово " * 30, "x" * 100, "\U0001F4DD " + "ы" * 70, "a\nb"):
            for w in (8, 20, 40):
                lines = ui.wrap(text, w)
                self.assertTrue(all(ui.vlen(x) <= w for x in lines), (text, w, lines))
                self.assertEqual("".join(lines).replace(" ", ""), text.replace(" ", "").replace("\n", ""))

    def test_icon_is_not_left_alone_before_long_name(self):
        lines = ui.wrap("\U0001F4DD " + "ы" * 70, 30)
        self.assertGreater(len(lines[0]), 2)

    def test_pack_hints_keeps_every_hint(self):
        hints = [("Enter", "открыть"), ("C", "Копировать"), ("X", "Вырезать"), ("V", "Вставить"), ("D", "В корзину"),
                 ("R", "Переименовать"), ("N", "Создать"), ("Esc", "назад")]
        rows = ui.pack_hints(hints, 36, True)
        self.assertGreater(len(rows), 1)
        self.assertEqual([h for r in rows for h in r], hints)
        for r in rows:
            self.assertLessEqual(sum(len(k) + 2 + 1 + len(lab) for k, lab in r) + 2 * (len(r) - 1), 36)



class AutoWidthTests(unittest.TestCase):
    def test_menu_grows_instead_of_wrapping(self):
        import re
        from nui import term as T

        class F:
            out = None
            crumbs = []
            title = "x"
            def size(self): return (120, 30)
            def render(self, x): F.out = x; raise KeyboardInterrupt
            def key(self, timeout=1): return "esc"
            def __getattr__(self, n): return lambda *a, **k: None
        items = [("u", "Обновить из GitHub", "подтянуть новые файлы сайта (Обновить / Принудительно / Отменить)")]
        try:
            T.menu(F(), "Действия", items, width=70)
        except KeyboardInterrupt:
            pass
        txt = re.sub(r"\x1b\[[0-9;?]*[a-zA-Z]", "", "\n".join(F.out) if isinstance(F.out, list) else str(F.out))
        self.assertIn("Обновить из GitHub  подтянуть новые файлы сайта (Обновить / Принудительно / Отменить)", txt)


class OneLineMenuTests(unittest.TestCase):
    def test_long_descriptions_do_not_double_rows(self):
        import re

        class F:
            crumbs = []
            def size(self): return (50, 30)
            def render(self, x): F.out = x; raise KeyboardInterrupt
            def __getattr__(self, n): return lambda *a, **k: None

        items = [(str(i), f"Пункт {i}", "очень длинное пояснение " * 3) for i in range(1, 6)]
        with self.assertRaises(KeyboardInterrupt):
            ui.menu(F(), "Меню", items)
        lines = [re.sub(r"\x1b\[[0-9;]*m", "", x) for x in F.out]
        at = [n for n, x in enumerate(lines) if "Пункт " in x]
        self.assertEqual(at, list(range(at[0], at[0] + 5)))


class NarrowDesktopTests(unittest.TestCase):
    def test_saved_desktop_mode_does_not_block_phone(self):
        old, ui.MODE = ui.MODE, "desktop"
        try:
            self.assertTrue(ui.is_compact(53))
            self.assertFalse(ui.is_compact(70))
        finally:
            ui.MODE = old


class _Fake:
    crumbs: list = []

    def __init__(self, w, h):
        self.w, self.h, self.hit = w, h, []

    def size(self):
        return (self.w, self.h)


class RenderTests(unittest.TestCase):
    def test_same_frame_is_not_sent_twice(self):
        term = ui.Term.__new__(ui.Term)
        sent = []
        term._w, term.size, term._sync_mouse, term.resized = sent.append, lambda: (40, 3), lambda: None, False
        term.render(["a"])
        term.render(["a"])
        self.assertEqual(len(sent), 1)
        term.render(["b"])
        term.resized = True
        term.render(["b"])
        self.assertEqual(len(sent), 3)


class StyleTests(unittest.TestCase):
    def setUp(self):
        self.old = ui.COLOR, ui.UNICODE
        ui.COLOR = True

    def tearDown(self):
        ui.COLOR, ui.UNICODE = self.old

    def test_window_keeps_exact_width(self):
        for width in (30, 52, 100):
            for line in ui.box(["текст", ui.st("цвет", ui.C.ok)], width, title="Заголовок"):
                self.assertEqual(ui.vlen(line), width)

    def test_long_title_is_not_pushed_out_by_buttons(self):
        top = ui.ANSI_RE.sub("", ui.box([], 30, title="Пользователи и группы")[0])
        self.assertIn("Пользователи и группы", top)
        self.assertEqual(ui.vlen(top), 30)

    def test_dock_tap_zones_match_what_is_drawn(self):
        for w in (36, 53, 120):
            term = _Fake(w, 30)
            lines = ui.frame(term, [], [("Enter", "открыть"), ("C", "Копировать"), ("Esc", "назад")])
            self.assertTrue(term.hit)
            for row, x0, x1, token in term.hit:
                part = ui.ANSI_RE.sub("", lines[row - 1])[x0:x1]
                self.assertIn(token.lower(), part.lower(), (w, part))

    def test_screen_height_is_unchanged(self):
        for sheet in ("", "Список"):
            lines = ui.frame(_Fake(90, 24), ["a"] * 40, [("Esc", "назад")], ("ok", "готово"), sheet=sheet)
            self.assertEqual(len(lines), 24)


if __name__ == "__main__":
    unittest.main()


class MouseWantedTests(unittest.TestCase):
    def setUp(self):
        self._old = dict(os.environ)
        for k in ("NUI_MOUSE", "TUFFOS"):
            os.environ.pop(k, None)

    def tearDown(self):
        os.environ.clear(); os.environ.update(self._old)

    def test_wide_screen_needs_opt_in(self):
        self.assertFalse(ui.mouse_wanted(140))
        self.assertTrue(ui.mouse_wanted(40))
        os.environ["TUFFOS"] = "1"
        self.assertTrue(ui.mouse_wanted(140))
        os.environ["NUI_MOUSE"] = "0"
        self.assertFalse(ui.mouse_wanted(140))
