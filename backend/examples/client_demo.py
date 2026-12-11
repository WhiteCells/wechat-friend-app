#!/usr/bin/env python3
"""Minimal client-side integration demo.

Required flow before the application allows a user to log in:

1. Ask the activation service for the current activation state.
2. Activate / refresh the license token (safe when already bound to this machine).
3. Call the login gate with the short-lived license token and proceed only when
   ``login_allowed`` is true.

Usage:
    uv run python examples/client_demo.py --code LIC-XXXX-XXXX-XXXX
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
import urllib.error
import urllib.request
from typing import Any


def request_json(
    method: str,
    url: str,
    payload: dict[str, Any] | None = None,
    token: str | None = None,
) -> tuple[int, dict[str, Any]]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"

    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        raw_body = error.read().decode("utf-8")
        try:
            body = json.loads(raw_body)
        except json.JSONDecodeError:
            body = {"detail": raw_body or error.reason}
        return error.code, body
    except urllib.error.URLError as error:
        raise SystemExit(f"无法连接授权服务：{error.reason}") from error


def machine_fingerprint() -> str:
    raw = f"{platform.node()}|{platform.machine()}|{platform.system()}"
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24].upper()
    return f"DEMO-{digest}"


def main() -> int:
    parser = argparse.ArgumentParser(description="机器授权服务客户端接入示例")
    parser.add_argument("--code", required=True, help="服务端签发的激活码")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000/api/v1")
    parser.add_argument("--machine-id", default=machine_fingerprint())
    parser.add_argument("--machine-name", default=platform.node() or "演示设备")
    parser.add_argument(
        "--os-info",
        default=f"{platform.system()} {platform.release()} ({platform.machine()})",
    )
    args = parser.parse_args()

    base_url = args.base_url.rstrip("/")
    identity = {"activation_code": args.code, "machine_id": args.machine_id}

    status_code, status_body = request_json("POST", f"{base_url}/client/status", identity)
    print(f"[1/3] 激活状态查询 -> HTTP {status_code}")
    print(json.dumps(status_body, ensure_ascii=False, indent=2))
    if status_code != 200:
        return 1

    activation_payload = {
        "activation_code": args.code,
        "machine_id": args.machine_id,
        "machine_name": args.machine_name,
        "os_info": args.os_info,
    }
    status_code, activation_body = request_json(
        "POST", f"{base_url}/client/activate", activation_payload
    )
    print(f"[2/3] 设备激活/授权刷新 -> HTTP {status_code}")
    masked = dict(activation_body)
    if "license_token" in masked:
        masked["license_token"] = f"{masked['license_token'][:24]}..."
    print(json.dumps(masked, ensure_ascii=False, indent=2))
    if status_code != 200:
        return 1

    status_code, login_body = request_json(
        "POST",
        f"{base_url}/client/login",
        token=activation_body["license_token"],
    )
    print(f"[3/3] 客户端登录前授权校验 -> HTTP {status_code}")
    print(json.dumps(login_body, ensure_ascii=False, indent=2))
    if status_code != 200 or not login_body.get("login_allowed"):
        print("授权未通过，客户端应中止登录。", file=sys.stderr)
        return 1

    print("\n授权通过：客户端现在可以继续执行自己的用户登录流程。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
