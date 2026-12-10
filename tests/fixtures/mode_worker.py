"""Configurable misbehaving worker; the behaviour comes from PARITY_FIXTURE_MODE.

Optional env: PARITY_FIXTURE_LOG (one line appended per start/describe),
PARITY_FIXTURE_PIDFILE (grandchild pid), PARITY_FIXTURE_VERSION (raw JSON for
contractVersion), PARITY_FIXTURE_MARKER (file created by the first hang).
"""

import json
import os
import subprocess
import sys
import time

MODE = os.environ.get("PARITY_FIXTURE_MODE", "ok")
LOG = os.environ.get("PARITY_FIXTURE_LOG")
OUT = sys.stdout.buffer
ENV_KEYS = ("PYTHONUTF8", "PYTHONIOENCODING")

# The harness writes requests as UTF-8; this fixture speaks the protocol correctly, so it
# decodes stdin as UTF-8 instead of relying on the platform default (ADR 0005).
sys.stdin.reconfigure(encoding="utf-8")


def log(text):
    if LOG:
        with open(LOG, "a", encoding="utf-8") as handle:
            handle.write(text + "\n")


def send(raw):
    OUT.write(raw + b"\n")
    OUT.flush()


def describe(request):
    version = os.environ.get("PARITY_FIXTURE_VERSION", "1")
    name = os.environ.get("PARITY_FIXTURE_NAME", "mode")
    body = '{"id": %s, "ok": true, "result": {"name": "%s", "contractVersion": %s, "capabilities": ["t"]}}'
    send((body % (json.dumps(request["id"]), name, version)).encode())


def reply(request, output):
    send(json.dumps({"id": request["id"], "ok": True, "output": output}).encode())


log("start")
for line in sys.stdin:
    request = json.loads(line)
    rid = json.dumps(request["id"])
    if request["op"] == "describe":
        log("describe")
        describe(request)
        if MODE == "noread":
            time.sleep(30)  # never read stdin again
        continue
    if MODE == "ok":
        reply(request, request["case"]["input"])
    elif MODE == "env":
        reply(request, {key: os.environ.get(key) for key in ENV_KEYS})
    elif MODE == "hang":
        time.sleep(30)
    elif MODE == "hang_once":
        marker = os.environ["PARITY_FIXTURE_MARKER"]
        if os.path.exists(marker):
            reply(request, request["case"]["input"])
        else:
            open(marker, "w").close()
            time.sleep(30)
    elif MODE == "orphan":
        child = subprocess.Popen(
            [sys.executable, "-c", "import time; time.sleep(8)"],
            stdin=subprocess.DEVNULL,
        )
        with open(os.environ["PARITY_FIXTURE_PIDFILE"], "w") as handle:
            handle.write(str(child.pid))
        sys.exit(7)
    elif MODE == "bad_utf8":
        send(b"\xff\xfe\xfd")
    elif MODE == "oversize":
        send(b"x" * 5000)
    elif MODE == "nan":
        send(('{"id": %s, "ok": true, "output": NaN}' % rid).encode())
    elif MODE == "error_string":
        send(('{"id": %s, "ok": false, "error": "boom"}' % rid).encode())
    elif MODE == "ok_not_bool":
        send(('{"id": %s, "ok": 1, "output": 1}' % rid).encode())
    elif MODE == "int_id":
        send(('{"id": %s, "ok": true, "output": 1}' % request["id"]).encode())
    elif MODE == "worker_error":
        send(('{"id": %s, "ok": false, "error": {"code": "E_X", "message": "nope"}}' % rid).encode())
    elif MODE == "ansi":
        sys.stderr.write("\x1b[31mred\x1b[0m \x1b]0;title\x07done\n")
        sys.stderr.flush()
        sys.exit(1)
    elif MODE == "inf":
        send(('{"id": %s, "ok": true, "output": 1e400}' % rid).encode())
    elif MODE == "surrogate":
        send(('{"id": %s, "ok": true, "output": "\\ud800"}' % rid).encode())
    elif MODE == "surrogate_key":
        send(('{"id": %s, "ok": true, "output": {"\\ud800": 1}}' % rid).encode())
    elif MODE == "surrogate_error":
        send(('{"id": %s, "ok": false, "error": {"code": "E_X", "message": "\\udfff"}}' % rid).encode())
    elif MODE == "stray":
        reply(request, request["case"]["input"])
        send(b"stray line")
    elif MODE == "stderr_blob":
        sys.stderr.write("x" * (4 * 1024 * 1024))
        sys.stderr.flush()
        sys.exit(1)
    elif MODE == "stderr_bad":
        for number in range(15):
            sys.stderr.write("line%d\n" % number)
        sys.stderr.flush()
        send(b"not json")
