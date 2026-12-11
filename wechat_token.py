#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
从 macOS 微信内置浏览器的本地存储里取智校安登录 token。

微信里打开过智校安页面后，前端会把 token 写进 Chromium Local Storage
（LevelDB 文件）。这里只扫描这些文件里形如 JWT 的字符串，按 client_id
过滤，取未过期里有效期最晚的那个；不解析聊天记录，也不依赖第三方库。

只支持 macOS。找不到就返回 None。
"""

import base64
import datetime
import json
import re
from pathlib import Path

# 平台登录签发的 client_id 会变，这两个都见过
CLIENT_IDS = ("zhi_xiao_an", "default")

PROFILE_ROOT = (Path.home() / "Library/Containers/com.tencent.xinWeChat"
                / "Data/Documents/app_data/radium/web/profiles")

JWT_RE = re.compile(rb"eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{5,}")


def _claims(token):
    try:
        payload = token.split(".")[1]
        payload += "=" * (-len(payload) % 4)
        return json.loads(base64.urlsafe_b64decode(payload))
    except Exception:
        return None


def find_token(root=None, client_ids=CLIENT_IDS, now=None):
    """返回 (过期时间, token)；多个候选取有效期最晚的。"""
    root = Path(root) if root else PROFILE_ROOT
    now = now or datetime.datetime.now()
    best = None
    for profile in sorted(root.glob("*")):
        leveldb = profile / "Local Storage" / "leveldb"
        if not leveldb.is_dir():
            continue
        for path in sorted(leveldb.glob("*")):
            if not path.is_file():
                continue
            try:
                data = path.read_bytes()
            except OSError:
                continue
            for raw in JWT_RE.findall(data):
                token = raw.decode("ascii", "ignore")
                claims = _claims(token)
                if not claims or claims.get("client_id") not in client_ids:
                    continue
                exp = claims.get("exp")
                if not isinstance(exp, (int, float)):
                    continue
                when = datetime.datetime.fromtimestamp(exp)
                if when <= now:
                    continue
                if best is None or when > best[0]:
                    best = (when, token)
    return best
