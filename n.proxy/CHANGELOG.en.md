# n.proxy Changelog

## 1.0 (Build 10) — Initial public release

- Added an HTTP proxy with HTTPS CONNECT tunneling and Basic authentication.
- Added shared configuration at /etc/n-suite/proxy.json for root and nbots processes.
- Added NPROXY_CONFIG path override and atomic configuration writes with mode 640.
- Added strict configuration validation.
- Added a Telegram Bot API connectivity check through the configured proxy.
