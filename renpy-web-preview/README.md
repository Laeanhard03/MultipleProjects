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

## Temporary public hosting with Cloudflare R2

The current browser build is about 2.3 GB, so it is too large for GitHub Pages. The workflow can publish it to a dedicated Cloudflare R2 bucket instead. The bucket must be explicitly public for the temporary preview; anyone with the preview URL can access the game files.

1. In Cloudflare, create an R2 bucket named `renpy-web-preview` (Standard storage).
2. Create an R2 API token with **Object Read & Write** access scoped only to that bucket. Copy its Access Key ID and Secret Access Key.
3. In the bucket settings, enable its public `r2.dev` development URL. Copy the assigned public base URL.
4. In GitHub repository **Settings → Secrets and variables → Actions → New repository secret**, add:
   - `CF_R2_ACCOUNT_ID` — Cloudflare account ID.
   - `CF_R2_BUCKET` — bucket name (`renpy-web-preview`).
   - `CF_R2_ACCESS_KEY_ID` — R2 token Access Key ID.
   - `CF_R2_SECRET_ACCESS_KEY` — R2 token Secret Access Key.
5. Under the repository **Variables** tab, add `CF_R2_PUBLIC_URL` with the public `r2.dev` base URL (do not append `/index.html`).
6. Run **Actions → Deploy Ren'Py Web Preview → Run workflow**. The workflow will build, patch browser save persistence, upload the files using multipart transfer, and print the public `/index.html` URL in the run summary.

Do not put R2 credentials in chat, source files, or ordinary repository variables. Keep the R2 token restricted to this one bucket. This workflow uses the S3-compatible multipart API because the main `game.zip` object is over 2 GB.

Cloudflare R2 currently includes 10 GB-month of Standard storage and free internet egress each month. The 2.3 GB build fits within the storage allowance if the account's other R2 usage does not consume it; request charges and usage beyond the free tier may still apply. The `r2.dev` URL is intended for development/testing and is rate-limited, so this is a temporary preview target rather than a permanent production host: [R2 pricing](https://developers.cloudflare.com/r2/pricing/) · [Public buckets](https://developers.cloudflare.com/r2/buckets/public-buckets/) · [Upload limits](https://developers.cloudflare.com/r2/platform/limits/).

## Saving progress

The web build includes a browser-local save patch. It flushes Ren'Py's save directory from the WebAssembly filesystem into the browser's IndexedDB about every 10 seconds and when the page is backgrounded. It also asks the browser for persistent storage when that API is available.

Ren'Py's web menu includes **Export saves** and **Import saves**. Use Export saves periodically as a backup; Import saves can restore that backup in another browser. Browser-local saves normally stay with the same device and browser profile. Clearing Safari website data, using private browsing, or browser storage eviction can remove them. This is not yet automatic cross-device cloud sync.

After the preview is live, verify persistence by creating a manual save, closing/reloading the page, and confirming the save slot is still present. We will treat saving as unverified until that iPhone/Safari test passes.
## One-time GitHub Pages setup

Before the first ZIP upload, open this repository's **Settings → Pages** and set **Build and deployment → Source** to **GitHub Actions**. The workflow uses the GitHub-provided token, so Pages must be enabled in the repository settings first.

## Output

The generated web build is published through GitHub Pages. The Pages URL appears in the successful deployment run under **Actions → Deploy Ren'Py Web Preview**.

GitHub Pages has a published-site size limit of 1 GB. A large game's web export may exceed this; if it does, the build will need a different static host/object-storage target rather than trying to put the game binaries into Git.

## Important

This repository is public. Only upload game files you own or have permission to store and publish. A successful Pages deployment makes the web build publicly accessible.

The web version is not a Windows emulator. It is a separate WebAssembly browser build of the Ren'Py game. Ren'Py documents support for recent desktop and mobile Safari browsers, with limitations such as no threading and no arbitrary socket networking.
