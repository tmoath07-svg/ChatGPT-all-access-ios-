# NOTHING GitHub conversion runner

## Upload and run from iPad

1. Upload one supported input file into this folder: `NOTHINGconverter/input/`.
2. Open the repository's **Actions** tab.
3. Select **NOTHING File Converter**.
4. Tap **Run workflow**.
5. Enter the exact file name, including its extension, then start the workflow.
6. When the run finishes, open its **Artifacts** section and download `nothing-converted-output`.

## Current limitations

- GitHub's browser upload flow is limited to 25 MB per file for this setup.
- `.dds -> .otd` is deliberately disabled because it executes the bundled Windows `ragebuilder.exe`; this hosted Linux workflow does not run it.
- This workflow calls the current NOTHING Python engine. Some formats are pass-through copies with a changed extension, and RSC7 files receive the byte patch implemented by the current code. A successful Actions run is not proof that the output is a complete PS4 conversion or works in-game.
- Do not upload game files or mods you do not have permission to share. Uploaded inputs committed to the repository remain in its history until separately removed.
