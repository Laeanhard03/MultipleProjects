# Ren'Py Web Preview

This folder contains the source ZIP staging area and CI helpers for converting a Ren'Py Windows game distribution or project ZIP into a browser build.

## Upload the game ZIP

Upload exactly one ZIP file to:

`renpy-web-preview/source/`

Keep the archive intact. Do not upload the Windows SDK itself unless it is all you have; a normal Windows game distribution ZIP is the intended input.

When a ZIP is pushed to this folder, the GitHub Actions workflow will:

1. Safely extract the archive.
2. Find the game's `game/` directory and prepare a clean Ren'Py project directory.
3. Download the selected Ren'Py SDK and matching Web Platform Support package.
4. Run Ren'Py's `launcher web_build` command.
5. Publish the generated browser files to GitHub Pages.

## Version compatibility

The initial workflow default is Ren'Py **8.6.2** (the current release when this scaffold was created). Packaged games often contain compiled `.rpyc` scripts; those may require the same Ren'Py release family used to package the game. After the archive is uploaded, inspect the included engine files and set the workflow's `renpy_version` input to a compatible version if needed.

The CLI interface and web platform support are version-specific. The workflow downloads both the SDK and web-support ZIP for the same version.

## What the ZIP must contain

The converter looks for a directory named `game/` containing Ren'Py game data such as `.rpy`, `.rpyc`, or `.rpa` files. A standard Windows distribution often contains this alongside the Ren'Py engine and Windows launcher.

This is a best-effort conversion path. A Windows executable by itself is not enough. If the ZIP has no game data folder, or if the game relies on unsupported native extensions, a browser build may not be possible without the original project sources or additional changes.

## One-time GitHub Pages setup

Before the first ZIP upload, open this repository's **Settings → Pages** and set **Build and deployment → Source** to **GitHub Actions**. The workflow uses the GitHub-provided token, so Pages must be enabled in the repository settings first.

## Output

The generated web build is published through GitHub Pages. The Pages URL appears in the successful deployment run under **Actions → Deploy Ren'Py Web Preview**.

GitHub Pages has a published-site size limit of 1 GB. A large game's web export may exceed this; if it does, the build will need a different static host/object-storage target rather than trying to put the game binaries into Git.

## Important

This repository is public. Only upload game files you own or have permission to store and publish. A successful Pages deployment makes the web build publicly accessible.

The web version is not a Windows emulator. It is a separate WebAssembly browser build of the Ren'Py game. Ren'Py documents support for recent desktop and mobile Safari browsers, with limitations such as no threading and no arbitrary socket networking.
