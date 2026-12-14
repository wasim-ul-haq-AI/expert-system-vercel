import json, os, sys
from http.server import BaseHTTPRequestHandler

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from expert_system import recommend, ALL_GENRES


class handler(BaseHTTPRequestHandler):
    def _send(self, code, obj):
        data = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self._send(200, {"genres": ALL_GENRES})

    def do_POST(self):
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            facts = {"age": int(body.get("age", 25)), "ratings_count": int(body.get("ratings_count", 0))}
            liked = [g for g in body.get("liked_genres", []) if g in ALL_GENRES]
            if liked:
                facts["liked_genres"] = liked
            if body.get("mood") in ("happy", "excited", "relaxed", "thrilled"):
                facts["mood"] = body["mood"]
            if body.get("wants_family"):
                facts["wants_family"] = True

            r = recommend(facts)
            f = r["facts"]
            self._send(200, {
                "conclusions": {k: f[k] for k in ("user_type", "strategy", "needs_family", "preferred_genres") if k in f},
                "fired": [{"rule": x["rule"],
                           "text": "IF " + " AND ".join(f"{a} {o} {v}" for a, o, v in x["if"]) + " THEN " + ", ".join(x["then"]),
                           "why": x["why"]} for x in r["fired"]],
                "picks": r["picks"],
                "blocked": len(r["blocked"]),
            })
        except (ValueError, TypeError) as e:
            self._send(400, {"error": str(e)})
