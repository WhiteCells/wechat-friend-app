"""把 wechat-friend 打包成 Windows 可执行程序（PyInstaller 构建驱动）。

用法::

    uv run python scripts/build.py
    uv run python scripts/build.py --onefile --skip-tests
    uv run python scripts/build.py --console

脚本本身只依赖 Python 标准库，可在 Windows / macOS / Linux 上运行；
程序本身仍依赖 Windows（Win32 API、uiautomation），因此产物只在 Windows 上生成。
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS_DIR = ROOT / "assets"
BUILD_DIR = ROOT / "build"
DIST_DIR = ROOT / "dist"
ICON_PATH = BUILD_DIR / "app.ico"
SPEC_PATH = ROOT / "wechat-friend.spec"
NAME = "wechat-friend"
DATA_SEPARATOR = ";" if os.name == "nt" else ":"


def log(message: str) -> None:
    print(f"\n==> {message}", flush=True)


def run(command: list[str], *, env: dict[str, str] | None = None) -> None:
    print("$ " + " ".join(command), flush=True)
    try:
        subprocess.run(command, cwd=ROOT, env=env, check=True)
    except subprocess.CalledProcessError as error:
        raise SystemExit(f"命令失败（退出码 {error.returncode}）：{' '.join(command)}") from error


def tool_command(name: str) -> list[str]:
    """优先用虚拟环境里的命令行工具，找不到时退回 ``python -m``。"""
    suffix = ".exe" if sys.platform == "win32" else ""
    executable = Path(sys.executable).parent / f"{name}{suffix}"
    if executable.is_file():
        return [str(executable)]
    return [sys.executable, "-m", name]


def running_instances() -> list[str]:
    """返回正在运行的 wechat-friend 进程（打包时会锁住 .venv 的启动脚本）。"""
    try:
        if sys.platform == "win32":
            result = subprocess.run(
                ["tasklist", "/FI", f"IMAGENAME eq {NAME}.exe", "/FO", "CSV", "/NH"],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
            return [
                line.strip()
                for line in result.stdout.splitlines()
                if NAME in line.lower() and "no tasks" not in line.lower()
            ]
        result = subprocess.run(
            ["pgrep", "-af", NAME],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        return [line for line in result.stdout.splitlines() if "build.py" not in line]
    except OSError:
        return []


def sync_dependencies() -> None:
    uv = shutil.which("uv")
    if uv is None:
        try:
            import PyInstaller  # noqa: F401 - 只做可用性检查
        except ImportError as error:
            raise SystemExit("未找到 uv 或 PyInstaller，请先安装 uv，或执行：pip install pyinstaller") from error
        print("未找到 uv，跳过依赖同步，使用当前 Python 环境。")
        return
    log("同步依赖")
    run([uv, "sync", "--dev"])


def generate_icon() -> None:
    log("生成程序图标")
    env = os.environ.copy()
    env["QT_QPA_PLATFORM"] = "offscreen"
    run([sys.executable, str(ROOT / "scripts" / "make_icon.py")], env=env)


def clean_previous() -> None:
    log("清理旧产物")
    for path in (BUILD_DIR / NAME, DIST_DIR / NAME, DIST_DIR / f"{NAME}.exe", SPEC_PATH):
        if path.is_dir():
            shutil.rmtree(path, ignore_errors=True)
        elif path.exists():
            path.unlink()
    BUILD_DIR.mkdir(parents=True, exist_ok=True)


def pyinstaller_command(*, onefile: bool, console: bool) -> list[str]:
    command = [
        *tool_command("pyinstaller"),
        "--noconfirm",
        "--clean",
        "--name",
        NAME,
        "--paths",
        str(ROOT / "src"),
        "--add-data",
        f"{ASSETS_DIR}{DATA_SEPARATOR}{ASSETS_DIR.name}",
        "--collect-all",
        "rapidocr_onnxruntime",
        "--collect-all",
        "uiautomation",
        "--collect-all",
        "comtypes",
        "--collect-all",
        "cryptography",
        "--exclude-module",
        "onnxruntime.tools",
        "--exclude-module",
        "onnxruntime.quantization",
        "--exclude-module",
        "onnxruntime.transformers",
        "--exclude-module",
        "onnxruntime.datasets",
        "--hidden-import",
        "PySide6.QtSvg",
    ]
    if not console:
        command.append("--windowed")
    if onefile:
        command.append("--onefile")
    if sys.platform == "win32" and ICON_PATH.is_file():
        command.extend(["--icon", str(ICON_PATH)])
    command.append(str(ROOT / "scripts" / "launcher.py"))
    return command


def directory_size(path: Path) -> float:
    if path.is_file():
        return path.stat().st_size / (1024 * 1024)
    total = sum(item.stat().st_size for item in path.rglob("*") if item.is_file())
    return total / (1024 * 1024)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="把 wechat-friend 打包为可执行程序")
    parser.add_argument("--onefile", action="store_true", help="打包成单个 exe（启动较慢）")
    parser.add_argument("--console", action="store_true", help="保留控制台窗口，便于查看启动报错")
    parser.add_argument("--skip-tests", action="store_true", help="跳过 ruff 与 pytest")
    args = parser.parse_args(argv)

    started = time.perf_counter()
    running = running_instances()
    if running:
        raise SystemExit(
            f"检测到 {NAME} 正在运行（{len(running)} 个进程），请先退出程序再打包"
            "（运行中的进程会锁住 .venv 里的启动脚本）。"
        )

    sync_dependencies()

    if not args.skip_tests:
        log("代码检查与测试")
        run([*tool_command("ruff"), "check", "src", "tests", "scripts"])
        run([*tool_command("ruff"), "format", "--check", "src", "tests", "scripts"])
        run([*tool_command("pytest")])

    generate_icon()
    clean_previous()

    log("PyInstaller 打包")
    run(pyinstaller_command(onefile=args.onefile, console=args.console))

    exe = DIST_DIR / f"{NAME}.exe" if args.onefile else DIST_DIR / NAME / f"{NAME}.exe"
    if not exe.is_file():
        raise SystemExit(f"打包失败：未找到 {exe}")

    elapsed = time.perf_counter() - started
    log(f"完成：{exe}（{directory_size(exe if args.onefile else exe.parent):.1f} MB，用时 {elapsed:.0f}s）")
    if not args.onefile:
        print("   screenshot / upload / preview.png 会生成在 exe 同级目录。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
