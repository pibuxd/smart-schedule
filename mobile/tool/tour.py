#!/usr/bin/env python3
"""A tour of the app's main screens on an iOS simulator or an Android emulator, with screenshots (docs/mobile.md).

Runs integration_test/tour_test.dart on the device against a running local server (e.g. `docker compose up` on
:8080 with `seed_demo`) and answers the tour's questions over HTTP: the login code, read from the server's log, and
a screenshot of the whole screen at each stop (`xcrun simctl io` / `adb exec-out screencap`).

  python3 tool/tour.py --device <simulator UDID>                    # iPhone or iPad simulator
  python3 tool/tour.py --device emulator-5554 --rotate              # Android, also lying down
  python3 tool/tour.py --device <id> --manager                      # the manager's tabs (demo +48 500 100 100)

Only the standard library; needs Flutter, and Xcode or the Android SDK (adb) for the device.
"""

import argparse
import http.server
import re
import subprocess
import sys
import threading
import time
from pathlib import Path
from urllib.parse import parse_qs, urlparse

MOBILE = Path(__file__).resolve().parent.parent
REPO = MOBILE.parent
EMPLOYEE_PHONE = "600100001"  # seed_demo: the bakery's first employee
MANAGER_PHONE = "500100100"  # seed_demo: the bakery's manager


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--device", required=True, help="simulator UDID or emulator serial (flutter devices)")
    parser.add_argument("--platform", choices=["ios", "android"], help="default: android for emulator-*, else ios")
    parser.add_argument("--manager", action="store_true", help="log in as the manager and show the manager's tabs")
    parser.add_argument("--phone", help="nine digits of a Polish number (default: the demo employee or manager)")
    parser.add_argument("--server", default="http://localhost:8080", help="the server as the device sees it")
    parser.add_argument(
        "--log-cmd",
        default="docker compose logs --no-color --since 30m api",
        help="prints the server's log with the 'SMS to +48…' lines (run in the repository root)",
    )
    parser.add_argument("--rotate", action="store_true", help="also take the first two tabs lying down")
    parser.add_argument("--ask-push", action="store_true", help="let the system ask about notifications")
    parser.add_argument("--port", type=int, default=8098)
    parser.add_argument("--out", type=Path, default=MOBILE / "build" / "tour")
    parser.add_argument("--tag", help="file name prefix (default: platform + who)")
    return parser.parse_args()


class Tour:
    def __init__(self, args):
        self.args = args
        self.platform = args.platform or ("android" if args.device.startswith("emulator-") else "ios")
        self.phone = re.sub(r"\D", "", args.phone or (MANAGER_PHONE if args.manager else EMPLOYEE_PHONE))
        self.tag = args.tag or f"{self.platform}-{'kierownik' if args.manager else 'pracownik'}"
        self.codes_before = 0
        args.out.mkdir(parents=True, exist_ok=True)

    def codes(self):
        log = subprocess.run(self.args.log_cmd, shell=True, cwd=REPO, capture_output=True, text=True)
        return re.findall(rf"SMS to \+48{self.phone}: .*?(\d{{6}})", log.stdout + log.stderr)

    def mark(self):
        self.codes_before = len(self.codes())
        return "ok"

    def code(self):
        for _ in range(40):
            codes = self.codes()
            if len(codes) > self.codes_before:
                return codes[-1]
            time.sleep(0.5)
        raise RuntimeError(f"no new login code for +48{self.phone} in the server's log ({self.args.log_cmd})")

    def shot(self, name):
        path = self.args.out / f"{self.tag}-{name}.png"
        if self.platform == "ios":
            subprocess.run(["xcrun", "simctl", "io", self.args.device, "screenshot", str(path)], check=True)
        else:
            image = subprocess.run(
                ["adb", "-s", self.args.device, "exec-out", "screencap", "-p"], check=True, capture_output=True
            ).stdout
            path.write_bytes(image)
        print(f"  zrzut: {path}", flush=True)
        return "ok"

    def rotate(self, to):
        if not self.args.rotate:
            return None
        if self.platform == "android":
            adb = ["adb", "-s", self.args.device, "shell", "settings", "put", "system"]
            subprocess.run([*adb, "accelerometer_rotation", "0"], check=True)
            subprocess.run([*adb, "user_rotation", "1" if to == "landscape" else "0"], check=True)
            return "ok"
        # The Simulator has no command for it, only its menu (needs Accessibility access for this terminal).
        item = "Rotate Left" if to == "landscape" else "Rotate Right"
        script = (
            'tell application "System Events" to tell process "Simulator" to '
            f'click menu item "{item}" of menu "Device" of menu bar 1'
        )
        done = subprocess.run(["osascript", "-e", script], capture_output=True, text=True)
        if done.returncode != 0:
            print(f"  bez obracania: {done.stderr.strip()}", flush=True)
            return None
        return "ok"

    def answer(self, path, query):
        match path:
            case "/mark":
                return self.mark()
            case "/code":
                return self.code()
            case "/shot":
                return self.shot(query["name"][0])
            case "/rotate":
                return self.rotate(query["to"][0])
        raise KeyError(path)


def serve(tour):
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            url = urlparse(self.path)
            try:
                body, status = tour.answer(url.path, parse_qs(url.query)), 200
                if body is None:
                    body, status = "no", 501
            except Exception as error:  # the tour on the phone shows it and stops
                body, status = str(error), 500
            data = body.encode()
            self.send_response(status)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", tour.args.port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def main():
    args = parse_args()
    tour = Tour(args)
    server = serve(tour)
    if tour.platform == "android":
        # The emulator's own localhost reaches the computer's ports (server and this helper).
        for port in {urlparse(args.server).port or 80, args.port}:
            subprocess.run(["adb", "-s", args.device, "reverse", f"tcp:{port}", f"tcp:{port}"], check=True)
    command = [
        "flutter",
        "test",
        "integration_test/tour_test.dart",
        "-d",
        args.device,
        f"--dart-define=API_ORIGIN={args.server}",
        f"--dart-define=TOUR_HELPER=http://localhost:{args.port}",
        f"--dart-define=TOUR_PHONE={tour.phone}",
        f"--dart-define=TOUR_MANAGER={'true' if args.manager else 'false'}",
        f"--dart-define=TOUR_ASK_PUSH={'true' if args.ask_push else 'false'}",
    ]
    try:
        result = subprocess.run(command, cwd=MOBILE)
    finally:
        server.shutdown()
        if tour.platform == "android" and args.rotate:
            tour.rotate("portrait")
    sys.exit(result.returncode)


if __name__ == "__main__":
    main()
