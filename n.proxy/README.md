# n.proxy 1.0 (Build 10)

Общая библиотека HTTP/HTTPS-прокси для сетевых программ n.suite. Только стандартная библиотека Python 3.10+.

Общее описание набора: [../README.md](../README.md). Устройство набора: [../docs/ARCHITECTURE.md](../docs/ARCHITECTURE.md).
Установка: [../docs/INSTALL.md](../docs/INSTALL.md).

## Возможности

- HTTP-прокси с туннелированием HTTPS (CONNECT).
- Авторизация Basic (логин и пароль).
- Единая конфигурация для процессов, работающих от root и от группы `nbots`.
- Атомарная запись конфигурации с правами `640`, владелец `root:nbots`.
- Проверка доступа к Telegram Bot API без токена.
- SOCKS5 не поддерживается: стандартная библиотека не содержит SOCKS-клиента.

## Конфигурация

Файл по умолчанию: `/etc/n-suite/proxy.json`. Альтернативный путь задаётся переменной `NPROXY_CONFIG`.

| Поле | Значение |
|---|---|
| `enabled` | `true` или `false`; строковое значение `"false"` не включает прокси |
| `host` | адрес прокси без схемы и пути |
| `port` | от 1 до 65535 |
| `username`, `password` | необязательная пара; указывается только вместе |

Управление выполняется командой `sudo nbots proxy`. Пароль не передаётся в аргументах командной строки
и не выводится в интерфейс.

## Программный интерфейс

| Объект | Назначение |
|---|---|
| `ProxyConfig` | параметры прокси; `validate()` проверяет значения |
| `ProxyError` | ошибка конфигурации или соединения |
| `load_config(path=None)` | читает конфигурацию; при отсутствии файла возвращает отключённый прокси |
| `save_config(config, path=None)` | проверяет и атомарно записывает конфигурацию |
| `build_opener(config=None)` | возвращает `urllib`-opener с учётом настроек прокси |
| `test_proxy(config=None, timeout=15)` | проверяет доступ к Telegram через прокси |

```python
from nproxy import build_opener

opener = build_opener()
with opener.open("https://api.telegram.org", timeout=15) as response:
    print(response.status)
```

## Тесты

```
python3 -B -m unittest discover -s tests
```

Запускать из каталога `n.proxy`.
