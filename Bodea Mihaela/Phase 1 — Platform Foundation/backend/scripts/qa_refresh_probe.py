"""Does a 401 from /auth/refresh log a browser console error even in local dev?"""
import json

import httpx

response = httpx.post(
    "http://127.0.0.1:8000/api/auth/refresh",
    json={},
    headers={"Content-Type": "application/json"},
)
print("status:", response.status_code)
print("body:", response.text[:200])
print("headers of interest:", {k: v for k, v in response.headers.items() if k.lower() in {"content-type", "www-authenticate"}})
print(json.dumps({"auth": "none"}))
