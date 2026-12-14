#!/usr/bin/env python3
"""Minimal client-side integration demo.

Required flow before the application allows a user to log in:

1. Ask the activation service for the current activation state.
2. Activate / refresh the license token (safe when already bound to this machine).
3. Call the login gate with the short-lived license token and proceed only when
   ``login_allowed`` is true.

Every response carries an Ed25519 ``proof``. A real client must verify it with the
public key compiled into the application; otherwise a fake server returning
plausible JSON would be enough to pass.

Usage:
    uv run python examples/client_demo.py --code LIC-XXXX-XXXX-XXXX
    uv run python examples/client_demo.py --code LIC-XXXX-XXXX-XXXX --public-key <base64url>
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import platform
import secrets
import sys
import time
import urllib.error
import urllib.request
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

# 开发环境默认公钥（由默认 APP_LICENSE_TOKEN_SECRET 派生）。
# 生产环境请用 backend/scripts/license_keys.py 生成密钥并替换此常量。
DEV_PUBLIC_KEY = "q7dOJQV_fjMeL2mZrIOhlwNNAtFMJbeFhL_MCCkR33w"


def b64url_decode(text: str) -> bytes:
    padding = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + padding)


def canonical_json(value: dict[str, Any]) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def verify_proof(
    body: dict[str, Any],
    public_key: Ed25519PublicKey,
    *,
    kind: str,
    code: str,
    machine_id: str,
    nonce: str,
) -> dict[str, Any]:
    proof = body.get("proof")
    if not isinstance(proof, dict):
        raise SystemExit("响应缺少签名证明，拒绝通过（可能是伪造的服务端）")
    payload = proof["payload"]
    try:
        public_key.verify(b64url_decode(proof["signature"]), canonical_json(payload))
    except InvalidSignature:
        raise SystemExit("签名校验失败，拒绝通过（可能是伪造的服务端）") from None
    now = int(time.time())
    if payload.get("kind") != kind or payload.get("nonce") != nonce:
        raise SystemExit("签名文档与本次请求不匹配（疑似重放）")
    if payload.get("activation_code") != code or payload.get("machine_id") != machine_id:
        raise SystemExit("签名文档绑定的激活码/设备不一致")
    if int(payload.get("exp", 0)) < now or int(payload.get("iat", 0)) > now + 60:
        raise SystemExit("签名文档已过期或时间异常")
    print(f"      签名校验通过（key_id={proof.get('key_id')}）")
    return payload["decision"]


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
    parser.add_argument("--public-key", default=DEV_PUBLIC_KEY, help="服务端签名公钥（base64url）")
    args = parser.parse_args()

    try:
        public_key = Ed25519PublicKey.from_public_bytes(b64url_decode(args.public_key))
    except ValueError as error:
        raise SystemExit(f"公钥无效：{error}") from error

    code = args.code.strip().upper()
    base_url = args.base_url.rstrip("/")
    nonce = secrets.token_urlsafe(32)

    status_code, status_body = request_json(
        "POST",
        f"{base_url}/client/status",
        {"activation_code": code, "machine_id": args.machine_id, "client_nonce": nonce},
    )
    print(f"[1/3] 激活状态查询 -> HTTP {status_code}")
    print(json.dumps(status_body, ensure_ascii=False, indent=2))
    if status_code != 200:
        return 1
    status = verify_proof(
        status_body,
        public_key,
        kind="status",
        code=code,
        machine_id=args.machine_id,
        nonce=nonce,
    )

    activation_payload = {
        "activation_code": code,
        "machine_id": args.machine_id,
        "machine_name": args.machine_name,
        "os_info": args.os_info,
        "client_nonce": nonce,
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
    activation = verify_proof(
        activation_body,
        public_key,
        kind="activate",
        code=code,
        machine_id=args.machine_id,
        nonce=nonce,
    )
    token = activation_body["license_token"]
    digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
    if activation.get("license_token_sha256") != digest:
        print("授权凭证与签名内容不一致，拒绝通过。", file=sys.stderr)
        return 1

    status_code, login_body = request_json(
        "POST",
        f"{base_url}/client/login",
        {"client_nonce": nonce},
        token=token,
    )
    print(f"[3/3] 客户端登录前授权校验 -> HTTP {status_code}")
    print(json.dumps(login_body, ensure_ascii=False, indent=2))
    if status_code != 200:
        print("授权未通过，客户端应中止登录。", file=sys.stderr)
        return 1
    login = verify_proof(
        login_body,
        public_key,
        kind="login",
        code=code,
        machine_id=args.machine_id,
        nonce=nonce,
    )

    print(f"\n状态：{status.get('status')}；登录放行：{login.get('login_allowed')}")
    print("授权通过：客户端现在可以继续执行自己的用户登录流程。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
