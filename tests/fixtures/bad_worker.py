import json
import sys

for line in sys.stdin:
    request = json.loads(line)
    if request.get("op") == "describe":
        print(
            json.dumps(
                {
                    "id": request["id"],
                    "ok": True,
                    "result": {
                        "name": "bad",
                        "contractVersion": 1,
                        "capabilities": ["tokenize"],
                    },
                }
            ),
            flush=True,
        )
    else:
        print("not json", flush=True)
