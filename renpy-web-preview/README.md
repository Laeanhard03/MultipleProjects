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

The workflow extracts the original RPA assets and removes the stale backup-only `game/archive/tl/` translation tree before compiling. The active `game/tl/` translations are preserved. This prevents old archived Chinese translation scripts from colliding with current scripts during Ren'Py's build-time project scan. The headless build runs inside Xvfb with Mesa software rendering.

## What the ZIP must contain

The converter looks for a directory named `game/` containing Ren'Py game data such as `.rpy`, `.rpyc`, or `.rpa` files. A standard Windows distribution often contains this alongside the Ren'Py engine and Windows launcher.

This is a best-effort conversion path. A Windows executable by itself is not enough. If the ZIP has no game data folder, or if the game relies on unsupported native extensions, a browser build may not be possible without the original project sources or additional changes.

## Public hosting with a Hugging Face Storage Bucket

The public Static Space `Laeanhardt/renpy-web-preview` cannot hold this build because the free Space limit is 1 GB. The Cloud Computer project already uses Hugging Face's S3-compatible Storage Bucket API successfully. For the game, use a **separate public bucket** named `game`; do not change the visibility of the Cloud Computer's private `workspace` bucket.

### Create the public bucket

1. Open [Hugging Face — New Bucket](https://huggingface.co/new-bucket).
2. Owner: `Laeanhardt`.
3. Bucket name: `game`.
4. Visibility: **Public**.
5. Create the bucket.

A public bucket makes every uploaded game file readable by anyone. Only publish the game if you have the right to redistribute it. Keep the separate `workspace` bucket private because it stores Cloud Computer files.

### Reuse the existing Hugging Face token — no new secret needed

The earlier Static Space publishing workflow already uses the repository secret `HF_TOKEN`. That is the same underlying Hugging Face fine-grained token used to generate the S3 credentials configured in the private Cloud Computer repository. The derived S3 credentials were live-tested against `Laeanhardt/game` for listing, writing, verifying, and deleting an object, confirming that this token's scope reaches the game bucket.

The Ren'Py workflow now uses that existing `HF_TOKEN` directly with Hugging Face's native Storage Bucket API (`hf buckets sync`). **Do not generate, rotate, copy, or add an `HF_S3_CREDENTIALS` secret to this repository.** The private Cloud Computer can continue using its existing S3 credential pair for `workspace` and `game`.

The native bucket sync uploads the contents of `site/` to the root of `Laeanhardt/game`, guesses browser MIME types from filenames, and can be rerun to synchronize changed files. It does not use the delete option, so it will not remove other bucket objects.

### Publish

- Pushes to `main` that modify the Ren'Py tools or workflow automatically build and publish to `Laeanhardt/game`.
- For a manual run, open [Actions → Deploy Ren'Py Web Preview](https://github.com/Laeanhard03/MultipleProjects/actions/workflows/renpy-web-preview.yml), tap **Run workflow**, keep the tested `renpy_version`, set `publish_to_hf_bucket` to **true**, leave `publish_to_pages` false, and start it.

Before upload, the workflow checks that the existing `HF_TOKEN` can read the bucket metadata and confirms that `game` is public. It then syncs the site and checks that the public player URL returns HTTP 200.

Expected bucket page:

`https://huggingface.co/buckets/Laeanhardt/game`

Expected player URL:

`https://huggingface.co/buckets/Laeanhardt/game/resolve/index.html`

### Free storage caveat

Hugging Face lists free-account public storage as **best-effort**, not a fixed guaranteed quota. It asks users to use more than the first few GB responsibly and notes that substantial storage may require a paid plan. This build is about 2.3 GB, so the upload is a reasonable test but acceptance and long-term availability are not guaranteed. See [Storage limits](https://huggingface.co/docs/hub/storage-limits) and [S3 compatibility](https://huggingface.co/docs/hub/storage-buckets-s3).

## Saving progress

The web build includes a browser-local save patch. It flushes Ren'Py's save directory from the WebAssembly filesystem into the browser's IndexedDB about every 10 seconds and when the page is backgrounded. It also asks the browser for persistent storage when that API is available.

Ren'Py's web menu includes **Export saves** and **Import saves**. Use Export saves periodically as a backup; Import saves can restore that backup in another browser. Browser-local saves normally stay with the same device and browser profile. Clearing Safari website data, using private browsing, or browser storage eviction can remove them. This is not yet automatic cross-device cloud sync.

After the preview is live, verify persistence by creating a manual save, closing/reloading the page, and confirming the save slot is still present. We will treat saving as unverified until that iPhone/Safari test passes.
## Output

When the `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID` repository secrets are configured, the workflow deploys the validated static build to Cloudflare Pages and prints the public `pages.dev` URL in the successful Actions run summary.

## Important

This repository is public. Only upload game files you own or have permission to store and publish. A successful Pages deployment makes the web build publicly accessible.

The web version is not a Windows emulator. It is a separate WebAssembly browser build of the Ren'Py game. Ren'Py documents support for recent desktop and mobile Safari browsers, with limitations such as no threading and no arbitrary socket networking.
