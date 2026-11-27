#!/usr/bin/env python3
"""Patch a Ren'Py web build so browser save files are flushed to IndexedDB.

Ren'Py's web runtime stores ~/.renpy under /home/web_user/.renpy. Emscripten's
IDBFS needs FS.syncfs(false) to flush writes from the in-memory filesystem to
IndexedDB. This adds periodic and page-background flushes without changing
Ren'Py's save format.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

SAVE_DIR = "/home/web_user/.renpy"
MARKER = "renpy-idbfs-autosync"

INJECTED = r"""
<!-- renpy-idbfs-autosync: keep Ren'Py browser saves in IndexedDB -->
<script id="renpy-idbfs-autosync">
(function () {
    "use strict";

    var saveDir = "/home/web_user/.renpy";
    var waitStartedAt = 0;
    var started = false;
    var syncing = false;
    var timer = null;

    function flush(reason) {
        if (!started || syncing || typeof FS === "undefined" ||
                typeof FS.syncfs !== "function") {
            return;
        }

        syncing = true;
        try {
            FS.syncfs(false, function (error) {
                syncing = false;
                if (error) {
                    console.warn("[Ren'Py saves] IndexedDB sync failed (" +
                        reason + "):", error);
                }
            });
        } catch (error) {
            syncing = false;
            console.warn("[Ren'Py saves] IndexedDB sync threw (" +
                reason + "):", error);
        }
    }

    function startPersistence() {
        if (started || typeof Module === "undefined" || !Module.calledRun ||
                typeof FS === "undefined" ||
                typeof FS.syncfs !== "function" ||
                typeof IDBFS === "undefined") {
            return;
        }

        try {
            if (!FS.analyzePath(saveDir).exists) {
                return;
            }
        } catch (_) {
            return;
        }

        if (!waitStartedAt) {
            waitStartedAt = Date.now();
        }

        // Give Ren'Py's initial IndexedDB restore time to finish before the
        // first flush, so an early write cannot race the restore operation.
        if (Date.now() - waitStartedAt < 5000) {
            return;
        }

        started = true;
        window.clearInterval(timer);

        // Save changes even when the player forgets to close the game cleanly.
        flush("startup");
        window.setInterval(function () {
            if (!document.hidden) {
                flush("periodic");
            }
        }, 10000);

        // iOS Safari often suspends a tab as soon as it moves to the
        // background. Flush as soon as the page becomes hidden.
        document.addEventListener("visibilitychange", function () {
            if (document.hidden) {
                flush("background");
            }
        });

        window.addEventListener("pagehide", function () {
            flush("pagehide");
        });

        // Ask the browser to keep this origin's storage when supported.
        if (navigator.storage && navigator.storage.persist) {
            navigator.storage.persist().catch(function (error) {
                console.info("[Ren'Py saves] Persistent-storage request " +
                    "was not granted:", error);
            });
        }

        console.info("[Ren'Py saves] Automatic IndexedDB flushing enabled.");
    }

    timer = window.setInterval(startPersistence, 1000);
    startPersistence();
})();
</script>
"""


def find_runtime_files(root: Path) -> list[Path]:
    return [
        path for path in root.rglob("*")
        if path.is_file() and path.suffix.lower() in {".html", ".js"}
    ]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--web-root", type=Path, required=True)
    args = parser.parse_args()

    root = args.web_root.resolve()
    if not root.is_dir():
        parser.error(f"web root does not exist: {root}")

    index = root / "index.html"
    if not index.is_file():
        candidates = list(root.rglob("index.html"))
        if len(candidates) != 1:
            raise SystemExit(
                f"Expected one index.html under {root}; found {len(candidates)}."
            )
        index = candidates[0]

    html = index.read_text(encoding="utf-8")
    if MARKER in html:
        print(f"Already patched: {index}")
        return 0

    # Verify that this is the expected Ren'Py web save layout before changing
    # anything. If a future SDK moves saves, fail safely rather than guessing.
    runtime_text = []
    for path in find_runtime_files(root):
        try:
            runtime_text.append(path.read_text(encoding="utf-8", errors="ignore"))
        except OSError:
            continue
    joined = "\n".join(runtime_text)
    if "IDBFS" not in joined or SAVE_DIR not in joined:
        raise SystemExit(
            "Could not verify Ren'Py's IDBFS save mount at "
            f"{SAVE_DIR}; refusing to claim automatic browser saving."
        )

    closing_body = html.lower().rfind("</body>")
    if closing_body < 0:
        raise SystemExit(f"No closing </body> tag found in {index}.")

    patched = html[:closing_body] + INJECTED + "\n" + html[closing_body:]
    index.write_text(patched, encoding="utf-8")
    print(f"Enabled periodic IndexedDB save flushing in: {index}")
    print("Save directory verified:", SAVE_DIR)
    return 0


if __name__ == "__main__":
    sys.exit(main())
