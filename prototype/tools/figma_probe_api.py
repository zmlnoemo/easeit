#!/usr/bin/env python3
"""Probe Figma endpoints for image export / oembed availability."""
import json
import os
import urllib.error
import urllib.request

AUTH = os.path.expanduser("~/.cursor/mcp-figma-auth.json")
KEY = "9z8fa1Ht7mp0IsjbuB2z5I"
FILE_URL = "https://www.figma.com/design/%s/ASD" % KEY


def get(url, hdrs=None):
    req = urllib.request.Request(url, headers=hdrs or {})
    try:
        r = urllib.request.urlopen(req, timeout=30)
        return r.status, r.read()[:600]
    except urllib.error.HTTPError as e:
        return e.code, e.read()[:400]
    except Exception as e:  # noqa: BLE001
        return "ERR", str(e)[:300]


def main():
    d = json.load(open(AUTH))
    tok = d["_oauth"]["access_token"]
    auth = {"X-FIGMA-TOKEN": tok, "Authorization": "Bearer " + tok}

    print("== oembed ==")
    print(get("https://www.figma.com/api/oembed?url=" + FILE_URL))

    print("\n== api images ==")
    print(get(
        "https://api.figma.com/v1/images/%s?ids=4021:6362&format=png&scale=2" % KEY,
        auth,
    ))

    print("\n== api file ==")
    print(get("https://api.figma.com/v1/files/%s?depth=1" % KEY, auth))

    print("\n== mcp images tool (non-oauth) ==")
    print(get(
        "https://mcp.figma.com/mcp",
        {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"},
    ))


if __name__ == "__main__":
    main()
