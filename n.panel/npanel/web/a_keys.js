/* Ключи SSH: кто может заходить на сервер. Добавить, удалить, создать новую пару. */
(function () {
  'use strict';
  var D = window.Desk, h = D.h;
  function save(name, text) {
    var a = h('a', { href: URL.createObjectURL(new Blob([text], { type: 'text/plain' })), download: name }); document.body.appendChild(a); a.click(); a.remove();
  }
  function copy(text) {
    var done = function () { D.toast('Скопировано'); };
    if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(text).then(done, function () { D.toast('Не удалось скопировать', 'bad'); });
    else { var t = h('textarea', { value: text }); document.body.appendChild(t); t.select(); try { document.execCommand('copy'); done(); } catch (e) { } t.remove(); }
  }
  D.app({ id: 'sshkeys', title: 'Ключи SSH', icon: 'key', w: 800, h: 520, single: true, desk: true, menu: 'left', desc: 'Кто может заходить на сервер по SSH-ключу', open: function (win) {
    var who = h('select'), note = h('div', { cls: 'dim tiny pad' });
    var tbl = D.table({ rowKey: function (r) { return r.fp; }, empty: 'Ключей нет: по SSH этот пользователь заходит только по паролю',
      cols: [{ key: 'comment', title: 'Название', render: function (r) { return r.comment || '(без названия)'; } }, { key: 'type', title: 'Тип', render: function (r) { return r.type.replace('ssh-', '').replace('@openssh.com', ''); } },
        { key: 'fp', title: 'Отпечаток' }, { key: 'options', title: 'Ограничения' }] });
    function cur() { return who.value; }
    function load() {
      D.get('sshkeys/list', { name: cur() }).then(function (d) {
        tbl.set(d.keys); win.status([d.keys.length + ' ключ(ей)', d.path]);
        note.textContent = d.password ? 'Вход по паролю на сервере включён. Когда добавите свой ключ, его лучше выключить: пароли перебирают боты.' : 'Вход по паролю выключен: заходить можно только по ключам.';
      }).catch(D.fail);
    }
    function add() {
      D.form({ title: 'Добавить ключ', icon: 'key', ok: 'Добавить', width: 520, fields: [
        { key: 'key', type: 'textarea', label: 'Публичный ключ', rows: 4, hint: 'Одна строка из файла с расширением .pub: ssh-ed25519 AAAA… Приватный ключ сюда вставлять не нужно.' },
        { key: 'label', label: 'Название (чтобы потом узнать)', value: '' }],
        validate: function (v) { return v.key.trim() ? true : 'Вставьте ключ.'; } }).then(function (v) {
        if (v) D.post('sshkeys/add', { name: cur(), key: v.key, label: v.label }).then(function () { D.toast('Ключ добавлен'); load(); }).catch(D.fail);
      });
    }
    function gen() {
      D.form({ title: 'Создать новый ключ', icon: 'key', ok: 'Создать', width: 480, fields: [
        { key: 'label', label: 'Название', value: 'телефон', hint: 'Панель создаст пару ключей, публичный ключ сразу добавит на сервер, а приватный отдаст вам одним файлом.' }] }).then(function (v) {
        if (!v) return;
        D.post('sshkeys/generate', { name: cur(), label: v.label }).then(function (r) {
          var ta = h('textarea', { cls: 'editor mono', readOnly: true, rows: 8, style: { width: '100%' }, value: r.private });
          D.alert(h('div', null,
            h('p', { text: 'Ключ создан и уже добавлен на сервер. Приватный ключ показывается один раз и на сервере не сохраняется: скачайте его сейчас и никому не отдавайте.' }),
            ta, h('div', { cls: 'row' }, D.btn('Скачать файл', function () { save(r.filename, r.private); }, { primary: true, icon: 'save' }), D.btn('Копировать', function () { copy(r.private); }))), 'Ваш новый ключ');
          load();
        }).catch(D.fail);
      });
    }
    function del() {
      var k = tbl.sel()[0]; if (!k) return;
      D.confirm('Удалить ключ «' + (k.comment || k.fp) + '»? Заходить по нему больше будет нельзя.', { danger: true, ok: 'Удалить' }).then(function (ok) {
        if (ok) D.post('sshkeys/remove', { name: cur(), fp: k.fp }).then(function () { load(); }).catch(D.fail);
      });
    }
    win.body.appendChild(D.toolbar(h('span', { text: 'Пользователь:' }), who, D.btn('Добавить ключ…', add, { primary: true, icon: 'plus' }), D.btn('Создать новый…', gen, { icon: 'key' }),
      D.btn('Удалить', del, { danger: true, icon: 'trash' }), D.btn('Копировать ключ', function () { var k = tbl.sel()[0]; if (k) copy([k.type, k.data, k.comment].join(' ').trim()); })));
    win.body.appendChild(tbl); win.body.appendChild(note);
    who.addEventListener('change', load);
    D.get('sshkeys/users').then(function (d) {
      d.users.forEach(function (u) { who.appendChild(h('option', { value: u.name, text: u.name + (u.keys ? ' (' + u.keys + ')' : '') })); });
      if (d.users.some(function (u) { return u.name === 'root'; })) who.value = 'root';
      load();
    }).catch(D.fail);
  } });
})();
