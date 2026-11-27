#!/usr/bin/env python3
"""Publish a Ren'Py web build to a public Hugging Face Storage Bucket.

The large site lives in a public bucket. A tiny index.html launcher is then
published to the existing Static Space so the game and IndexedDB save store
remain on a stable hf.space origin.
"""
from __future__ import annotations

import argparse
import mimetypes
import os
import re
import shutil
import sys
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import quote

import boto3
from boto3.s3.transfer import TransferConfig
from botocore.config import Config
from huggingface_hub import HfApi

DEFAULT_NAMESPACE = "Laeanhardt"
DEFAULT_BUCKET = "renpy-web-preview-assets"
DEFAULT_SPACE = "Laeanhardt/renpy-web-preview"
SPACE_ORIGIN = "https://laeanhardt-renpy-web-preview.hf.space"


def credentials_from_env() -> tuple[str, str]:
    raw = os.environ.get("HF_S3_CREDENTIALS", "").strip()
    if not raw:
        raise SystemExit("HF_S3_CREDENTIALS is missing.")

    normalized = raw.replace("\\r\\n", "\n").replace("\\n", "\n").replace("\r\n", "\n").replace("\r", "\n")
    access_match = re.search(
        r"(?im)^[ \t]*aws_access_key_id[ \t]*=[ \t]*(?:\n[ \t]*)?(\S+)",
        normalized,
    )
    secret_match = re.search(
        r"(?im)^[ \t]*aws_secret_access_key[ \t]*=[ \t]*(?:\n[ \t]*)?(\S+)",
        normalized,
    )
    if access_match and secret_match:
        access_key_id = access_match.group(1)
        secret_access_key = secret_match.group(1)
    elif not access_match and not secret_match:
        values = normalized.split()
        if len(values) != 2 or not values[0].startswith("HFAK"):
            raise SystemExit(
                "HF_S3_CREDENTIALS must contain an HFAK access key and secret key "
                "on two lines (or AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY labels)."
            )
        access_key_id, secret_access_key = values
    else:
        raise SystemExit(
            "HF_S3_CREDENTIALS format is incomplete; provide both access and secret keys."
        )

    if not access_key_id.startswith("HFAK") or len(access_key_id) < 8 or len(secret_access_key) < 8:
        raise SystemExit("HF_S3_CREDENTIALS does not look like a Hugging Face S3 credential pair.")
    return access_key_id, secret_access_key


def prepare_index(index_path: Path, namespace: str, bucket: str) -> str:
    html = index_path.read_text(encoding="utf-8")
    base_url = (
        f"https://huggingface.co/buckets/{namespace}/{bucket}/resolve/"
    )
    base_tag = f'<base href="{base_url}">'
    existing_base = re.search(r"(?is)<base\b[^>]*>", html)
    if existing_base:
        html = html[:existing_base.start()] + base_tag + html[existing_base.end():]
    else:
        head = re.search(r"(?is)<head\b[^>]*>", html)
        if not head:
            raise SystemExit("Ren'Py index.html has no <head> tag; cannot configure bucket asset URLs.")
        html = html[:head.end()] + "\n    " + base_tag + html[head.end():]

    index_path.write_text(html, encoding="utf-8")
    return base_url


def check_public_cors(url: str) -> None:
    request = urllib.request.Request(
        url,
        headers={
            "Origin": SPACE_ORIGIN,
            "Range": "bytes=0-0",
            "User-Agent": "renpy-hf-bucket-publisher/1.0",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            status = response.status
            allow_origin = response.headers.get("Access-Control-Allow-Origin", "")
            content_type = response.headers.get("Content-Type", "")
    except urllib.error.HTTPError as exc:
        raise SystemExit(
            f"Uploaded bucket index is not publicly readable (HTTP {exc.code}). "
            "Check that the dedicated game bucket is set to Public."
        ) from exc
    except Exception as exc:
        raise SystemExit(
            "Could not verify the bucket's public URL after upload. "
            "The files may be uploaded, but the launcher was not published."
        ) from exc

    if status not in (200, 206):
        raise SystemExit(f"Unexpected public bucket response status: {status}.")
    if allow_origin not in ("*", SPACE_ORIGIN):
        raise SystemExit(
            "The public bucket responded, but did not grant browser CORS access to the "
            "Ren'Py Space origin. Refusing to publish a launcher that may not load assets."
        )
    if "html" not in content_type.lower():
        raise SystemExit(
            "The bucket index URL did not return HTML. Check the uploaded index.html Content-Type."
        )
    print("Public bucket read and CORS check passed for the Static Space origin.")


def publish_bucket(root: Path, namespace: str, bucket: str) -> str:
    if bucket.lower() == "workspace":
        raise SystemExit(
            "Refusing to publish into the private cloud-computer workspace bucket. "
            "Use a dedicated public game bucket."
        )
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,62}", bucket):
        raise SystemExit("HF_S3_BUCKET must be a simple bucket name.")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", namespace):
        raise SystemExit("HF_S3_NAMESPACE must be a valid Hugging Face namespace.")

    index_path = root / "index.html"
    if not index_path.is_file():
        raise SystemExit(f"index.html is missing from {root}.")

    base_url = prepare_index(index_path, namespace, bucket)
    access_key_id, secret_access_key = credentials_from_env()

    client = boto3.client(
        "s3",
        endpoint_url=f"https://{namespace}.s3.hf.co",
        region_name="us-east-1",
        aws_access_key_id=access_key_id,
        aws_secret_access_key=secret_access_key,
        config=Config(
            s3={"addressing_style": "path"},
            request_checksum_calculation="when_required",
            response_checksum_validation="when_required",
        ),
    )
    transfer = TransferConfig(
        multipart_threshold=256 * 1024 * 1024,
        multipart_chunksize=256 * 1024 * 1024,
        max_concurrency=2,
        use_threads=True,
    )

    files = sorted(path for path in root.rglob("*") if path.is_file())
    symlinks = [path for path in root.rglob("*") if path.is_symlink()]
    if symlinks:
        raise SystemExit(
            "Refusing to upload symlinks: "
            + ", ".join(str(path.relative_to(root)) for path in symlinks[:10])
        )
    print(f"Uploading {len(files)} files ({sum(p.stat().st_size for p in files):,} bytes) "
          f"to Hugging Face bucket {namespace}/{bucket}.")

    for index, path in enumerate(files, start=1):
        key = path.relative_to(root).as_posix()
        if key.startswith("/") or ".." in Path(key).parts or "\\" in key:
            raise SystemExit(f"Unsafe object key: {key!r}")
        content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        print(f"[{index}/{len(files)}] {key} ({path.stat().st_size:,} bytes)")
        client.upload_file(
            str(path),
            bucket,
            key,
            ExtraArgs={"ContentType": content_type},
            Config=transfer,
        )
        metadata = client.head_object(Bucket=bucket, Key=key)
        if int(metadata.get("ContentLength", -1)) != path.stat().st_size:
            raise SystemExit(f"Upload size verification failed for {key}.")
    print("All bucket objects passed their S3 size checks.")

    index_url = base_url + "index.html"
    check_public_cors(index_url)
    return index_url


def publish_space_launcher(
    root: Path,
    token: str,
    space_repo: str,
    namespace: str,
    bucket: str,
) -> None:
    launcher = root.parent / "renpy-space-launcher"
    if launcher.exists():
        shutil.rmtree(launcher)
    launcher.mkdir(parents=True)

    shutil.copy2(root / "index.html", launcher / "index.html")
    (launcher / "README.md").write_text(
        "---\n"
        "title: Ren'Py Web Preview\n"
        "emoji: 🎮\n"
        "colorFrom: yellow\n"
        "colorTo: red\n"
        "sdk: static\n"
        "app_file: index.html\n"
        "pinned: false\n"
        "---\n\n"
        "This lightweight player shell loads its game assets from the public "
        f"Hugging Face Storage Bucket {namespace}/{bucket}. "
        "The full game is not stored in this Space.\n",
        encoding="utf-8",
    )

    api = HfApi(token=token)
    api.repo_info(repo_id=space_repo, repo_type="space")
    api.upload_folder(
        repo_id=space_repo,
        repo_type="space",
        folder_path=str(launcher),
        commit_message="Publish lightweight Ren'Py player shell",
    )
    print(f"Published lightweight player shell to Space {space_repo}.")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--web-root", type=Path, required=True)
    parser.add_argument("--namespace", default=os.environ.get("HF_S3_NAMESPACE", DEFAULT_NAMESPACE))
    parser.add_argument("--bucket", default=os.environ.get("HF_S3_BUCKET", DEFAULT_BUCKET))
    parser.add_argument("--space-repo", default=os.environ.get("HF_SPACE_REPO", DEFAULT_SPACE))
    args = parser.parse_args()

    root = args.web_root.resolve()
    if not root.is_dir():
        raise SystemExit(f"Web root does not exist: {root}")
    token = os.environ.get("HF_TOKEN", "").strip()
    if not token:
        raise SystemExit("HF_TOKEN is missing; cannot publish the lightweight Space player shell.")

    index_url = publish_bucket(root, args.namespace, args.bucket)
    publish_space_launcher(root, token, args.space_repo, args.namespace, args.bucket)

    print("Player URL:", SPACE_ORIGIN + "/")
    print("Bucket index URL:", index_url)
    return 0


if __name__ == "__main__":
    sys.exit(main())
