# n.ui 1.0 (Build 15)

English release notes: [CHANGELOG.en.md](CHANGELOG.en.md).

Shared n.suite library providing the terminal interface, suite manifest, installed-program registry, shared configuration and event queue. Uses only the Python 3.10+ standard library.

The library is embedded into every suite application so that all programs share consistent interface behavior.

Suite overview: [../README.md](../README.md). Architecture: [../docs/ARCHITECTURE.md](../docs/ARCHITECTURE.md). Installation: [../docs/INSTALL.md](../docs/INSTALL.md).

## Terminal interface (nui.term)

Provides the project palette, frames, gradient meters, menus, actionable lists, pager, input wizards, confirmation dialogs and progress indicators. Supports truecolor, 256-color and monochrome output, UTF-8 and ASCII.

Keyboard shortcuts work with the Russian keyboard layout. Windows are sized to their content.

Example:

    from nui import term as ui

    ui.configure("n.bots", "1.0 (Build 15)", "Telegram bots",
                 config_loader=lambda: {"ui": {"mode": "auto"}})
    with ui.Term() as terminal:
        key = ui.menu(terminal, "Main menu",
                      [("a", "Item", "Description"), ("q", "Exit", "")])

### Layout modes

| Mode | Behavior |
|---|---|
| auto | Compact layout when the terminal is narrower than 80 columns |
| mobile | Always use compact layout: cards instead of tables, touch-friendly controls and wrapped text |
| desktop | Full layout; switches to compact layout below 60 columns |

Set the mode with NUI_MODE or the application's ui.mode configuration value. Legacy STK_* environment variables are also read.

Other variables: NUI_ASCII (ASCII-only output), NUI_TRUECOLOR and NO_COLOR (disable color).

### Appearance

The interface resembles a desktop environment in the project palette: gradient background, titled windows, a top status bar with load and memory information, and keyboard hints along the bottom.

The full gradient is available in truecolor mode. In 256-color mode the background is solid. Disable the background with NUI_WALLPAPER=off or ui.wallpaper=false.

## Suite manifest (nui/suite.json)

The manifest describes each component: name, type (app or lib), directory, package, dependencies, commands, systemd services, installation directory, options and required system packages.

It is the single source of component data for nsuite, nhelp and the interface. Versions are not stored in the manifest; they are read from each package's __init__.py (__version__ and __build__).

Main functions in nui.suite:

| Function | Purpose |
|---|---|
| components(), resolve(selection) | Lists components and resolves selected applications with dependencies in installation order |
| source_version(root, id) | Reads a source version in 1.0+25 format |
| pretty(version) | Converts 1.0+25 to 1.0 (Build 25) |
| version_key(version) | Comparison key; the new format sorts after legacy x.y.z versions |
| detect() | Detects actual installations through /opt/<program>/current |
| config(), save_config() | Reads and writes /etc/n-suite/config.json |
| registry(), register(), unregister() | Manages /etc/n-suite/installed.json |

NSUITE_ROOT (filesystem root prefix) and NSUITE_ETC (configuration directory) override paths, primarily for tests.

## Events (nui.events)

Applications publish events to a shared queue. Sentinel (n.bots) delivers them to Telegram. Only n.bots needs a Telegram token.

Example:

    from nui import events

    events.emit("n.mail", "Message sent")
    events.emit("n.panel", "Disk usage reached 91%",
                level="warn", key="disk", every=3600)

- Levels: info, warn and crit. The key and every parameters limit repeated events.
- Queue directory: /var/lib/n-suite/events. queue contains pending events; log contains delivered events. Override with NSUITE_EVENTS.
- The queue stores up to 500 events and the delivery log up to 300. Event text is limited to 600 characters.
- notify=off in the shared configuration disables event creation.
- emit() does not raise exceptions; queue failures do not interrupt the calling application.

## Tests

Run from the n.ui directory:

    python3 -B -m unittest discover -s tests
