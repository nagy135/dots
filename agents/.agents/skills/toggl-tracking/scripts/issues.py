#!/usr/bin/env python3
"""Read only the Sensory YouTrack queue and selected issue discussions."""
import json
from pathlib import Path
import re
import sys
from urllib import parse, request

HOST = "https://agile.sensory-minds.com"


class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def get(path, fields, **params):
    config = json.loads((Path.home() / ".claude.json").read_text())["mcpServers"]["youtrack"]
    if config["url"].rstrip("/") != HOST + "/mcp":
        raise SystemExit("YouTrack origin mismatch")
    url = HOST + "/api/" + path + "?" + parse.urlencode(dict(params, fields=fields))
    req = request.Request(url, headers={"Accept": "application/json",
                                       "Authorization": config["headers"]["Authorization"]})
    with request.build_opener(NoRedirect).open(req, timeout=15) as result:
        return json.load(result)


def pages(path, fields, **args):
    items = []
    while True:
        batch = get(path, fields, **args, **{"$top": 50, "$skip": len(items)})
        if not batch:
            return items
        items.extend(batch)
        if len(batch) < 50:
            return items


def run(keys):
    fields = "idReadable,summary,resolved,updated"
    if not keys:
        return {"me": get("users/me", "login")["login"],
                "assigned": pages("issues", fields, query="Assignee: me #Unresolved sort by: updated desc"),
                "activity": pages("issues", fields, query="updated by: me updated: Today"),
                "inbox": get("issues", fields, query="for: me or reporter: me or mentions: me or commenter: me sort by: updated desc",
                             **{"$top": 50})}
    result = []
    for key in keys:
        if not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]*-\d+", key):
            raise SystemExit("Expected a readable issue ID")
        path = "issues/" + key
        issue = get(path, fields + ",description,customFields(name,value(name,login))")
        issue["comments"] = pages(path + "/comments", "author(login),created,updated,text")
        result.append(issue)
    return result


if __name__ == "__main__":
    try:
        print(json.dumps(run(sys.argv[1:]), ensure_ascii=False))
    except (KeyError, OSError, ValueError) as exc:
        raise SystemExit(f"Could not read Sensory YouTrack ({type(exc).__name__}).")
