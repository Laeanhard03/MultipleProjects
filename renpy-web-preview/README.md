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

## Public hosting with Cloudflare Pages Free (no R2)

We are using Cloudflare Pages as the static host, not Cloudflare R2. Pages is available on Cloudflare's Free plan without adding a payment method. The project will be named `renpy-web-preview-laeanhardt` and the resulting URL will be:

`https://renpy-web-preview-laeanhardt.pages.dev`

Cloudflare Pages Free has a maximum of 20,000 files and a maximum individual asset size of 25 MiB. It does not document a total site-size limit on its Pages limits page. To fit the per-file restriction, the workflow safely extracts the game's RPA-3.0 archive using `rpx-kit`, then creates/preserves Ren'Py progressive-download rules so large images, music, and voice files are separate on-demand assets rather than bundled into one large `game.zip`. Before deployment, the workflow checks that all files are within 25 MiB and the site has no more than 20,000 files.

### Connect GitHub Actions to Cloudflare Pages

1. In Cloudflare, open **Workers & Pages** and create a Free API token from [API Tokens](https://dash.cloudflare.com/profile/api-tokens).
2. Choose **Create Custom Token**. Give it **Account → Cloudflare Pages → Edit** permission. Do not add R2 or billing permissions.
3. Find your Cloudflare **Account ID** in the dashboard's account overview.
4. In GitHub repository **Settings → Secrets and variables → Actions**, add:
   - `CLOUDFLARE_API_TOKEN` — the API token.
   - `CLOUDFLARE_ACCOUNT_ID` — your account ID.
5. Run **Actions → Deploy Ren'Py Web Preview → Run workflow**. The workflow creates the Pages project if it does not exist, then deploys the `site/` folder using Wrangler.

Do not paste the API token in chat. The deployment is public, so only publish game files you have the right to redistribute.

Official guides: [Cloudflare Pages limits](https://developers.cloudflare.com/pages/platform/limits/) · [Wrangler direct uploads in CI](https://developers.cloudflare.com/pages/how-to/use-direct-upload-with-continuous-integration/) · [Wrangler Pages commands](https://developers.cloudflare.com/workers/wrangler/commands/pages/).

## Saving progress

The web build includes a browser-local save patch. It flushes Ren'Py's save directory from the WebAssembly filesystem into the browser's IndexedDB about every 10 seconds and when the page is backgrounded. It also asks the browser for persistent storage when that API is available.

Ren'Py's web menu includes **Export saves** and **Import saves**. Use Export saves periodically as a backup; Import saves can restore that backup in another browser. Browser-local saves normally stay with the same device and browser profile. Clearing Safari website data, using private browsing, or browser storage eviction can remove them. This is not yet automatic cross-device cloud sync.

After the preview is live, verify persistence by creating a manual save, closing/reloading the page, and confirming the save slot is still present. We will treat saving as unverified until that iPhone/Safari test passes.
## Output

When the `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID` repository secrets are configured, the workflow deploys the validated static build to Cloudflare Pages and prints the public `pages.dev` URL in the successful Actions run summary.

## Important

This repository is public. Only upload game files you own or have permission to store and publish. A successful Pages deployment makes the web build publicly accessible.

The web version is not a Windows emulator. It is a separate WebAssembly browser build of the Ren'Py game. Ren'Py documents support for recent desktop and mobile Safari browsers, with limitations such as no threading and no arbitrary socket networking.
