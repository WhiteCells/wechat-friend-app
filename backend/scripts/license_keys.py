"""生成 / 查看客户端授权签名密钥。

用法（在 backend 目录下）：

    python scripts/license_keys.py generate          # 生成新的私钥与公钥
    python scripts/license_keys.py public            # 打印当前配置对应的公钥
    python scripts/license_keys.py public --private <base64url 种子>

``public`` 的输出必须写入 ``wechat-friend/src/wechat_friend/licensing.py`` 的
``SERVER_PUBLIC_KEY``，否则客户端会拒绝该服务端的签名。
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey  # noqa: E402
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat  # noqa: E402

from app.core.config import Settings  # noqa: E402
from app.core.signing import (  # noqa: E402
    LicenseSigner,
    b64url_decode,
    b64url_encode,
    generate_keypair,
)


def _print_pair(private_key: str, public_key: str) -> None:
    print(f"APP_LICENSE_SIGNING_PRIVATE_KEY={private_key}")
    print(f"client SERVER_PUBLIC_KEY={public_key}")


def main() -> None:
    parser = argparse.ArgumentParser(description="管理 Ed25519 授权签名密钥")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("generate", help="生成新的密钥对")

    public_parser = sub.add_parser("public", help="打印公钥")
    public_parser.add_argument("--private", help="直接指定 base64url 私钥种子")

    args = parser.parse_args()

    if args.command == "generate":
        _print_pair(*generate_keypair())
        return

    if args.private:
        seed = b64url_decode(args.private)
        if len(seed) != 32:
            parser.error("私钥必须是 32 字节 Ed25519 种子（base64url）")
        public = (
            Ed25519PrivateKey.from_private_bytes(seed)
            .public_key()
            .public_bytes(Encoding.Raw, PublicFormat.Raw)
        )
        print(f"client SERVER_PUBLIC_KEY={b64url_encode(public)}")
        return

    signer = LicenseSigner.from_settings(Settings())
    print(f"key_id={signer.key_id} source={signer.source}")
    print(f"client SERVER_PUBLIC_KEY={signer.public_key_b64url}")


if __name__ == "__main__":
    main()
