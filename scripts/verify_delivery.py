#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""清单驱动的确定性交付校验。

输入一份 JSON 清单，逐条执行纯函数规则，输出逐条结果与退出码。
只用 Python 标准库。用法：

    python scripts/verify_delivery.py --manifest my-manifest.json
    python scripts/verify_delivery.py --demo

清单格式见 examples/manifest.example.json。
"""
import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
import zipfile

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


# ---------- 纯函数规则：每个返回 (ok: bool, detail: str) ----------

def _resolve(root, path):
    """把清单里的相对路径解析到 root 下，禁止越界。"""
    base = os.path.abspath(root)
    target = os.path.abspath(os.path.join(base, path))
    if os.path.commonpath([base, target]) != base:
        raise ValueError("路径越出 root: %s" % path)
    return target


def _read(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def check_exists(root, rule):
    p = _resolve(root, rule["path"])
    ok = os.path.exists(p)
    return ok, "存在=%s %s" % (ok, rule["path"])


def check_contains(root, rule):
    p = _resolve(root, rule["path"])
    if not os.path.exists(p):
        return False, "文件缺失 %s" % rule["path"]
    text = _read(p)
    ok = rule["text"] in text
    return ok, "包含 %r : %s" % (rule["text"], ok)


def check_forbid(root, rule):
    p = _resolve(root, rule["path"])
    if not os.path.exists(p):
        return False, "文件缺失 %s" % rule["path"]
    text = _read(p)
    ok = rule["text"] not in text
    return ok, "禁止 %r : %s" % (rule["text"], ok)


def check_count(root, rule):
    p = _resolve(root, rule["path"])
    if not os.path.exists(p):
        return False, "文件缺失 %s" % rule["path"]
    n = _read(p).count(rule["text"])
    lo = rule.get("min", 0)
    hi = rule.get("max", float("inf"))
    ok = lo <= n <= hi
    return ok, "%r 出现 %d 次，要求 [%s, %s]" % (rule["text"], n, lo, hi)


def check_linecount(root, rule):
    p = _resolve(root, rule["path"])
    if not os.path.exists(p):
        return False, "文件缺失 %s" % rule["path"]
    n = len(_read(p).splitlines())
    lo = rule.get("min", 0)
    hi = rule.get("max", float("inf"))
    ok = lo <= n <= hi
    return ok, "行数 %d，要求 [%s, %s]" % (n, lo, hi)


def check_same_bytes(root, rule):
    a, b = _resolve(root, rule["a"]), _resolve(root, rule["b"])
    if not (os.path.exists(a) and os.path.exists(b)):
        return False, "副本缺失 %s 或 %s" % (rule["a"], rule["b"])
    ha = hashlib.md5(open(a, "rb").read()).hexdigest()
    hb = hashlib.md5(open(b, "rb").read()).hexdigest()
    return ha == hb, "md5 %s / %s" % (ha[:8], hb[:8])


def check_dir(root, rule):
    p = _resolve(root, rule["path"])
    if not os.path.isdir(p):
        return False, "目录缺失 %s" % rule["path"]
    names = [n for n in os.listdir(p) if os.path.isfile(os.path.join(p, n))]
    lo = rule.get("min_files", 0)
    ok = len(names) >= lo
    return ok, "文件数 %d，要求 >= %d" % (len(names), lo)


def check_zipcount(root, rule):
    p = _resolve(root, rule["path"])
    if not os.path.exists(p):
        return False, "文件缺失 %s" % rule["path"]
    with zipfile.ZipFile(p) as z:
        n = len([x for x in z.namelist() if re.search(rule["pattern"], x)])
    want = rule["count"]
    return n == want, "匹配 %s 的条目 %d，要求 %d" % (rule["pattern"], n, want)


RULES = {
    "exists": check_exists,
    "contains": check_contains,
    "forbid": check_forbid,
    "count": check_count,
    "linecount": check_linecount,
    "same_bytes": check_same_bytes,
    "dir": check_dir,
    "zipcount": check_zipcount,
}


def run(root, rules):
    """执行全部规则，返回 (results, all_ok)。"""
    results = []
    for i, rule in enumerate(rules, 1):
        name = rule.get("name") or rule.get("type")
        fn = RULES.get(rule.get("type"))
        if fn is None:
            results.append((False, name, "未知规则类型 %s" % rule.get("type")))
            continue
        try:
            ok, detail = fn(root, rule)
        except Exception as exc:  # 规则执行异常当作失败，不静默吞掉
            ok, detail = False, "规则异常: %s" % exc
        results.append((ok, name, detail))
    return results, all(ok for ok, _, _ in results)


def report(results):
    for i, (ok, name, detail) in enumerate(results, 1):
        print("[%s] %02d %s — %s" % ("OK" if ok else "FAIL", i, name, detail))
    print("=== %d/%d 通过 ===" % (sum(1 for ok, _, _ in results if ok), len(results)))


def demo():
    """自测：覆盖每种规则类型，并证伪自己（失败规则必须返回 False）。"""
    with tempfile.TemporaryDirectory() as root:
        def w(rel, text):
            p = os.path.join(root, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, "w", encoding="utf-8").write(text)

        w("docs/a.md", "alpha\nbeta\nalpha\n")
        w("docs/b.md", "beta\n")
        w("out/copy.md", "alpha\nbeta\nalpha\n")
        os.makedirs(os.path.join(root, "empty"), exist_ok=True)

        zpath = os.path.join(root, "deck.zip")
        with zipfile.ZipFile(zpath, "w") as z:
            for n in ("ppt/slides/slide1.xml", "ppt/slides/slide2.xml"):
                z.writestr(n, "x")

        rules = [
            {"type": "exists", "name": "存在", "path": "docs/a.md"},
            {"type": "contains", "name": "包含", "path": "docs/a.md", "text": "alpha"},
            {"type": "forbid", "name": "禁止", "path": "docs/a.md", "text": "gamma"},
            {"type": "count", "name": "计数", "path": "docs/a.md", "text": "alpha", "min": 2, "max": 2},
            {"type": "linecount", "name": "行数", "path": "docs/a.md", "min": 3, "max": 3},
            {"type": "same_bytes", "name": "副本一致", "a": "docs/a.md", "b": "out/copy.md"},
            {"type": "dir", "name": "目录", "path": "docs", "min_files": 2},
            {"type": "zipcount", "name": "页数", "path": "deck.zip",
             "pattern": r"ppt/slides/slide\d+\.xml$", "count": 2},
        ]
        results, ok = run(root, rules)
        report(results)
        assert ok, "自测应全绿"
        assert len(results) == len(RULES), "自测未覆盖全部规则类型"

        # 证伪：确实不成立的规则必须判 FAIL
        bad = [
            {"type": "exists", "name": "缺失文件", "path": "docs/nope.md"},
            {"type": "contains", "name": "缺文本", "path": "docs/a.md", "text": "gamma"},
            {"type": "forbid", "name": "含禁止词", "path": "docs/a.md", "text": "alpha"},
            {"type": "count", "name": "计数越界", "path": "docs/a.md", "text": "alpha", "max": 1},
            {"type": "linecount", "name": "行数越界", "path": "docs/a.md", "min": 99},
            {"type": "same_bytes", "name": "副本不一致", "a": "docs/a.md", "b": "docs/b.md"},
            {"type": "dir", "name": "目录文件不足", "path": "empty", "min_files": 1},
            {"type": "zipcount", "name": "页数不符", "path": "deck.zip",
             "pattern": r"ppt/slides/slide\d+\.xml$", "count": 3},
            {"type": "unknown", "name": "未知类型"},
        ]
        bad_results, bad_ok = run(root, bad)
        assert not bad_ok and all(not x[0] for x in bad_results), "负例必须全部判 FAIL"
        try:
            _resolve(root, "../escape")
            raise AssertionError("路径越界未被拦截")
        except ValueError:
            pass
        print("=== 自测通过：%d 类规则，%d 条负例全部正确判 FAIL ===" % (len(RULES), len(bad)))
    return 0


def main():
    ap = argparse.ArgumentParser(description="清单驱动的确定性交付校验")
    ap.add_argument("--manifest", help="JSON 清单路径")
    ap.add_argument("--root", help="覆盖清单里的 root")
    ap.add_argument("--demo", action="store_true", help="跑内置自测")
    args = ap.parse_args()
    if args.demo:
        return demo()
    if not args.manifest:
        ap.error("需要 --manifest 或 --demo")
    with open(args.manifest, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    root = args.root or cfg.get("root", os.path.dirname(os.path.abspath(args.manifest)))
    rules = cfg.get("rules", [])
    if not rules:
        print("清单里没有规则")
        return 1
    results, ok = run(root, rules)
    report(results)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
