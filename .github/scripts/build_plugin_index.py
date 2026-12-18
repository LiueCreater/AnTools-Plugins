#!/usr/bin/env python3
"""AnTools-Plugins 索引生成器。

扫描仓库根目录下的插件目录 <包名>/，校验 zip 与包内 basic.txt，
生成每个插件目录的 plugin.json，以及根目录的 index.json。

唯一真源是 zip 内的 basic.txt / README.md，plugin.json 与 index.json 都是派生物，
不要手改，Action 每次都会覆盖。
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BEIJING = timezone(timedelta(hours=8))

MAX_ZIP_BYTES = 40 * 1024 * 1024
MAX_FILES = 400
MAX_FILE_BYTES = 30 * 1024 * 1024
MAX_ICON_BYTES = 2 * 1024 * 1024

SKIP_DIRS = {"schema", "docs", "node_modules"}

PKG_RE = re.compile(r"^[a-z][a-z0-9_]*(\.[a-z0-9_-]+)+$")
VER_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*$")

REQUIRED_FIELDS = ("name", "short", "package", "desc", "brief")
FIELD_LIMITS = {"name": 40, "short": 10, "desc": 600, "brief": 15, "author": 40}

KNOWN_PERMISSIONS = {
    "share", "ui.openExternal", "launch.app", "camera", "mic",
    "file.limited", "file.full", "clipboard.read", "sysinfo", "device.info",
    "notification", "clipboard.write", "ui.toast", "automation", "overlay",
    "accessibility", "cache", "hub", "launch.plugin", "location", "motion",
    "webview", "download", "background", "media.mux",
}

FORBIDDEN_NAMES = {"antools.js"}
FORBIDDEN_SUFFIXES = (".jks", ".keystore", ".apk", ".aab")

errors: list[str] = []
warnings: list[str] = []


def fail(msg: str) -> None:
    errors.append(msg)


def warn(msg: str) -> None:
    warnings.append(msg)


def version_key(version: str) -> tuple:
    key: list[tuple] = []
    for part in re.split(r"[._-]", version.lower()):
        match = re.match(r"^(\d+)(.*)$", part)
        if match:
            key.append((0, int(match.group(1)), match.group(2)))
        else:
            key.append((1, 0, part))
    return tuple(key)


def as_beijing(moment: datetime) -> str:
    return moment.astimezone(BEIJING).isoformat(timespec="seconds")


def git_time(args: list[str], fallback: datetime) -> str:
    try:
        out = subprocess.run(
            ["git", *args], cwd=ROOT, capture_output=True, text=True, check=True
        ).stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return as_beijing(fallback)
    if not out:
        return as_beijing(fallback)
    try:
        moment = datetime.fromisoformat(out.splitlines()[0])
    except ValueError:
        return as_beijing(fallback)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return as_beijing(moment)


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def split_permissions(text: str) -> list[str]:
    parts: list[str] = []
    depth = 0
    current: list[str] = []
    for ch in text:
        if ch == '[':
            depth += 1
            current.append(ch)
        elif ch == ']':
            depth = max(0, depth - 1)
            current.append(ch)
        elif ch in ',，' and depth == 0:
            item = ''.join(current).strip()
            if item:
                parts.append(item)
            current = []
        else:
            current.append(ch)
    tail = ''.join(current).strip()
    if tail:
        parts.append(tail)
    return parts


def parse_manifest(text: str, label: str) -> dict:
    data: dict[str, str] = {}
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if ":" in line:
            key, value = line.split(":", 1)
        elif "：" in line:
            key, value = line.split("：", 1)
        else:
            warn(f"{label}:{lineno} 不是「键: 值」格式，已忽略：{line[:40]}")
            continue
        key = key.strip()
        value = value.strip()
        if not key:
            continue
        if key in data:
            warn(f"{label}:{lineno} 字段 {key} 重复，保留第一次出现的值")
            continue
        data[key] = value
    return data


def zip_entries(names: list[str]) -> list[str]:
    """去掉统一的顶层文件夹前缀（GitHub 打包的 repo-main/ 之类）。"""
    cleaned = [n.replace("\\", "/") for n in names]
    tops = {n.split("/", 1)[0] for n in cleaned if n}
    if len(tops) == 1:
        top = next(iter(tops))
        if all(n == top or n.startswith(top + "/") for n in cleaned) and any(
            n != top for n in cleaned
        ):
            stripped = [n[len(top) + 1 :] for n in cleaned if n.startswith(top + "/")]
            if stripped:
                return stripped
    return cleaned


def inspect_zip(path: Path, pkg: str, version: str, label: str) -> dict | None:
    size = path.stat().st_size
    if size > MAX_ZIP_BYTES:
        fail(f"{label}: 包体积 {size} 字节，超过 40MB 上限")
        return None
    try:
        with zipfile.ZipFile(path) as archive:
            bad = archive.testzip()
            if bad:
                fail(f"{label}: 压缩包内 {bad} 校验失败，zip 可能已损坏")
                return None
            infos = [i for i in archive.infolist() if not i.is_dir()]
            if len(infos) > MAX_FILES:
                fail(f"{label}: 文件数 {len(infos)} 超过 {MAX_FILES} 上限")
                return None
            names: list[str] = []
            for info in infos:
                name = info.filename.replace("\\", "/")
                if name.startswith("/") or ".." in name.split("/"):
                    fail(f"{label}: 包含非法路径 {name}")
                    return None
                if any(seg.lower() == "__macosx" for seg in name.split("/")):
                    fail(f"{label}: 包含 __MACOSX 目录（请在 macOS 上重新压缩）")
                    return None
                if info.file_size > MAX_FILE_BYTES:
                    fail(f"{label}: {name} 单文件超过 30MB")
                    return None
                base = name.rsplit("/", 1)[-1].lower()
                if base in FORBIDDEN_NAMES:
                    fail(f"{label}: 不要打包 antools.js，宿主安装时会自动注入")
                    return None
                if name.lower().endswith(FORBIDDEN_SUFFIXES):
                    fail(f"{label}: 不允许提交签名或安装包（{name}）")
                    return None
                names.append(name)

            stripped = zip_entries(names)
            manifest_name = None
            for candidate in ("basic.txt", "basis.txt"):
                if candidate in stripped:
                    manifest_name = candidate
                    break
            if manifest_name is None:
                fail(f"{label}: 根目录缺少 basic.txt（或 basis.txt）")
                return None
            manifest = parse_manifest(
                archive.read(manifest_name).decode("utf-8-sig", "replace"),
                f"{label}:{manifest_name}",
            )

            readme = next((n for n in stripped if n.lower() == "readme.md"), None)
            if readme is None:
                fail(f"{label}: 缺少 README.md")
                return None

            entry = manifest.get("entry") or "ui/index.html"
            if entry not in stripped:
                fail(f"{label}: 入口页 {entry} 不存在")
                return None

            settings = manifest.get("settings")
            if settings and settings not in stripped:
                fail(f"{label}: 设置页 {settings} 不存在")
                return None

            icon = manifest.get("icon")
            if icon:
                if icon not in stripped:
                    fail(f"{label}: 图标 {icon} 不存在")
                    return None
                if archive.getinfo(icon).file_size > MAX_ICON_BYTES:
                    fail(f"{label}: 图标 {icon} 超过 2MB")
                    return None

            for field in REQUIRED_FIELDS:
                if not manifest.get(field):
                    fail(f"{label}: basic.txt 缺少必填字段 {field}")
            if errors:
                return None

            if manifest["package"] != pkg:
                fail(
                    f"{label}: basic.txt 的 package（{manifest['package']}）"
                    f"与目录名（{pkg}）不一致"
                )
                return None

            declared = manifest.get("version") or "1.0"
            if declared != version:
                fail(
                    f"{label}: basic.txt 的 version（{declared}）"
                    f"与文件名里的版本（{version}）不一致"
                )
                return None

            for field, limit in FIELD_LIMITS.items():
                value = manifest.get(field)
                if value and len(value) > limit:
                    fail(f"{label}: {field} 超过 {limit} 字（当前 {len(value)} 字）")

            permissions = split_permissions(manifest.get("permissions", ""))
            for perm in permissions:
                bare = perm.split("[", 1)[0]
                if perm.startswith("net[") or bare in KNOWN_PERMISSIONS:
                    continue
                warn(f"{label}: 权限 {perm} 不在已知清单内，请确认拼写")

            min_api_raw = manifest.get("minApi") or "24"
            if not min_api_raw.isdigit():
                fail(f"{label}: minApi 必须是整数")
                min_api_raw = "24"

            return {
                "version": version,
                "zip": path.name,
                "size": size,
                "sha256": sha256_of(path),
                "manifest": manifest,
                "permissions": permissions,
                "minApi": int(min_api_raw),
                "type": manifest.get("type") or "tool",
            }
    except zipfile.BadZipFile:
        fail(f"{label}: 不是合法的 zip")
        return None


def build_plugin(directory: Path) -> dict | None:
    pkg = directory.name
    label = pkg
    if not PKG_RE.match(pkg):
        fail(f"{label}: 目录名不是合法包名（小写、点分、只允许 a-z 0-9 . _ -）")
        return None
    if len(pkg) > 60:
        fail(f"{label}: 包名超过 60 字符")
        return None
    if pkg.startswith("com.antools.harness"):
        fail(f"{label}: 包名不允许以 com.antools.harness 开头")
        return None

    zips = sorted(p for p in directory.iterdir() if p.is_file() and p.suffix.lower() == ".zip")
    if not zips:
        warn(f"{label}: 目录里没有 zip，已跳过")
        return None

    for item in directory.iterdir():
        if item.is_dir():
            warn(f"{label}: 目录里不应有子目录 {item.name}")
            continue
        if item.name in {"plugin.json", "README.md", "LICENSE", ".keep"}:
            continue
        if item.name.lower().startswith("license"):
            continue
        if item.suffix.lower() == ".zip":
            continue
        warn(f"{label}: 忽略未识别的文件 {item.name}")

    versions: list[dict] = []
    seen: set[str] = set()
    for path in zips:
        if path.name != path.name.lower():
            fail(f"{label}: {path.name} 必须全部小写（只允许英文、数字、.、-、_）")
            continue
        match = re.match(r"^(?P<pkg>.+)-(?P<ver>[^-]+)\.zip$", path.name, re.IGNORECASE)
        if not match:
            fail(f"{label}: {path.name} 不符合「<包名>-<版本名>.zip」")
            continue
        if match.group("pkg") != pkg:
            fail(f"{label}: {path.name} 的包名部分与目录名不一致")
            continue
        version = match.group("ver")
        if not VER_RE.match(version):
            fail(f"{label}: {path.name} 的版本名只允许 a-z 0-9 . - _")
            continue
        if version in seen:
            fail(f"{label}: 版本 {version} 出现多次")
            continue
        seen.add(version)
        info = inspect_zip(path, pkg, version, f"{label}/{path.name}")
        if info is None:
            continue
        info["updatetime"] = git_time(
            ["log", "-1", "--format=%cI", "--", str(path.relative_to(ROOT))],
            datetime.fromtimestamp(path.stat().st_mtime, tz=BEIJING),
        )
        versions.append(info)

    if not versions:
        return None

    versions.sort(key=lambda v: (version_key(v["version"]), v["updatetime"]), reverse=True)
    latest = versions[0]
    manifest = latest["manifest"]

    previous_upload = None
    existing = directory / "plugin.json"
    if existing.exists():
        try:
            previous_upload = json.loads(existing.read_text("utf-8")).get("uploadtime")
        except (json.JSONDecodeError, OSError):
            previous_upload = None

    uploadtime = git_time(
        [
            "log",
            "--reverse",
            "--diff-filter=A",
            "--format=%cI",
            "--",
            f"{directory.relative_to(ROOT).as_posix()}/*.zip",
        ],
        datetime.fromtimestamp(directory.stat().st_mtime, tz=BEIJING),
    )
    if previous_upload:
        try:
            if datetime.fromisoformat(previous_upload) < datetime.fromisoformat(uploadtime):
                uploadtime = as_beijing(datetime.fromisoformat(previous_upload))
        except ValueError:
            pass

    payload = {
        "schema": 1,
        "name": manifest["name"],
        "short": manifest.get("short", ""),
        "package": pkg,
        "version": latest["version"],
        "desc": manifest.get("desc", ""),
        "brief": manifest.get("brief", ""),
        "author": manifest.get("author", ""),
        "type": manifest.get("type") or "tool",
        "icon": manifest.get("icon", ""),
        "entry": manifest.get("entry") or "ui/index.html",
        "permissions": latest["permissions"],
        "minApi": latest["minApi"],
        "accept": manifest.get("accept", ""),
        "zip": latest["zip"],
        "size": latest["size"],
        "sha256": latest["sha256"],
        "uploadtime": uploadtime,
        "updatetime": latest["updatetime"],
        "versions": [
            {
                "version": v["version"],
                "zip": v["zip"],
                "size": v["size"],
                "sha256": v["sha256"],
                "updatetime": v["updatetime"],
            }
            for v in versions
        ],
    }
    return payload


def write_json(path: Path, data) -> bool:
    text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    if path.exists() and path.read_text("utf-8") == text:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return True


def main() -> int:
    if not (ROOT / ".git").exists():
        print("警告：没有找到 .git，时间戳会回退到文件修改时间", file=sys.stderr)

    directories = sorted(
        p
        for p in ROOT.iterdir()
        if p.is_dir()
        and not p.name.startswith(".")
        and p.name not in SKIP_DIRS
    )

    plugins: list[dict] = []
    changed: list[str] = []

    for directory in directories:
        if not any(f.suffix.lower() == ".zip" for f in directory.iterdir() if f.is_file()):
            continue
        payload = build_plugin(directory)
        if payload is None:
            continue
        plugins.append(payload)
        if write_json(directory / "plugin.json", payload):
            changed.append(f"{directory.name}/plugin.json")

    plugins.sort(key=lambda p: (p["updatetime"], p["package"]), reverse=True)
    index = [
        {"name": p["name"], "author": p["author"], "package": p["package"]} for p in plugins
    ]
    if write_json(ROOT / "index.json", index):
        changed.append("index.json")

    for warning in warnings:
        print(f"::warning::{warning}")
    for error in errors:
        print(f"::error::{error}")

    print(f"插件 {len(plugins)} 个，更新文件 {len(changed)} 个")
    for path in changed:
        print(f"  - {path}")
    if errors:
        print(f"校验失败：{len(errors)} 个问题，未提交任何索引", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())