/* Наблюдение: кто из пользователей сейчас на сервере и что у него на экране терминала (по данным n.watchdog). */
(function () {
  'use strict';
  var D = window.Desk, h = D.h;

  /* Небольшой эмулятор терминала: курсор, цвета, прокрутка, очистка, запасной экран (vim, htop). */
  function VT(cols, rows) { this.alt = null; this.reset(cols || 80, rows || 24); }
  VT.prototype.reset = function (cols, rows) {
    this.cols = cols; this.rows = rows; this.x = 0; this.y = 0; this.wrap = false; this.sx = 0; this.sy = 0;
    this.top = 0; this.bot = rows - 1; this.st = ''; this.params = ''; this.attr = {}; this.cur = true;
    this.grid = []; for (var i = 0; i < rows; i++) this.grid.push(this.blank());
  };
  VT.prototype.blank = function () { var r = []; for (var i = 0; i < this.cols; i++) r.push([' ', null]); return r; };
  VT.prototype.resize = function (cols, rows) {
    if (cols === this.cols && rows === this.rows) return;
    var g = [], i, j;
    for (i = 0; i < rows; i++) { var r = []; for (j = 0; j < cols; j++) r.push((this.grid[i] && this.grid[i][j]) || [' ', null]); g.push(r); }
    this.grid = g; this.cols = cols; this.rows = rows; this.top = 0; this.bot = rows - 1; this.x = Math.min(this.x, cols - 1); this.y = Math.min(this.y, rows - 1);
  };
  VT.prototype.scroll = function (n) {
    var i; // n>0 — вверх
    for (i = 0; i < Math.abs(n); i++) {
      if (n > 0) { this.grid.splice(this.top, 1); this.grid.splice(this.bot, 0, this.blank()); }
      else { this.grid.splice(this.bot, 1); this.grid.splice(this.top, 0, this.blank()); }
    }
  };
  VT.prototype.lf = function () { if (this.y === this.bot) this.scroll(1); else if (this.y < this.rows - 1) this.y++; };
  VT.prototype.put = function (ch) {
    if (this.wrap) { this.x = 0; this.lf(); this.wrap = false; }
    this.grid[this.y][this.x] = [ch, this.attr.fg !== undefined || this.attr.bg !== undefined || this.attr.b || this.attr.u || this.attr.r || this.attr.d || this.attr.i ? Object.assign({}, this.attr) : null];
    if (this.x < this.cols - 1) this.x++; else this.wrap = true;
  };
  function clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }
  VT.prototype.erase = function (y, x0, x1) { for (var x = x0; x <= x1; x++) this.grid[y][x] = [' ', null]; };
  VT.prototype.sgr = function (p) {
    var a = this.attr, i = 0, n;
    if (!p.length) p = [0];
    for (; i < p.length; i++) {
      n = p[i];
      if (n === 0) this.attr = a = {}; else if (n === 1) a.b = 1; else if (n === 2) a.d = 1; else if (n === 3) a.i = 1; else if (n === 4) a.u = 1; else if (n === 7) a.r = 1;
      else if (n === 22) { delete a.b; delete a.d; } else if (n === 23) delete a.i; else if (n === 24) delete a.u; else if (n === 27) delete a.r;
      else if (n >= 30 && n <= 37) a.fg = n - 30; else if (n === 39) delete a.fg; else if (n >= 40 && n <= 47) a.bg = n - 40; else if (n === 49) delete a.bg;
      else if (n >= 90 && n <= 97) a.fg = n - 90 + 8; else if (n >= 100 && n <= 107) a.bg = n - 100 + 8;
      else if (n === 38 || n === 48) {
        var key = n === 38 ? 'fg' : 'bg';
        if (p[i + 1] === 5) { a[key] = p[i + 2] | 0; i += 2; } else if (p[i + 1] === 2) { a[key] = 'rgb(' + (p[i + 2] | 0) + ',' + (p[i + 3] | 0) + ',' + (p[i + 4] | 0) + ')'; i += 4; }
      }
    }
  };
  VT.prototype.csi = function (final, raw) {
    var priv = raw.charAt(0) === '?', p = raw.replace(/^[?>!]/, '').split(';').map(function (v) { return v === '' ? 0 : parseInt(v, 10) || 0; }), n = p[0] || 1, i;
    switch (final) {
      case 'A': this.y = Math.max(this.top, this.y - n); break;
      case 'B': this.y = Math.min(this.bot, this.y + n); break;
      case 'C': this.x = Math.min(this.cols - 1, this.x + n); break;
      case 'D': this.x = Math.max(0, this.x - n); break;
      case 'E': this.y = Math.min(this.bot, this.y + n); this.x = 0; break;
      case 'F': this.y = Math.max(this.top, this.y - n); this.x = 0; break;
      case 'G': this.x = clamp(n - 1, 0, this.cols - 1); break;
      case 'd': this.y = clamp(n - 1, 0, this.rows - 1); break;
      case 'H': case 'f': this.y = clamp((p[0] || 1) - 1, 0, this.rows - 1); this.x = clamp((p[1] || 1) - 1, 0, this.cols - 1); break;
      case 'J':
        if (p[0] === 0) { this.erase(this.y, this.x, this.cols - 1); for (i = this.y + 1; i < this.rows; i++) this.erase(i, 0, this.cols - 1); }
        else if (p[0] === 1) { for (i = 0; i < this.y; i++) this.erase(i, 0, this.cols - 1); this.erase(this.y, 0, this.x); }
        else { for (i = 0; i < this.rows; i++) this.erase(i, 0, this.cols - 1); }
        break;
      case 'K': if (p[0] === 0) this.erase(this.y, this.x, this.cols - 1); else if (p[0] === 1) this.erase(this.y, 0, this.x); else this.erase(this.y, 0, this.cols - 1); break;
      case 'L': if (this.y >= this.top && this.y <= this.bot) { var t = this.top; this.top = this.y; this.scroll(-n); this.top = t; } break;
      case 'M': if (this.y >= this.top && this.y <= this.bot) { var t2 = this.top; this.top = this.y; this.scroll(n); this.top = t2; } break;
      case 'P': this.grid[this.y].splice(this.x, n); while (this.grid[this.y].length < this.cols) this.grid[this.y].push([' ', null]); break;
      case '@': for (i = 0; i < n; i++) this.grid[this.y].splice(this.x, 0, [' ', null]); this.grid[this.y].length = this.cols; break;
      case 'X': this.erase(this.y, this.x, Math.min(this.cols - 1, this.x + n - 1)); break;
      case 'S': this.scroll(n); break;
      case 'T': this.scroll(-n); break;
      case 'm': this.sgr(raw.replace(/^[?>!]/, '') === '' ? [] : p); break;
      case 'r': this.top = clamp((p[0] || 1) - 1, 0, this.rows - 1); this.bot = clamp((p[1] || this.rows) - 1, this.top, this.rows - 1); this.x = 0; this.y = this.top; break;
      case 's': this.sx = this.x; this.sy = this.y; break;
      case 'u': this.x = this.sx; this.y = this.sy; break;
      case 'h': case 'l':
        if (priv) p.forEach(function (m) {
          if (m === 25) this.cur = final === 'h';
          else if (m === 1049 || m === 1047 || m === 47) this.screen(final === 'h');
        }, this);
        break;
      default: break;
    }
    this.wrap = false;
  };
  VT.prototype.screen = function (on) {
    if (on && !this.alt) { this.alt = { grid: this.grid, x: this.x, y: this.y }; this.reset(this.cols, this.rows); }
    else if (!on && this.alt) { var a = this.alt; this.alt = null; this.grid = a.grid; this.x = a.x; this.y = a.y; this.top = 0; this.bot = this.rows - 1; }
  };
  VT.prototype.write = function (s) {
    for (var i = 0; i < s.length; i++) {
      var c = s.charAt(i), code = c.charCodeAt(0);
      if (this.st === '') {
        if (code === 27) this.st = 'e';
        else if (c === '\n' || code === 11 || code === 12) { this.x = 0; this.lf(); }
        else if (c === '\r') { this.x = 0; this.wrap = false; }
        else if (c === '\b') { if (this.x > 0) this.x--; this.wrap = false; }
        else if (c === '\t') { this.x = Math.min(this.cols - 1, (this.x + 8) & ~7); }
        else if (code >= 32 && code !== 127) this.put(c);
      } else if (this.st === 'e') {
        this.st = '';
        if (c === '[') { this.st = 'c'; this.params = ''; }
        else if (c === ']') this.st = 'o';
        else if (c === '(' || c === ')' || c === '#' || c === '%') this.st = 's';
        else if (c === '7') { this.sx = this.x; this.sy = this.y; }
        else if (c === '8') { this.x = this.sx; this.y = this.sy; }
        else if (c === 'M') { if (this.y === this.top) this.scroll(-1); else if (this.y > 0) this.y--; }
        else if (c === 'D') this.lf();
        else if (c === 'E') { this.x = 0; this.lf(); }
        else if (c === 'c') this.reset(this.cols, this.rows);
      } else if (this.st === 's') this.st = '';
      else if (this.st === 'c') {
        if (code >= 0x40 && code <= 0x7e) { this.st = ''; this.csi(c, this.params); } else this.params += c;
      } else if (this.st === 'o') {
        if (code === 7) this.st = ''; else if (code === 27) this.st = 's';
      }
    }
  };
  var BASE = ['#1c1c1c', '#cd3131', '#0dbc79', '#e5e510', '#2472c8', '#bc3fbc', '#11a8cd', '#cccccc', '#666666', '#f14c4c', '#23d18b', '#f5f543', '#3b8eea', '#d670d6', '#29b8db', '#ffffff'];
  function color(v) {
    if (typeof v === 'string') return v;
    if (v < 16) return BASE[v];
    if (v < 232) { v -= 16; var f = function (k) { return k ? 55 + k * 40 : 0; }; return 'rgb(' + f(Math.floor(v / 36)) + ',' + f(Math.floor(v / 6) % 6) + ',' + f(v % 6) + ')'; }
    var g = 8 + (v - 232) * 10; return 'rgb(' + g + ',' + g + ',' + g + ')';
  }
  function css(a) {
    if (!a) return '';
    var fg = a.fg !== undefined ? color(a.fg) : null, bg = a.bg !== undefined ? color(a.bg) : null, s = '';
    if (a.r) { var t = fg; fg = bg || '#101216'; bg = t || '#d0d0d0'; }
    if (fg) s += 'color:' + fg + ';'; if (bg) s += 'background:' + bg + ';';
    if (a.b) s += 'font-weight:bold;'; if (a.i) s += 'font-style:italic;'; if (a.u) s += 'text-decoration:underline;'; if (a.d) s += 'opacity:.65;';
    return s;
  }
  VT.prototype.paint = function (pre) {
    var self = this, out = document.createDocumentFragment();
    this.grid.forEach(function (row, y) {
      var line = h('div', { cls: 'vtl' }), run = '', style = null, started = false;
      function flush() { if (!run) return; if (style) { var sp = h('span', { text: run }); sp.style.cssText = style; line.appendChild(sp); } else line.appendChild(document.createTextNode(run)); run = ''; }
      row.forEach(function (cell, x) {
        var s = css(cell[1]), ch = cell[0];
        if (self.cur && y === self.y && x === self.x && !self.wrap) { flush(); line.appendChild(h('span', { cls: 'vtcur', text: ch })); style = null; started = true; return; }
        if (!started || s !== style) { flush(); style = s; started = true; }
        run += ch;
      });
      flush(); out.appendChild(line);
    });
    while (pre.firstChild) pre.removeChild(pre.firstChild);
    pre.appendChild(out);
  };

  function ago(sec) { sec = Math.round(sec); return sec >= 3600 ? Math.floor(sec / 3600) + ' ч ' + Math.floor(sec % 3600 / 60) + ' м' : sec >= 60 ? Math.floor(sec / 60) + ' м ' + (sec % 60) + ' с' : sec + ' с'; }
  function clock(ts) { var d = new Date(ts * 1000), p = function (n) { return (n < 10 ? '0' : '') + n; }; return p(d.getDate()) + '.' + p(d.getMonth() + 1) + ' ' + p(d.getHours()) + ':' + p(d.getMinutes()); }

  D.app({ id: 'watch', title: 'Наблюдение', icon: 'eye', w: 980, h: 640, single: true, desk: true, menu: 'left', desc: 'Кто на сервере и что делает: терминал пользователей вживую', open: function (win) {
    var tbl = D.table({ rowKey: function (r) { return r.id; }, rowClass: function (r) { return r.running ? '' : 'dim'; }, empty: 'Сеансов нет. Нажмите «Следить за…», и новые входы этого пользователя по SSH будут записываться.',
      cols: [{ key: 'running', title: '', render: function (r) { return r.running ? '●' : '○'; } }, { key: 'user', title: 'Пользователь' }, { key: 'ip', title: 'Адрес', render: function (r) { return r.ip || 'локально'; } },
        { key: 'start', title: 'С', render: function (r) { return clock(r.start); } }, { key: 'dur', title: 'Длится', get: function (r) { return (r.end || Date.now() / 1000) - r.start; }, render: function (r) { return ago((r.end || Date.now() / 1000) - r.start); } },
        { key: 'last_cmd', title: 'Сейчас / последняя команда' }], sort: 'start', desc: true });
    tbl.style.maxHeight = '170px'; tbl.style.flex = 'none';
    var info = h('div', { cls: 'dim tiny pad' }), screen = h('div', { cls: 'vt' }), box = h('div', { cls: 'vtbox' }, screen), cmdsBox = h('div', { cls: 'content mono tiny pad', style: { display: 'none', whiteSpace: 'pre-wrap' } });
    var vt = new VT(80, 24), cur = null, off = 0, timer = null, mode = 'term', typed = '', busy = false;
    function fit() { var w = box.clientWidth - 12; if (w > 50) screen.style.fontSize = Math.max(6, Math.min(14, w / (vt.cols * 0.605))) + 'px'; }
    function render() { fit(); vt.paint(screen); }
    function stop() { if (timer) { clearTimeout(timer); timer = null; } }
    function poll() {
      if (!cur || busy) return; busy = true;
      var sid = cur;
      D.get('watch/events', { id: sid, from: off }).then(function (d) {
        busy = false; if (sid !== cur) return;
        if (off === 0 && d.cols) { vt = new VT(d.cols, d.rows || 24); }
        d.events.forEach(function (e) {
          if (e[1] === 'o') vt.write(e[2]);
          else if (e[1] === 'r') { var m = /^(\d+)x(\d+)$/.exec(e[2]); if (m) vt.resize(+m[1], +m[2]); }
          else if (e[1] === 'i') typed = (typed + e[2]).slice(-60);
          else if (e[1] === 'p') typed = (typed + e[2].replace(/./g, '*')).slice(-60);
          else if (e[1] === 'm') vt.write('\r\n[' + e[2] + ']\r\n');
        });
        off = d.next; render();
        var shown = typed.replace(/[\x00-\x1f\x7f]/g, function (c) { return c === '\r' ? '↵' : ''; });
        info.textContent = d.user + ' · ' + vt.cols + '×' + vt.rows + (d.active ? ' · идёт, вводит: ' + shown : ' · сеанс завершён');
        if (d.active) timer = setTimeout(poll, 700);
      }).catch(function (e) { busy = false; D.fail(e); });
    }
    function open(r) {
      stop(); cur = r.id; off = 0; vt = new VT(r.cols || 80, r.rows || 24); typed = ''; screen.textContent = ''; busy = false; poll();
    }
    function showCmds() {
      var r = tbl.sel()[0]; if (!r) return D.toast('Выберите сеанс в списке');
      D.get('watch/cmds', { id: r.id }).then(function (d) {
        var p = function (n) { return (n < 10 ? '0' : '') + n; };
        cmdsBox.textContent = (d.items.length ? '≈ — строка собрана приблизительно (история, Tab). Точная картина на вкладке «Терминал».\n\n' : '') + (d.items.map(function (c) {
          var t = new Date((d.start + c.t) * 1000); return p(t.getHours()) + ':' + p(t.getMinutes()) + ':' + p(t.getSeconds()) + '  ' + (c.approx ? '≈ ' : '  ') + c.cmd;
        }).join('\n') || 'Команд пока не было.');
        mode = 'cmds'; box.style.display = 'none'; cmdsBox.style.display = '';
      }).catch(D.fail);
    }
    function showTerm() { mode = 'term'; box.style.display = ''; cmdsBox.style.display = 'none'; render(); }
    var showAll = false;
    function load() {
      D.get('watch/status', showAll ? { all: 1 } : null).then(function (d) {
        if (!d.installed) { tbl.set([]); win.status(['n.watchdog не установлен']); info.textContent = 'Установите программу: sudo nsuite install watchdog (или окно «Набор n.suite»).'; return; }
        tbl.set(d.items);
        win.status([d.items.filter(function (i) { return i.running; }).length + ' идёт', 'следим за: ' + (d.users.join(', ') || 'никем'), d.up ? 'служба работает' : 'служба не запущена']);
        if (!d.up && !cur) info.textContent = 'Служба n-watchdog не запущена: sudo systemctl start n-watchdog. Пока видны только записи.';
      }).catch(D.fail);
    }
    function need() { var r = tbl.sel()[0]; if (!r) D.toast('Выберите сеанс в списке'); return r; }
    function act(path, r, extra, ok) { D.post('watch/' + path, Object.assign({ id: r.id }, extra || {})).then(function () { D.toast(ok); load(); }).catch(D.fail); }
    win.body.appendChild(D.toolbar(
      D.btn('Смотреть', function () { var r = need(); if (r) { showTerm(); open(r); } }, { primary: true, icon: 'eye' }),
      D.btn('Команды', showCmds), D.btn('Терминал', showTerm),
      D.btn('Написать…', function () { var r = need(); if (!r) return; if (!r.running) return D.toast('Сеанс уже закончился');
        D.prompt({ title: 'Сообщение пользователю', label: 'Текст появится в его терминале (' + r.user + ')', ok: 'Отправить' }).then(function (t) { if (t && t.trim()) act('say', r, { text: t }, 'Отправлено'); }); }),
      D.btn('Завершить', function () { var r = need(); if (!r) return; if (!r.running) return D.toast('Сеанс уже закончился');
        D.confirm('Завершить сеанс ' + r.user + '? Его терминал закроется, несохранённая работа пропадёт.', { danger: true, ok: 'Завершить' }).then(function (ok) { if (ok) act('kill', r, null, 'Сеанс завершается'); }); }, { danger: true, icon: 'trash' }),
      D.btn('Короткие: скрыты', function (e) { showAll = !showAll; var b = e && e.currentTarget && e.currentTarget.querySelector('span'); if (b) b.textContent = 'Короткие: ' + (showAll ? 'видны' : 'скрыты'); load(); }),
      D.btn('Следить за…', function () {
        D.prompt({ title: 'Следить за пользователем', label: 'Имя пользователя в системе', hint: 'Его новые входы по SSH будут записываться. Уже открытые сеансы не затрагиваются.', ok: 'Включить' }).then(function (n) {
          if (n && n.trim()) D.post('watch/users', { op: 'add', name: n.trim() }).then(function () { D.toast('Слежка включена'); load(); }).catch(D.fail); }); }, { icon: 'plus' }),
      D.btn('Не следить…', function () {
        D.get('watch/status').then(function (d) {
          if (!d.users.length) return D.toast('Пока ни за кем не следим');
          D.prompt({ title: 'Перестать следить', label: 'Имя пользователя (сейчас: ' + d.users.join(', ') + ')', ok: 'Выключить' }).then(function (n) {
            if (n && n.trim()) D.post('watch/users', { op: 'remove', name: n.trim() }).then(function () { D.toast('Слежка выключена'); load(); }).catch(D.fail); }); }).catch(D.fail); })));
    win.body.appendChild(tbl); win.body.appendChild(info); win.body.appendChild(box); win.body.appendChild(cmdsBox);
    tbl.addEventListener('dblclick', function () { var r = tbl.sel()[0]; if (r) { showTerm(); open(r); } });
    win.closers.push(stop);
    win.every(5000, load);
  } });
})();
