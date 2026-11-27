# Ren'Py Web Preview

This folder contains the source ZIP staging area and CI helpers for converting a Ren'Py Windows game distribution or project ZIP into a browser build.

## Upload the game ZIP

The game archive is about 2 GB, so do **not** try to add it as a normal repository file. Use one of these intake methods instead.

### Option A — GitHub Release asset

Use this when the ZIP is strictly smaller than 2 GiB.

1. Open the repository's **Releases** page and create a new release.
2. Attach the ZIP as the release's only `.zip` asset.
3. Publish the release.

The workflow starts automatically when the release is published and downloads that attached ZIP. GitHub permits release assets smaller than 2 GiB, with no total release-size cap: [GitHub release limits](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases).

### Option B — Google Drive

Use this if the archive is 2 GiB or larger, or GitHub rejects the release upload.

1. Upload the ZIP to Google Drive.
2. Set General access to **Anyone with the link — Viewer**.
3. In this repository, open **Settings → Secrets and variables → Actions → New repository secret**.
4. Create a secret named `RENPY_ARCHIVE_URL` and paste the Drive share URL as its value.
5. Open **Actions → Deploy Ren'Py Web Preview → Run workflow**. Leave the archive field out (the workflow reads the masked repository secret) and select the Ren'Py version.

The workflow uses `gdown` to handle Drive's large-file confirmation page. The share link must be accessible without signing in. Keeping it in an Actions secret prevents the URL itself from being echoed into public job logs.

### Option C — normal repository upload

Only use `renpy-web-preview/source/` for smaller ZIPs that GitHub can accept as normal Git files.

Keep the archive intact. Do not extract or modify it first.

## Version compatibility

The initial workflow default is Ren'Py **8.6.2** (the current release when this scaffold was created). Packaged games often contain compiled `.rpyc` scripts; those may require the same Ren'Py release family used to package the game. After the archive is uploaded, inspect the included engine files and set the workflow's `renpy_version` input to a compatible version if needed.

The CLI interface and web platform support are version-specific. The workflow downloads both the SDK and web-support ZIP for the same version.

## What the ZIP must contain

The converter looks for a directory named `game/` containing Ren'Py game data such as `.rpy`, `.rpyc`, or `.rpa` files. A standard Windows distribution often contains this alongside the Ren'Py engine and Windows launcher.

This is a best-effort conversion path. A Windows executable by itself is not enough. If the ZIP has no game data folder, or if the game relies on unsupported native extensions, a browser build may not be possible without the original project sources or additional changes.

## Public hosting with Hugging Face Static Spaces

The generated browser build is about 2.3 GB, so GitHub Pages is too small for this game. The preview is configured to publish to the public Hugging Face Static Space [Laeanhardt/renpy-web-preview](https://huggingface.co/spaces/Laeanhardt/renpy-web-preview).

1. Create a public Space using the **Static** SDK.
2. Create a Hugging Face access token with **Write** permission.
3. Add the token as the GitHub repository Actions secret named `HF_TOKEN`.
4. Run **Actions → Deploy Ren'Py Web Preview → Run workflow**. The workflow rebuilds the browser version, applies the browser save-persistence patch, writes the required `sdk: static` README metadata, and uploads the complete `site/` folder to the Space.

The workflow uses the official Hugging Face Hub Python client with Xet support. Large uploads are chunked and can resume when the same upload is rerun. The Space must be public for the preview URL to be publicly playable.

Hugging Face Static Spaces are free and do not require paid compute. However, free public storage is best-effort, not a guaranteed 2.3 GB quota. The current build may be accepted, but Hugging Face may limit or reject a large public repository. The workflow will report upload errors if that happens. See [Static HTML Spaces](https://huggingface.co/docs/hub/spaces-sdks-static), [Storage limits](https://huggingface.co/docs/hub/main/en/storage-limits), and [Upload files to the Hub](https://huggingface.co/docs/huggingface_hub/guides/upload).

## Saving progress

The web build includes a browser-local save patch. It flushes Ren'Py's save directory from the WebAssembly filesystem into the browser's IndexedDB about every 10 seconds and when the page is backgrounded. It also asks the browser for persistent storage when that API is available.

Ren'Py's web menu includes **Export saves** and **Import saves**. Use Export saves periodically as a backup; Import saves can restore that backup in another browser. Browser-local saves normally stay with the same device and browser profile. Clearing Safari website data, using private browsing, or browser storage eviction can remove them. This is not yet automatic cross-device cloud sync.

After the preview is live, verify persistence by creating a manual save, closing/reloading the page, and confirming the save slot is still present. We will treat saving as unverified until that iPhone/Safari test passes.
## GitHub Pages fallback

GitHub Pages is only an option when the complete generated site is under 1 GB and `publish_to_pages` is explicitly enabled. The current build is about 2.3 GB, so do not enable Pages for this game; use Cloudflare R2 instead.

## Output

When the `HF_TOKEN` repository secret is configured and the public Space is writable, the workflow uploads the generated site and prints both the Hugging Face Space page and its direct player URL in the successful Actions run summary. The upload can take time because the game build is about 2.3 GB.

## Important

This repository is public. Only upload game files you own or have permission to store and publish. A successful Pages deployment makes the web build publicly accessible.

The web version is not a Windows emulator. It is a separate WebAssembly browser build of the Ren'Py game. Ren'Py documents support for recent desktop and mobile Safari browsers, with limitations such as no threading and no arbitrary socket networking.
