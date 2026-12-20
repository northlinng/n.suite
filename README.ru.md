<p align="center"><img src="banner.svg" alt="Баннер n.suite" width="100%"></p>

# n.suite

[English](README.md)

Набор программ для своего VPS: панель управления в терминале и в браузере, управление nginx, файловый менеджер, почта и Telegram-боты.
Python 3.10+, только стандартная библиотека, Ubuntu 22.04 / 24.04.

## Установка

```bash
curl -fsSL https://raw.githubusercontent.com/northlinng/n.suite/main/get.sh | sudo bash
```

Запустится мастер настройки нового сервера. Чтобы поставить только выбранные программы:

```bash
curl -fsSL https://raw.githubusercontent.com/northlinng/n.suite/main/get.sh | sudo bash -s -- mail bots
```

## Что внутри

| Программа | Что делает |
|---|---|
| [n.core](n.core/README.md) (`nsuite`) | установка, обновление и удаление программ набора, `nhelp` |
| [n.stk](n.stk/README.md) (`stk`) | панель сервера в терминале: nginx, службы, порты, бэкапы, файрвол, пользователи и SSH |
| [n.panel](n.panel/README.md) (`npanel`) | веб-панель: файлы, службы, процессы, пользователи, сеть, логи |
| [n.watchdog](n.watchdog/README.md) (`nwatch`) | запись SSH-сеансов выбранных пользователей и просмотр в реальном времени: кто подключён, что вводит и что видит |
| [n.exp](n.exp/README.md) (`nexp`) | файловый менеджер в терминале, удобный и с телефона |
| [n.mail](n.mail/README.md) (`nmail`) | почта (терминал и веб) поверх Postfix и Dovecot |
| [n.bots](n.bots/README.md) (`nbots`) | Telegram-боты: Sentinel, n.music, Notes, загрузчик сайтов |
| [n.ui](n.ui/README.md), [n.proxy](n.proxy/README.md) | общие библиотеки |

Полная документация, версии и все команды: [README.md](README.md) (на английском).

## Лицензия

PolyForm Noncommercial 1.0.0, см. [LICENSE.md](LICENSE.md).
