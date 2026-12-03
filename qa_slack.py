"""Minimal Slack Web API client for qa_sample.py (stdlib only).

The token is read from the macOS Keychain (service "qa-sample-slack") or from the
QA_SAMPLE_SLACK_TOKEN environment variable. It is never written to disk.

Write calls (reactions.add, chat.postMessage) only happen when the caller passes
apply=True; otherwise they are printed as a dry run.
"""

import json
import os
import subprocess
import time
import urllib.parse
import urllib.request

KEYCHAIN_SERVICE = "qa-sample-slack"
OK_REACTION = "white_check_mark"
QA_MARKER = "has been randomly picked for QA"


def load_token():
    token = os.environ.get("QA_SAMPLE_SLACK_TOKEN")
    if token:
        return token
    res = subprocess.run(
        ["security", "find-generic-password", "-s", KEYCHAIN_SERVICE, "-w"],
        capture_output=True, text=True,
    )
    if res.returncode != 0 or not res.stdout.strip():
        raise SystemExit(
            f"❌ No Slack token found. Store it with:\n"
            f"   security add-generic-password -s {KEYCHAIN_SERVICE} -a $USER -w"
        )
    return res.stdout.strip()


class Slack:
    def __init__(self, token, apply=False):
        self.token = token
        self.apply = apply

    def _call(self, method, params=None, post=False):
        url = f"https://slack.com/api/{method}"
        headers = {"Authorization": f"Bearer {self.token}"}
        if post:
            data = json.dumps(params or {}).encode()
            headers["Content-Type"] = "application/json; charset=utf-8"
            req = urllib.request.Request(url, data=data, headers=headers)
        else:
            req = urllib.request.Request(f"{url}?{urllib.parse.urlencode(params or {})}", headers=headers)
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = json.load(resp)
        if not body.get("ok"):
            raise RuntimeError(f"Slack {method} failed: {body.get('error')}")
        return body

    def own_user_id(self):
        return self._call("auth.test")["user_id"]

    def qa_messages(self, channel, since_hours):
        """Return Prod Helper QA messages from the last `since_hours`, oldest first."""
        oldest = f"{time.time() - since_hours * 3600:.6f}"
        messages, cursor = [], None
        while True:
            params = {"channel": channel, "oldest": oldest, "limit": 200}
            if cursor:
                params["cursor"] = cursor
            body = self._call("conversations.history", params)
            messages += [m for m in body["messages"] if QA_MARKER in message_text(m)]
            cursor = body.get("response_metadata", {}).get("next_cursor")
            if not cursor:
                break
        return sorted(messages, key=lambda m: float(m["ts"]))

    def permalink(self, channel, ts):
        return self._call("chat.getPermalink", {"channel": channel, "message_ts": ts})["permalink"]

    def add_ok_reaction(self, channel, ts):
        if not self.apply:
            print(f"   [dry-run] would add :{OK_REACTION}: to message {ts}")
            return
        try:
            self._call("reactions.add", {"channel": channel, "timestamp": ts, "name": OK_REACTION}, post=True)
        except RuntimeError as e:
            if "already_reacted" not in str(e):
                raise

    def dm(self, user_id, text):
        if not self.apply:
            print("   [dry-run] would send this DM:\n" + "\n".join(f"     {line}" for line in text.splitlines()))
            return
        self._call("chat.postMessage", {"channel": user_id, "text": text, "unfurl_links": False}, post=True)


def message_text(message):
    """Flatten a Slack message (text + blocks + attachments) into plain text for parsing."""
    parts = []

    def walk(node):
        if isinstance(node, dict):
            if isinstance(node.get("text"), str):
                parts.append(node["text"])
            for value in node.values():
                if isinstance(value, (dict, list)):
                    walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(message.get("blocks", []))
    walk(message.get("attachments", []))
    if not parts:  # The top-level text is only a fallback copy of the blocks.
        parts.append(message.get("text", ""))
    # Drop Slack markdown that would break the parser (bold, code spans).
    return "\n".join(parts).replace("*", "").replace("`", "")


def already_ok(message):
    return any(r.get("name") == OK_REACTION for r in message.get("reactions", []))
