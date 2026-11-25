import json
import sys
import time

for line in sys.stdin:
    request = json.loads(line)
    if request.get("op") == "describe":
        print(
            json.dumps(
                {
                    "id": request["id"],
                    "ok": True,
                    "result": {
                        "name": "sleep",
                        "contractVersion": 1,
                        "capabilities": ["tokenize"],
                    },
                }
            ),
            flush=True,
        )
    else:
        time.sleep(5)
