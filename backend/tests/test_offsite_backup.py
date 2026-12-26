"""The copy of the database outside the server: deploy/backup.sh against a pretend Cloudflare R2."""

import base64
import hashlib
import hmac
import os
import shutil
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

BACKUP = Path(__file__).resolve().parents[2] / "deploy" / "backup.sh"
KEY_ID, SECRET = "key-id", "very-secret"


def signature(request):
    """The AWS signature (version 4) R2 expects, worked out from the request alone."""
    fields = dict(part.strip().split("=", 1) for part in request.headers["Authorization"].split(" ", 1)[1].split(","))
    names, scope = fields["SignedHeaders"].split(";"), fields["Credential"].split("/", 1)[1]
    headers = "".join(f"{name}:{request.headers[name].strip()}\n" for name in names)
    canonical = "\n".join(
        [request.command, request.path, "", headers, ";".join(names), request.headers["x-amz-content-sha256"]]
    )
    key = f"AWS4{SECRET}".encode()
    for part in scope.split("/"):
        key = hmac.digest(key, part.encode(), "sha256")
    digest = hashlib.sha256(canonical.encode()).hexdigest()
    text = f"AWS4-HMAC-SHA256\n{request.headers['x-amz-date']}\n{scope}\n{digest}"
    return hmac.new(key, text.encode(), "sha256").hexdigest(), scope


class PretendR2(HTTPServer):
    def __init__(self):
        super().__init__(("127.0.0.1", 0), PretendR2Handler)
        self.busy = 0  # how many uploads are turned away first
        self.files = {}
        self.alerts = []

    @property
    def url(self):
        return f"http://127.0.0.1:{self.server_port}"


class PretendR2Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def answer(self, status, text=""):
        self.send_response(status)
        self.send_header("Content-Length", str(len(text)))
        self.end_headers()
        self.wfile.write(text.encode())

    def do_POST(self):
        self.server.alerts.append(self.rfile.read(int(self.headers["Content-Length"])).decode())
        self.answer(200)

    def do_PUT(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        if self.server.busy:
            self.server.busy -= 1
            return self.answer(503, "<Code>ServiceUnavailable</Code>")
        expected, scope = signature(self)
        if not self.headers["Authorization"].endswith(f"Signature={expected}"):
            return self.answer(403, "<Code>SignatureDoesNotMatch</Code>")
        assert scope.endswith("/auto/s3/aws4_request")
        payload = self.headers["x-amz-content-sha256"]
        assert payload in ("UNSIGNED-PAYLOAD", hashlib.sha256(body).hexdigest())
        assert self.headers["Content-MD5"] == base64.b64encode(hashlib.md5(body).digest()).decode()  # noqa: S324
        self.server.files[self.path] = body
        self.answer(200)


@pytest.fixture
def r2():
    server = PretendR2()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server
    server.shutdown()
    server.server_close()


class Server:
    """A copy of the deploy folder with stand-ins for docker (the dump), age and curl's waits between attempts."""

    def __init__(self, folder, r2):
        self.folder = folder
        self.backups = folder / "backups"
        self.settings = {
            "DEPLOY_ALERT_URL": f"{r2.url}/alerts",
            "BACKUP_AGE_RECIPIENT": "age1abc",
            "BACKUP_R2_URL": f"{r2.url}/grafikomat",
            "BACKUP_R2_KEY_ID": KEY_ID,
            "BACKUP_R2_SECRET": SECRET,
        }
        (folder / "bin").mkdir()
        (folder / "deploy").mkdir()
        shutil.copy(BACKUP, folder / "deploy")
        self.program("docker", "echo 'CREATE TABLE firma ();'")
        # Called as in backup.sh: age -r <public key> -o <result> <file>
        self.program("age", '{ echo "for $2"; cat "$5"; } > "$4"')
        self.program("curl", f'exec {shutil.which("curl")} "$@" --retry-delay 1')

    def program(self, name, body):
        path = self.folder / "bin" / name
        path.write_text(f"#!/bin/sh\n{body}\n")
        path.chmod(0o755)

    def backup(self, **env):
        lines = [f"{name}={value}\n" for name, value in self.settings.items()]
        (self.folder / ".env").write_text("".join(lines))
        path = f"{self.folder / 'bin'}:{os.environ['PATH']}"
        return subprocess.run(  # noqa: S603
            ["/bin/sh", str(self.folder / "deploy" / "backup.sh")],
            env={"PATH": path, "BACKUP_DIR": str(self.backups), **env},
            capture_output=True,
            text=True,
            check=False,
        )

    def saved(self):
        return [path.name for path in self.backups.glob("*.sql.gz")]


@pytest.fixture
def server(tmp_path, r2):
    return Server(tmp_path, r2)


def test_the_nightly_backup_goes_out_encrypted(server, r2):
    r2.busy = 1  # a passing refusal only delays it
    result = server.backup()
    assert result.returncode == 0, result.stderr
    (name,) = server.saved()
    assert r2.files == {f"/grafikomat/{name}.age": b"for age1abc\n" + (server.backups / name).read_bytes()}
    assert not r2.alerts
    assert not list(server.backups.glob(".backup-*"))


def test_a_deploy_only_saves_the_backup_on_the_server(server, r2):
    assert server.backup(GRAFIKOMAT_OFFSITE="0").returncode == 0
    assert len(server.saved()) == 1
    assert not r2.files


def test_without_the_settings_the_backup_stays_on_the_server(server, r2):
    server.settings = {"DEPLOY_ALERT_URL": f"{r2.url}/alerts"}
    result = server.backup()
    assert result.returncode == 0, result.stderr
    assert len(server.saved()) == 1
    assert not r2.files
    assert not r2.alerts


@pytest.mark.parametrize(
    ("name", "value", "reason"),
    [
        ("BACKUP_R2_SECRET", "", "Some BACKUP_R2_* in .env are empty"),
        ("BACKUP_AGE_RECIPIENT", "AGE-SECRET-KEY-1ABC", "must be the public key"),
        ("BACKUP_R2_URL", "http://127.0.0.1:1/grafikomat", "Failed to connect"),
    ],
)
def test_a_failed_copy_keeps_the_local_backup_and_sends_an_alert(server, r2, name, value, reason):
    server.settings[name] = value
    server.program("curl", f'exec {shutil.which("curl")} "$@" --retry 0')
    result = server.backup()
    assert result.returncode != 0
    assert reason in result.stderr
    assert SECRET not in result.stdout + result.stderr
    assert "AGE-SECRET" not in result.stdout + result.stderr
    assert len(server.saved()) == 1
    assert not r2.files
    (alert,) = r2.alerts
    assert alert.startswith("Kopia bazy jest na serwerze, ale nie trafiła do Cloudflare R2.")


def test_a_wrong_key_leaves_the_reason_in_the_log(server, r2):
    server.settings.update(BACKUP_R2_SECRET="another")
    server.program("curl", f'exec {shutil.which("curl")} "$@" --retry 0')
    result = server.backup()
    assert result.returncode != 0
    assert "SignatureDoesNotMatch" in result.stdout
    assert len(r2.alerts) == 1


def test_no_local_backup_gets_older_than_the_policy_says(server):
    server.backups.mkdir()
    for name, days in (("old", 13), ("kept", 12)):
        path = server.backups / f"grafikomat-{name}.sql.gz"
        path.touch()
        os.utime(path, (time.time() - days * 86400 - 60,) * 2)
    assert server.backup(GRAFIKOMAT_OFFSITE="0").returncode == 0
    assert "grafikomat-kept.sql.gz" in server.saved()
    assert "grafikomat-old.sql.gz" not in server.saved()
