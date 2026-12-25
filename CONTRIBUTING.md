# Contributing

Bug reports from other PCs are the most useful contribution right now. Use the bug report form and include what the Setup page shows.

## Run from source

```bash
pip install -r requirements.txt -r requirements-dev.txt
python run.py
```

`build.bat` makes a Windows build in `dist\XStudio`.

## Before you open a pull request

```bash
ruff check .
python -m pytest
```

## Where things are

| File | Purpose |
|---|---|
| `xstudio/environment.py` | What is installed and what is missing |
| `xstudio/runner.py` | Runs xtool in WSL and streams its output |
| `xstudio/deploy.py` | Icon, bundle ID and the AltServer hand-off |
| `xstudio/hints.py` | Error messages and their explanations. A good first contribution |
| `xstudio/updater.py` | Finds, downloads and verifies updates |
| `xstudio/ui/` | Everything you see |

## Release

Raise `__version__` in `xstudio/__init__.py`, add a section to `CHANGELOG.md`, then push a tag such as `v0.4.0`. GitHub Actions tests, builds and publishes it.
