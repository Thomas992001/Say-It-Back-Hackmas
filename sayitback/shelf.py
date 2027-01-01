"""The family's book, kept as two files in a Box folder that Ruth, Tom and the carer already share.

The phone reads them before each call. If somebody has typed a line it can't read, it keeps the
last good version and says which line. It never writes over a change it hasn't seen.
"""
from __future__ import annotations

import json
import os
import re
import secrets
import urllib.error
import urllib.parse
import urllib.request

from . import book, gateway

FOLDER = os.environ.get("SAYITBACK_BOX_FOLDER", "")
WEEK, ANSWERS = "Joan's week.txt", "Joan's answers.txt"
WAIT, LARGEST = 6, 200_000
_good: dict[str, tuple[str, str, str]] = {}      # name: file id, its version, its text


class _Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def on() -> bool:
    return bool(re.fullmatch(r"[1-9]\d{0,29}", FOLDER)) and bool(gateway.door("box"))


def _get(path: str) -> bytes:
    opener = urllib.request.build_opener(_Stay)
    try:
        with opener.open(gateway.door("box") + path, timeout=WAIT) as answer:
            return answer.read(LARGEST)
    except urllib.error.HTTPError as error:
        where = error.headers.get("Location") or ""
        host = urllib.parse.urlsplit(where)
        if error.code == 302 and host.scheme == "https" and str(host.hostname).endswith(".boxcloud.com"):
            with opener.open(where, timeout=WAIT) as answer:          # Box hands out a file from its own download address
                return answer.read(LARGEST)
        raise


def _files() -> dict[str, dict]:
    rows = json.loads(_get(f"/2.0/folders/{FOLDER}/items?fields=name,type,etag&limit=200")).get("entries") or []
    return {r["name"]: r for r in rows if r.get("type") == "file" and r.get("name") in (WEEK, ANSWERS) and str(r.get("id", "")).isdigit()}


def _put(name: str, text: str) -> None:
    """A new file, or a new version of the one that was read last."""
    mark = secrets.token_hex(16)
    old = _good.get(name)
    about = {"name": name} if old else {"name": name, "parent": {"id": FOLDER}}
    body = (f'--{mark}\r\nContent-Disposition: form-data; name="attributes"\r\n\r\n{json.dumps(about)}\r\n'
            f'--{mark}\r\nContent-Disposition: form-data; name="file"; filename="file.txt"\r\nContent-Type: text/plain\r\n\r\n{text}\r\n--{mark}--\r\n').encode()
    headers = {"Content-Type": f"multipart/form-data; boundary={mark}"} | ({"If-Match": old[1]} if old else {})
    request = urllib.request.Request(gateway.door("box") + f"/upload/files/{old[0] + '/' if old else ''}content", body, headers)
    try:
        with urllib.request.urlopen(request, timeout=WAIT) as answer:
            row = json.loads(answer.read())["entries"][0]
    except urllib.error.HTTPError as error:
        if error.code in (409, 412):
            raise RuntimeError("Someone changed this in Box a moment ago. Nothing was saved. Start the next night to see their version.") from None
        raise RuntimeError("Box didn't take it. Nothing was saved.") from None
    except (OSError, ValueError, KeyError, IndexError):
        raise RuntimeError("Box didn't answer. Nothing was saved.") from None
    _good[name] = (str(row["id"]), str(row["etag"]), text)


def pull(plan: dict) -> tuple[dict, str]:
    """The plan as Box has it now, and a word for Ruth if part of it can't be used."""
    trouble = []
    try:
        files = _files()
    except (OSError, ValueError):
        files, trouble = {}, ["Box didn't answer, so I'm using the last version I read."]
    for name, read, write in ((WEEK, book.read_week, book.week), (ANSWERS, book.read_answers, book.answers)):
        row, old = files.get(name), _good.get(name)
        if row and (not old or old[1] != str(row["etag"])):
            try:
                text = _get(f"/2.0/files/{row['id']}/content").decode("utf-8-sig")
                plan = read(text, plan)
                _good[name] = (str(row["id"]), str(row["etag"]), text)
                continue
            except (book.Unclear, ValueError) as error:
                trouble.append(f'In Box, "{name[:-4]}": {error} I\'m still using the last good version.')
                if old:                       # a save from here still must not write over what they typed
                    _good[name] = (old[0], old[1], old[2])
            except OSError:
                trouble.append(f'Box didn\'t give me "{name[:-4]}", so I\'m using the last version I read.')
        if old:
            plan = read(old[2], plan)
        elif not row and not trouble:
            _put(name, write(plan))
    return plan, " ".join(trouble)


def push(plan: dict) -> None:
    for name, text in ((WEEK, book.week(plan)), (ANSWERS, book.answers(plan))):
        if name not in _good or _good[name][2] != text:
            _put(name, text)
