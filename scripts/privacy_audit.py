#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""对外发布前脱敏审计。

扫描仓库文本，检测通用敏感模式：证件号、手机号、邮箱、密钥、token、
本机绝对路径、平台内部标识符。只用 Python 标准库。用法：

    python scripts/privacy_audit.py --root .
    python scripts/privacy_audit.py --root . --patterns patterns.local.json
    python scripts/privacy_audit.py --demo

默认规则只含通用正则，不含任何真实姓名或项目专有词。
项目专有敏感词通过 --patterns 传本地文件（每行一个词，`re:` 前缀表示正则），
该本地文件不应入库，见 .gitignore。
"""
import argparse
import os
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# (规则名, 正则)。均为通用模式，不含真实身份信息。
DEFAULT_RULES = [
    ("id_card", re.compile(r"\b\d{17}[\dXx]\b")),
    ("phone_cn", re.compile(r"\b1[3-9]\d{9}\b")),
    ("email", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
    ("private_key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("api_token", re.compile(r"(?:sk-|ghp_|gho_|AKIA)[A-Za-z0-9_-]{10,}")),
    ("windows_user_path", re.compile(r"[A-Za-z]:[\\/]Users[\\/]", re.I)),
    ("home_path", re.compile(r"(?<![A-Za-z0-9:])(?:/home/|/Users/)[A-Za-z0-9._-]+/")),
    ("session_id", re.compile(r"\bsid_[A-Za-z0-9_]{6,}\b")),
]

SKIP_DIRS = {".git", "__pycache__", ".venv", "node_modules", "dist", "out"}
TEXT_EXT = {
    ".md", ".txt", ".py", ".json", ".yaml", ".yml", ".html", ".htm",
    ".js", ".mjs", ".ts", ".sh", ".bash", ".cfg", ".ini", ".toml", ".rst", ".slide",
}
NO_EXT = {"LICENSE", ".gitignore", ".gitattributes", "Makefile", "Dockerfile"}
MAX_BYTES = 2 * 1024 * 1024


def load_patterns(path):
    """本地私有词表 → [(规则名, 编译正则)]。"""
    rules = []
    with open(path, "r", encoding="utf-8") as f:
        for i, line in enumerate(f, 1):
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            if s.startswith("re:"):
                rules.append(("private_re_%d" % i, re.compile(s[3:])))
            else:
                rules.append(("private_lit_%d" % i, re.compile(re.escape(s))))
    return rules


def iter_files(root):
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in files:
            p = os.path.join(base, name)
            ext = os.path.splitext(name)[1].lower()
            if ext not in TEXT_EXT and name not in NO_EXT:
                continue
            if os.path.getsize(p) > MAX_BYTES:
                continue
            yield p


def scan(root, rules):
    """返回命中列表 [(相对路径, 行号, 规则名, 命中片段)]。"""
    hits = []
    for p in iter_files(root):
        try:
            with open(p, "r", encoding="utf-8") as f:
                lines = f.readlines()
        except (UnicodeDecodeError, OSError):
            continue
        rel = os.path.relpath(p, root).replace(os.sep, "/")
        for no, line in enumerate(lines, 1):
            for name, rx in rules:
                for m in rx.finditer(line):
                    hits.append((rel, no, name, m.group(0)))
    return hits


def mask(s):
    """命中值不原样打印，便于把审计报告本身贴到公开场合。"""
    s = s.replace("\n", " ")
    return (s[:4] + "…") if len(s) > 4 else "…"


def report(hits):
    for rel, no, name, val in hits:
        print("%s:%d [%s] %s" % (rel, no, name, mask(val)))
    print("=== 命中 %d 处 ===" % len(hits))


def demo():
    """自测：干净目录 0 命中；每类规则各命中 1 次；证伪自己。"""
    import tempfile

    with tempfile.TemporaryDirectory() as root:
        clean = os.path.join(root, "clean.md")
        open(clean, "w", encoding="utf-8").write("# 示例\n用相对路径 scripts/run.py 调用。\n")
        assert scan(root, DEFAULT_RULES) == [], "干净目录不该有命中"

        dirty = os.path.join(root, "dirty.md")
        # 样例在运行时拼接构造，源码里不留完整敏感串，保证本仓自身审计 0 命中
        samples = [
            "证件 " + "110101" + "19900101" + "1234",
            "电话 " + "1" + "3" + "800138000",
            "邮箱 " + "someone" + "@" + "example" + ".com",
            "-----BEGIN " + "RSA PRIVATE KEY" + "-----",
            "token " + "ghp_" + "ABCDEFGHIJKLMNOPQRST",
            "路径 " + "C:" + "/Users/" + "demo/project",
            "路径 " + "/home/" + "demo/project",
            "标识 " + "sid_" + "my0tlaz7_1eml6ys3",
            "内部代号FooBar 项目-编号123",
        ]
        open(dirty, "w", encoding="utf-8").write("\n".join(samples) + "\n")
        hits = scan(root, DEFAULT_RULES)
        names = {h[2] for h in hits}
        assert names == {n for n, _ in DEFAULT_RULES}, "规则覆盖不全: %s" % names
        assert len(hits) == len(DEFAULT_RULES), "命中数异常: %d" % len(hits)

        # 私有词表放在扫描范围之外，避免词表文件自身被计入命中
        with tempfile.TemporaryDirectory() as aux:
            pat = os.path.join(aux, "pat.txt")
            open(pat, "w", encoding="utf-8").write("# 本地词表\n内部代号FooBar\nre:项目[-_]?编号\\d+\n")
            extra = load_patterns(pat)
            assert len(extra) == 2, "私有词表解析异常"
            with_extra = scan(root, DEFAULT_RULES + extra)
            assert len(with_extra) == len(DEFAULT_RULES) + 2, "私有词表命中数异常: %d" % len(with_extra)

        report(hits)
        print("=== 自测通过：%d 类默认规则全部命中，干净目录 0 命中，私有词表可用 ===" % len(DEFAULT_RULES))
    return 0


def main():
    ap = argparse.ArgumentParser(description="对外发布前脱敏审计")
    ap.add_argument("--root", default=".", help="仓库根目录")
    ap.add_argument("--patterns", help="本地私有词表（不入库）")
    ap.add_argument("--demo", action="store_true", help="跑内置自测")
    args = ap.parse_args()
    if args.demo:
        return demo()
    rules = list(DEFAULT_RULES)
    if args.patterns:
        rules += load_patterns(args.patterns)
    hits = scan(args.root, rules)
    report(hits)
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main())
