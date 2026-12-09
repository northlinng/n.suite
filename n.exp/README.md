# n.exp 1.0 (Build 10)

English release notes: [CHANGELOG.en.md](CHANGELOG.en.md).

A terminal file manager included in [n.suite](../README.md).

Browse directories, copy, move and rename files, use a trash folder, manage archives and inspect permissions. It works in a regular SSH session and on mobile SSH clients such as Termius: rows and keyboard hints are touch-friendly, and long names wrap.

## Requirements

- Python 3.10 or newer; no external Python packages.
- Editing files (E in the More menu) requires a text editor: nano, vim, vi or the editor set in EDITOR. The installer can install nano when run with -y.

## Installation

    sudo nsuite install exp

From the application directory, run sudo bash install.sh. The -y option installs nano without prompting. See [docs/INSTALL.md](../docs/INSTALL.md).

## Usage

    nexp              # Current directory
    nexp /var/www     # Open a directory
    sudo nexp /etc    # Open system directories as administrator
    nexp --version    # Show version
    nexp --selftest   # Run self-test

## Features

- Browse directories, sort and filter entries, and show hidden files.
- Copy, move and rename files; create directories and files; select multiple entries.
- Move files to the trash and restore them; permanently delete with confirmation.
- Inspect directory size, owner and permissions.
- Change permissions using presets for a file or an entire directory.
- Create and extract ZIP and TAR.GZ archives.
- Edit text files in an external editor.
- Touch-friendly operation: tap to select, tap again to open, and use the on-screen action hints.

## Controls

| Action | Key or touch |
|---|---|
| Select a row | Arrow keys or tap |
| Open a directory or file | Enter, double-tap or Right Arrow |
| Go up one level | .. row, Left Arrow or Backspace |
| Copy, cut, paste | C, X, V (paste into the current directory) |
| Select multiple entries | M or Space |
| Move to trash | D |
| Rename | R |
| Create file or directory | N |
| Properties | I |
| More menu | O |
| Filter entries | / |
| Help | ? |
| Exit | Esc or Q |

The More menu (O) includes path navigation, external editing, archive creation and extraction, permission changes, sorting, hidden-file visibility, trash management and permanent deletion.

## Configuration and paths

n.exp does not use a configuration file.

- Trash: ~/.local/share/n-exp/trash. Override with NEXP_TRASH.
- Editor: set EDITOR to the preferred text editor.
- Set NUI_ASCII=1 to use text labels such as [D] and [L] instead of icon glyphs.

## Security

See the suite-wide [security model](../docs/SECURITY.md). n.exp-specific safeguards:

- Deleted files are moved to the trash first. Permanent deletion always requires confirmation.
- Critical system directories (including /, /etc, /usr, /var, /home and /root) cannot be deleted, renamed or moved.
- Copy operations do not overwrite existing files; a suffix is added when a name already exists.
- Archive extraction rejects paths that escape the target directory and rejects device files.
- Manage per-user permissions in n.stk under Permissions. If n.stk is installed, open it from the Permissions menu; otherwise run sudo nsuite install stk.

## Troubleshooting

| Symptom | What to check |
|---|---|
| Permission denied | Run sudo nexp PATH |
| Editor does not open | Install nano or set EDITOR |
| Icons render incorrectly | Set NUI_ASCII=1 |
| Verify installation | Run nexp --selftest |

Run tests with python3 -m unittest discover -s tests.

Architecture: [../docs/ARCHITECTURE.md](../docs/ARCHITECTURE.md). Suite overview: [../README.md](../README.md).
