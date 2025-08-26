# SCiPNET Releases via GitHub Actions

This repo is configured to build downloadable binaries on every tagged push.

## How to publish a release

1. Commit and push your changes to `main`.
2. Create a tag and push it, e.g. `v0.1.0`.
   - git tag v0.1.0
   - git push origin v0.1.0
3. GitHub Actions will build:
   - Windows: `SCiPNET.exe`
   - Linux: `SCiPNET`
4. Download artifacts from the Actions run, or draft a GitHub Release and attach them.

## Local build commands (reference)

Linux:
```
python3 -m PyInstaller -F -w -n SCiPNET foundation_terminal/foundation_terminal/__main__.py \
  --add-data "foundation_terminal/foundation_terminal/data/dialogue.json:foundation_terminal/foundation_terminal/data" \
  --add-data "assets:assets"
```

Windows (PowerShell):
```
py -3 -m PyInstaller -F -w -n SCiPNET launch.py \
  --add-data "foundation_terminal\\foundation_terminal\\data\\dialogue.json;foundation_terminal\\foundation_terminal\\data" \
  --add-data "assets;assets"
```

Tip: If single-file fails on some systems, rebuild without `-F` and zip the `dist/SCiPNET/` folder.
