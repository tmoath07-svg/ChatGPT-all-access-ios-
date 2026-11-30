# NOTHING Release-based conversion

## Upload files using GitHub Releases (iPad-friendly)

1. Open the repository's **Releases** page.
2. Create a release (or edit an existing draft/release).
3. Attach the input file under **Attach binaries** and publish/save the release.
4. Copy the release tag, for example `v1.0`.
5. Open **Actions → NOTHING File Converter → Run workflow**.
6. Enter the exact release tag and exact asset filename, including extension.
7. Start the workflow. When it succeeds, download the `nothing-converted-output` artifact from that run.

## Limits and behavior

- This workflow downloads an asset from the selected GitHub Release. It does not commit the input file into the repository.
- The workflow currently limits the selected input to 25 MB.
- `.dds -> .otd` is disabled because the existing builder invokes a Windows executable (`ragebuilder.exe`) and this runner uses Ubuntu.
- The workflow runs the existing Python conversion logic. Some formats are pass-through copies with a changed extension, while RSC7 files receive the byte patch implemented by that code. A successful run does not prove full PS4 conversion or in-game compatibility.
