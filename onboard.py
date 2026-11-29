"""Onboarding Inbox: the one command. Sample data only; nothing is sent anywhere.

    python3 onboard.py serve            # the page on this computer, first free port from 5100 to 5199
    python3 onboard.py read <set>       # the AI read of a set (needs the model step; saved answers are reused)
    python3 onboard.py export           # writes site/data/ from the saved demo run and scores
"""
import functools
import http.server
import json
import pathlib
import shutil
import socket
import sys

HERE = pathlib.Path(__file__).resolve().parent
SITE = HERE / "site"


def free_port(lo=5100, hi=5199):
    for port in range(lo, hi + 1):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    raise SystemExit("no free port from 5100 to 5199")


def serve():
    port = free_port()
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(SITE))
    handler.log_message = lambda *a: None
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
    print(f"Onboarding Inbox: http://127.0.0.1:{port}/")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass


def copy_chrome():
    (SITE / "data").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(HERE / "chrome.json", SITE / "data" / "chrome.json")


def write_demo(demo):
    copy_chrome()
    (SITE / "data" / "demo.json").write_text(json.dumps(demo, indent=1, ensure_ascii=False) + "\n")


def main(argv):
    cmd = argv[1] if len(argv) > 1 else "serve"
    if cmd == "serve":
        serve()
    elif cmd == "export":
        import export_run
        export_run.main()
    elif cmd == "read":
        import read_set
        read_set.main(argv[2:])
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
