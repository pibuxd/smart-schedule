#!/usr/bin/env python3
"""A tour of the app's main screens on an iOS simulator or an Android emulator, with screenshots (docs/mobile.md).

Runs integration_test/tour_test.dart on the device against a running local server (e.g. `docker compose up` on
:8080 with `seed_demo`) and answers the tour's questions over HTTP: the login code, read from the server's log, and
a screenshot of the whole screen at each stop (`xcrun simctl io` / `adb exec-out screencap`).

  python3 tool/tour.py --device <simulator UDID>                    # iPhone or iPad simulator
  python3 tool/tour.py --device emulator-5554 --rotate              # Android, also lying down
  python3 tool/tour.py --device <id> --manager                      # the manager's tabs (demo +48 500 100 100)
  python3 tool/tour.py --device emulator-5554 --screen 1080x1920    # Google Play: 9:16 screen, tidy status bar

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
MANUAL_TURN = 30  # seconds the tour waits for a simulator turned by hand
# Android's status bar demo mode (com.android.systemui.demo) for --screen: 9:41, full battery and signal, no icons
# of notifications. Google Play takes no screenshot whose long side is more than twice the short one.
DEMO_BAR = [
    ["clock", "hhmm", "0941"],
    ["battery", "level", "100", "plugged", "false"],
    ["network", "wifi", "show", "level", "4"],
    ["network", "mobile", "show", "datatype", "none", "level", "4"],
    ["notifications", "visible", "false"],
]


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
    parser.add_argument(
        "--screen",
        metavar="WxH",
        help="Android only: the emulator's screen during the tour (e.g. 1080x1920 for Google Play), with a tidy "
        "status bar; both come back at the end",
    )
    parser.add_argument("--ask-push", action="store_true", help="let the system ask about notifications")
    parser.add_argument(
        "--start-timeout",
        type=int,
        default=600,
        help="seconds for the build and the first screenshot; past them the run is stopped and tried once more",
    )
    parser.add_argument("--port", type=int, default=8098)
    parser.add_argument("--out", type=Path, default=MOBILE / "build" / "tour")
    parser.add_argument("--tag", help="file name prefix (default: platform + who)")
    args = parser.parse_args()
    if args.screen:
        if not re.fullmatch(r"\d+x\d+", args.screen):
            parser.error("--screen takes the size as WxH, e.g. 1080x1920")
        if (args.platform or ("android" if args.device.startswith("emulator-") else "ios")) != "android":
            parser.error("--screen works only on Android (an iOS simulator has its own screen size)")
    return args


class Tour:
    def __init__(self, args):
        self.args = args
        self.platform = args.platform or ("android" if args.device.startswith("emulator-") else "ios")
        self.phone = re.sub(r"\D", "", args.phone or (MANAGER_PHONE if args.manager else EMPLOYEE_PHONE))
        self.tag = args.tag or f"{self.platform}-{'kierownik' if args.manager else 'pracownik'}"
        self.codes_before = 0
        self.shots = 0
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
            self.check_size(image, path)
        self.shots += 1
        print(f"  zrzut: {path}", flush=True)
        return "ok"

    def check_size(self, image, path):
        """With --screen, says so when a screenshot did not come out at that size (either way round)."""
        if not self.args.screen or image[:8] != b"\x89PNG\r\n\x1a\n":
            return
        size = (int.from_bytes(image[16:20], "big"), int.from_bytes(image[20:24], "big"))
        wanted = tuple(map(int, self.args.screen.split("x")))
        if sorted(size) != sorted(wanted):
            print(f"  Uwaga: {path.name} ma {size[0]}x{size[1]}, a nie {self.args.screen}.", flush=True)

    def rotate(self, to):
        """Only when the app could not turn itself (the tour asks it first with SystemChrome)."""
        if not self.args.rotate:
            return None
        if self.platform == "android":
            adb = ["adb", "-s", self.args.device, "shell"]
            subprocess.run([*adb, "settings", "put", "system", "accelerometer_rotation", "0"], check=True)
            # Rotation 0 is the device's natural way: upright for a phone, lying down for a Pixel Tablet.
            turn = (to == "landscape") != self.natural_landscape()
            subprocess.run([*adb, "settings", "put", "system", "user_rotation", "1" if turn else "0"], check=True)
            return "ok"
        # The Simulator app (Xcode up to 26) turns from its menu, with Accessibility access for this terminal.
        # Xcode 27 has no Simulator app (DeviceHub), so the person turns it: the tour waits for that.
        item = "Rotate Left" if to == "landscape" else "Rotate Right"
        script = (
            'tell application "System Events" to tell process "Simulator" to '
            f'click menu item "{item}" of menu "Device" of menu bar 1'
        )
        done = subprocess.run(["osascript", "-e", script], capture_output=True, text=True)
        if done.returncode == 0:
            return "ok"
        way = "poziomo (Cmd+strzałka w lewo)" if to == "landscape" else "pionowo (Cmd+strzałka w prawo)"
        print(f"  Obróć symulator {way}; czekam do {MANUAL_TURN} s.", flush=True)
        return "manual"

    def natural_landscape(self):
        """`wm size` gives the screen in its natural way: wider than tall on a Pixel Tablet."""
        out = subprocess.run(
            ["adb", "-s", self.args.device, "shell", "wm", "size"], check=True, capture_output=True, text=True
        ).stdout
        sizes = re.findall(r"(\d+)x(\d+)", out)
        if not sizes:
            return False
        width, height = map(int, sizes[0])  # "Physical size", before any "Override size"
        return width > height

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


def set_screen(device, size):
    """Android: the screen size the app and the screenshots get, and the status bar in demo mode."""
    adb = ["adb", "-s", device, "shell"]
    subprocess.run([*adb, "wm", "size", size], check=True)
    subprocess.run([*adb, "settings", "put", "global", "sysui_demo_allowed", "1"], check=True)
    for command, *extras in [["enter"], *DEMO_BAR]:
        demo = ["am", "broadcast", "-a", "com.android.systemui.demo", "-e", "command", command]
        for key, value in zip(extras[::2], extras[1::2], strict=True):
            demo += ["-e", key, value]
        subprocess.run([*adb, *demo], check=True, capture_output=True)


def reset_screen(device):
    adb = ["adb", "-s", device, "shell"]
    subprocess.run([*adb, "wm", "size", "reset"])
    subprocess.run([*adb, "am", "broadcast", "-a", "com.android.systemui.demo", "-e", "command", "exit"])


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
        f"--dart-define=TOUR_ROTATE={'true' if args.rotate else 'false'}",
        f"--dart-define=TOUR_MANUAL_TURN={MANUAL_TURN}",
    ]
    try:
        if args.screen:
            set_screen(args.device, args.screen)
        returncode, output = run_flutter(command, tour, args.start_timeout)
        # A cold emulator sometimes drops the connection before the tour starts ("Service connection disposed"),
        # and a simulator may stay on the launch screen: once more, then the error stands.
        if returncode != 0 and (tour.shots == 0 or "Service connection disposed" in output):
            print("Przegląd nie ruszył; próbuję jeszcze raz.", flush=True)
            returncode, output = run_flutter(command, tour, args.start_timeout)
    finally:
        server.shutdown()
        if tour.platform == "android" and args.rotate:
            subprocess.run(["adb", "-s", args.device, "shell", "settings", "put", "system", "user_rotation", "0"])
        if args.screen:
            reset_screen(args.device)
    sys.exit(returncode)


def run_flutter(command, tour, start_timeout):
    """Runs `flutter test` with its output on screen as it comes, and returns the output too. Stopped when no
    screenshot came within `start_timeout` seconds (a tour that hangs before it starts)."""
    lines = []
    shots_before = tour.shots
    with subprocess.Popen(command, cwd=MOBILE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) as run:

        def watch():
            end = time.monotonic() + start_timeout
            while run.poll() is None and time.monotonic() < end:
                if tour.shots > shots_before:
                    return
                time.sleep(1)
            if run.poll() is None and tour.shots == shots_before:
                print(f"Brak pierwszego zrzutu po {start_timeout} s; przerywam.", flush=True)
                run.terminate()
                try:
                    run.wait(timeout=20)
                except subprocess.TimeoutExpired:
                    run.kill()

        threading.Thread(target=watch, daemon=True).start()
        for line in run.stdout:
            sys.stdout.write(line)
            sys.stdout.flush()
            lines.append(line)
    return run.returncode, "".join(lines)


if __name__ == "__main__":
    main()
