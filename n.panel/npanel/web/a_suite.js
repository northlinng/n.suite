/* Набор n.suite: какие программы стоят, их версии, установка и обновление в один клик. */
(function () {
  'use strict';
  var D = window.Desk, h = D.h;
  D.app({ id: 'suite', title: 'Набор n.suite', icon: 'package', w: 860, h: 520, single: true, desk: true, menu: 'left', desc: 'Программы набора: версии, установка, обновление', open: function (win) {
    var tbl = D.table({ rowKey: function (r) { return r.id; }, empty: 'Список пуст',
      cols: [{ key: 'title', title: 'Программа', render: function (r) { return r.title; } },
        { key: 'state', title: 'Состояние', render: function (r) { return r.lib ? 'встроена в программы' : !r.installed ? 'не установлена' : r.active === false ? 'остановлена' : r.active ? 'работает' : 'установлена'; } },
        { key: 'version', title: 'Версия', render: function (r) { return r.lib ? '' : r.version || '—'; } },
        { key: 'libs', title: 'Встроено', render: function (r) { return Object.keys(r.libs).map(function (k) { return k + ' ' + r.libs[k]; }).join(', '); } },
        { key: 'desc', title: 'Что это' }] });
    var note = h('div', { cls: 'dim tiny pad' });
    function sel() { return tbl.sel()[0]; }
    function job(r, title) { D.openJob(r.id, title, function () { load(); }); }
    function load() {
      D.get('suite/list').then(function (d) {
        tbl.set(d.items);
        var n = d.items.filter(function (i) { return i.installed && !i.lib; }).length;
        win.status([n + ' установлено']);
        note.textContent = d.nsuite ? 'Обновление берёт свежую версию из репозитория. Если обновляется сама панель, она на несколько секунд перезапустится.' : 'Менеджер nsuite не найден, установка из панели недоступна.';
      }).catch(D.fail);
    }
    function run(action, ids, title) { D.post('suite/run', { action: action, ids: ids }).then(function (r) { job(r, title); }).catch(D.fail); }
    win.body.appendChild(D.toolbar(
      D.btn('Проверить обновления', function () { run('check', [], 'Проверка обновлений'); }, { icon: 'refresh' }),
      D.btn('Обновить всё', function () {
        D.confirm('Обновить все установленные программы до свежих версий?', { ok: 'Обновить' }).then(function (ok) { if (ok) run('update', [], 'Обновление набора'); });
      }, { primary: true, icon: 'download' }),
      D.btn('Установить выбранную', function () {
        var s = sel(); if (!s || s.lib) return D.toast('Выберите программу в списке');
        if (s.installed) return D.toast('Уже установлена. Для свежей версии нажмите «Обновить всё»');
        D.confirm('Установить ' + s.title + '?', { ok: 'Установить' }).then(function (ok) { if (ok) run('install', [s.id], 'Установка ' + s.title); });
      }, { icon: 'plus' })));
    win.body.appendChild(tbl); win.body.appendChild(note);
    load();
  } });
})();
