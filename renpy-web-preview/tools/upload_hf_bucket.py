#!/usr/bin/env python3
"""Upload a Ren'Py browser build to a dedicated public Hugging Face Storage Bucket.

The private Cloud Computer bucket is deliberately not used by this publisher.
"""
from __future__ import annotations

import argparse
import mimetypes
import os
import re
import sys
from pathlib import Path

import boto3
from botocore.config import Config
from boto3.s3.transfer import TransferConfig


NAMESPACE = os.environ.get("HF_S3_NAMESPACE", "Laeanhardt").strip()
BUCKET = os.environ.get("HF_S3_BUCKET", "renpy-web-preview").strip()
CHUNK_SIZE = 256 * 1024 * 1024


def parse_credentials(raw: str) -> tuple[str, str]:
    normalized = raw.replace("\\r\\n", "\n").replace("\\n", "\n").strip()
    access_match = re.search(
        r"(?im)^[ \t]*aws_access_key_id[ \t]*=[ \t]*(?:\r?\n[ \t]*)?(\S+)",
        normalized,
    )
    secret_match = re.search(
        r"(?im)^[ \t]*aws_secret_access_key[ \t]*=[ \t]*(?:\r?\n[ \t]*)?(\S+)",
        normalized,
    )
    if access_match and secret_match:
        access_key, secret_key = access_match.group(1), secret_match.group(1)
    else:
        lines = [line.strip() for line in normalized.splitlines() if line.strip()]
        if len(lines) == 2:
            access_key, secret_key = lines
        else:
            tokens = normalized.split()
            if len(tokens) == 2 and tokens[0].startswith("HFAK"):
                access_key, secret_key = tokens
            else:
                raise SystemExit(
                    "HF_S3_CREDENTIALS must contain two values: HFAK access key first, "
                    "secret access key second (two lines), or AWS-labelled key/value lines."
                )
    if not access_key.startswith("HFAK") or len(access_key) < 8 or len(secret_key) < 8:
        raise SystemExit("HF_S3_CREDENTIALS does not look like a valid Hugging Face S3 credential pair.")
    return access_key, secret_key


def content_type(path: Path) -> str:
    known = {
        ".wasm": "application/wasm",
        ".data": "application/octet-stream",
        ".zip": "application/zip",
        ".js": "text/javascript",
        ".mjs": "text/javascript",
        ".html": "text/html; charset=utf-8",
        ".css": "text/css; charset=utf-8",
        ".json": "application/json",
        ".webmanifest": "application/manifest+json",
    }
    return known.get(path.suffix.lower()) or mimetypes.guess_type(path.name)[0] or "application/octet-stream"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--web-root", type=Path, required=True)
    args = parser.parse_args()

    root = args.web_root.resolve(strict=True)
    if not root.is_dir() or root.is_symlink():
        raise SystemExit(f"Web root is not a safe directory: {root}")
    if not (root / "index.html").is_file():
        raise SystemExit("index.html is missing; refusing to upload an incomplete web build.")
    if not NAMESPACE or not BUCKET or "/" in BUCKET:
        raise SystemExit("HF_S3_NAMESPACE or HF_S3_BUCKET is invalid.")

    credentials_raw = os.environ.get("HF_S3_CREDENTIALS", "")
    if not credentials_raw.strip():
        raise SystemExit("Missing GitHub Actions secret HF_S3_CREDENTIALS.")
    access_key, secret_key = parse_credentials(credentials_raw)

    files: list[Path] = []
    total_bytes = 0
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise SystemExit(f"Symbolic links are not allowed in the web output: {path.relative_to(root)}")
        if path.is_file():
            files.append(path)
            total_bytes += path.stat().st_size
    if not files:
        raise SystemExit("The web output directory is empty.")

    print(f"Target bucket: {NAMESPACE}/{BUCKET}")
    print(f"Objects to upload: {len(files):,}; total size: {total_bytes:,} bytes")
    print("Using the Hugging Face namespace S3 endpoint; credentials are not printed.")

    client = boto3.client(
        "s3",
        endpoint_url=f"https://{NAMESPACE}.s3.hf.co",
        region_name="us-east-1",
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        config=Config(
            s3={"addressing_style": "path"},
            request_checksum_calculation="when_required",
            response_checksum_validation="when_required",
            retries={"max_attempts": 8, "mode": "standard"},
        ),
    )
    transfer = TransferConfig(
        multipart_threshold=CHUNK_SIZE,
        multipart_chunksize=CHUNK_SIZE,
        max_concurrency=2,
        use_threads=True,
    )

    # A V2 listing check verifies that this exact bucket exists and is accessible
    # before any build files are written.
    client.list_objects_v2(Bucket=BUCKET, MaxKeys=1)

    for index, path in enumerate(files, start=1):
        key = path.relative_to(root).as_posix()
        if key.startswith("/") or ".." in Path(key).parts or "\\" in key:
            raise SystemExit(f"Unsafe object key: {key}")
        client.upload_file(
            str(path),
            BUCKET,
            key,
            ExtraArgs={"ContentType": content_type(path)},
            Config=transfer,
        )
        if index == 1 or index % 25 == 0 or index == len(files):
            print(f"Uploaded {index:,}/{len(files):,}: {key}")

    metadata = client.head_object(Bucket=BUCKET, Key="index.html")
    if int(metadata.get("ContentLength", -1)) != (root / "index.html").stat().st_size:
        raise SystemExit("The uploaded index.html size does not match the local build.")
    print(f"Verified index.html: {metadata.get('ContentLength')} bytes; {metadata.get('ContentType')}")
    print(f"Public bucket page: https://huggingface.co/buckets/{NAMESPACE}/{BUCKET}")
    print(f"Player URL: https://huggingface.co/buckets/{NAMESPACE}/{BUCKET}/resolve/index.html")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        # Avoid printing the boto3 exception object: SDK errors can contain request
        # details. Report only the class and a safe summary.
        print(f"Upload failed ({type(exc).__name__}). Check bucket visibility, token scope, and S3 credentials.", file=sys.stderr)
        raise SystemExit(1)
