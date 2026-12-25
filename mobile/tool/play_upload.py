#!/usr/bin/env python3
"""Sends an Android App Bundle to a Google Play track through the Play Developer API (docs/mobile.md, "Publikacja").

The key is a Google Cloud service account (project grafikomat-7c6e5, `play-publisher@…`) that Play Console lists under
"Użytkownicy i uprawnienia" with the right to release to testing tracks (production needs the right to release to
production too). Its JSON key file stays outside the
repository (default `~/grafikomat-keys/play-publisher-grafikomat-7c6e5.json`, or `GRAFIKOMAT_PLAY_KEY`).

  python3 tool/play_upload.py --check                                   # can the key see the app? lists the tracks
  python3 tool/play_upload.py --aab build/app/outputs/bundle/release/app-release.aab \\
      --track alpha                                                         # a draft release on the track
  python3 tool/play_upload.py --aab … --track production --send             # the release goes to Google for review

Without --send the release is saved as a draft, which Play Console shows on the track and in "Przegląd publikowanych
zmian"; --send makes it a full rollout that goes to review at once. The release is named "x.y.z (build)": the
version from pubspec.yaml and the build number Google read from the bundle. What is new comes from `release_notes` in
store/listing.md; --notes "…" gives another text, --notes "" none. Only the standard library and the
`openssl` command (it signs the token request).
"""

import argparse
import base64
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

PACKAGE = "pl.grafikomat.app"
API = "https://androidpublisher.googleapis.com/androidpublisher/v3/applications"
UPLOAD = "https://androidpublisher.googleapis.com/upload/androidpublisher/v3/applications"
SCOPE = "https://www.googleapis.com/auth/androidpublisher"
NOTES_LIMIT = 500
MOBILE = Path(__file__).resolve().parent.parent
DEFAULT_KEY = Path.home() / "grafikomat-keys" / "play-publisher-grafikomat-7c6e5.json"


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--key", type=Path, default=Path(os.environ.get("GRAFIKOMAT_PLAY_KEY", DEFAULT_KEY)))
    parser.add_argument("--package", default=PACKAGE)
    parser.add_argument("--check", action="store_true", help="only check access and list the tracks")
    parser.add_argument("--aab", type=Path, help="the bundle to send")
    parser.add_argument("--track", default="alpha", help="alpha = the closed test, internal, beta, production")
    parser.add_argument("--notes", help="what is new, in Polish (pl-PL); by default from store/listing.md")
    parser.add_argument("--send", action="store_true", help="roll the release out (goes to review), not a draft")
    args = parser.parse_args()
    if not args.check and not args.aab:
        parser.error("give --aab, or --check")
    if args.notes is None:
        args.notes = listing_notes()
    if len(args.notes) > NOTES_LIMIT:
        parser.error(f"the notes have {len(args.notes)} characters, Google Play takes {NOTES_LIMIT}")
    return args


def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def access_token(key_file: Path) -> str:
    """OAuth token for the service account: a JWT signed with its private key (RS256, by openssl)."""
    key = json.loads(key_file.read_text())
    now = int(time.time())
    header = b64url(json.dumps({"alg": "RS256", "typ": "JWT"}).encode())
    claims = b64url(
        json.dumps(
            {"iss": key["client_email"], "scope": SCOPE, "aud": key["token_uri"], "iat": now, "exp": now + 3600}
        ).encode()
    )
    signing_input = f"{header}.{claims}".encode()
    with tempfile.TemporaryDirectory() as tmp:
        pem = Path(tmp) / "key.pem"
        pem.touch(mode=0o600)
        pem.write_text(key["private_key"])
        signature = subprocess.run(
            ["openssl", "dgst", "-sha256", "-sign", str(pem)], input=signing_input, capture_output=True, check=True
        ).stdout
    assertion = f"{header}.{claims}.{b64url(signature)}"
    body = urllib.parse.urlencode(
        {"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": assertion}
    ).encode()
    return call("POST", key["token_uri"], body=body, content_type="application/x-www-form-urlencoded")["access_token"]


def call(method, url, *, token=None, body=None, content_type="application/json", timeout=60):
    request = urllib.request.Request(url, data=body, method=method)
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    if body is not None:
        request.add_header("Content-Type", content_type)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = response.read()
    except urllib.error.HTTPError as error:
        detail = error.read().decode(errors="replace")
        sys.exit(f"{method} {url.split('?')[0]} → {error.code}: {detail}")
    return json.loads(data) if data else {}


def main():
    args = parse_args()
    token = access_token(args.key)
    app = f"{API}/{args.package}"
    edit = call("POST", f"{app}/edits", token=token, body=b"{}")["id"]
    if args.check:
        tracks = call("GET", f"{app}/edits/{edit}/tracks", token=token).get("tracks", [])
        for track in tracks:
            releases = ", ".join(
                f"{r.get('name', '?')} [{r.get('status')}] {r.get('versionCodes', [])}"
                for r in track.get("releases", [])
            )
            print(f"{track['track']}: {releases or 'brak wersji'}")
        call("DELETE", f"{app}/edits/{edit}", token=token)
        print("Dostęp do API Google Play działa.")
        return

    print(f"Co nowego: {args.notes or 'brak opisu'}")
    print(f"Wysyłam {args.aab} ({args.aab.stat().st_size / 1e6:.1f} MB)…", flush=True)
    bundle = call(
        "POST",
        f"{UPLOAD}/{args.package}/edits/{edit}/bundles?uploadType=media",
        token=token,
        body=args.aab.read_bytes(),
        content_type="application/octet-stream",
        timeout=900,
    )
    code = bundle["versionCode"]
    name = f"{pubspec_version()} ({code})"
    release = {"name": name, "versionCodes": [str(code)], "status": "completed" if args.send else "draft"}
    if args.notes:
        release["releaseNotes"] = [{"language": "pl-PL", "text": args.notes}]
    body = json.dumps({"track": args.track, "releases": [release]}).encode()
    call("PUT", f"{app}/edits/{edit}/tracks/{args.track}", token=token, body=body)
    call("POST", f"{app}/edits/{edit}:commit", token=token)
    state = "wysłana do sprawdzenia" if args.send else "zapisana jako wersja robocza"
    print(f"Wersja {name} na ścieżce {args.track}: {state}.")


def pubspec_version() -> str:
    """The x.y.z part of `version:` in pubspec.yaml."""
    text = (MOBILE / "pubspec.yaml").read_text()
    found = re.search(r"^version:\s*([0-9.]+)", text, re.MULTILINE)
    return found.group(1) if found else "?"


def listing_notes() -> str:
    """The text between the `release_notes` marks of store/listing.md, the same for both stores."""
    text = (MOBILE / "store" / "listing.md").read_text()
    found = re.search(r"<!-- release_notes -->\n(.*?)\n<!-- /release_notes -->", text, re.DOTALL)
    if not found:
        sys.exit("store/listing.md has no release_notes; give --notes")
    return found.group(1).strip()


if __name__ == "__main__":
    main()
