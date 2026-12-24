#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Synchronize upstream Antora structure without overwriting curated translations.

- Delete Chinese pages that no longer exist upstream.
- Translate only newly added upstream pages, then apply terminology fixes.
- Copy updated images and Antora config while keeping the Chinese site title/URL.
- Never touch existing translated prose, nav.adoc or partials.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
RESIDUE = re.compile(r"Z{0,2}T(\d+)Z{1,3}")

# Common machine-translation fixes curated for Spring AI terminology.
GLOBAL_TERMS = [
    ("弹簧AI", "Spring AI"),
    ("弹簧 AI", "Spring AI"),
    ("打开AI", "OpenAI"),
    ("亚马逊基岩", "Amazon Bedrock"),
    ("米斯特拉尔 AI", "Mistral AI"),
    ("十一实验室", "ElevenLabs"),
    ("稳定性 AI", "Stability AI"),
    ("变形金刚", "Transformers"),
    ("阿帕奇卡桑德拉", "Apache Cassandra"),
    ("色度", "Chroma"),
    ("沙发底座", "Couchbase"),
    ("宝石火", "GemFire"),
    ("玛丽亚DB", "MariaDB"),
    ("打开搜索", "OpenSearch"),
    ("松果", "Pinecone"),
    ("困惑", "Perplexity"),
    ("金弗", "Jinfer"),
    ("矢量商店", "向量存储"),
    ("矢量存储", "向量存储"),
    ("型号", "模型"),
    ("适度", "内容审核"),
    ("代理商", "Agent"),
    ("聊天内存", "聊天记忆"),
    ("会话内存", "会话记忆"),
    ("Advisor和内存", "Advisor 与记忆"),
    ("流媒体", "流式输出"),
    ("压实", "压缩"),
    ("作家", "写入器"),
    ("核心特点", "核心功能"),
    ("匡威", "Converse"),
]


def list_adocs(base):
    if not os.path.isdir(base):
        return set()
    found = set()
    for dp, _, fns in os.walk(base):
        for fn in fns:
            if fn.endswith(".adoc"):
                found.add(os.path.relpath(os.path.join(dp, fn), base))
    return found


def translate_added(added, src_pages, dst_pages):
    if not added:
        return
    with tempfile.TemporaryDirectory() as tmp:
        tsrc = os.path.join(tmp, "src")
        tdst = os.path.join(tmp, "dst")
        os.makedirs(tsrc, exist_ok=True)
        os.makedirs(tdst, exist_ok=True)
        for rel in added:
            target = os.path.join(tsrc, rel)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            shutil.copy2(os.path.join(src_pages, rel), target)
        env = os.environ.copy()
        env["DOCS_SRC"] = tsrc
        env["DOCS_DST"] = tdst
        env["DOCS_CACHE"] = os.path.join(tmp, "cache.jsonl")
        subprocess.run(
            [sys.executable, os.path.join(SCRIPT_DIR, "translate_docs.py"), "--workers", "4"],
            env=env,
            check=True,
        )
        for rel in added:
            src_out = os.path.join(tdst, rel)
            if not os.path.exists(src_out):
                print("WARN: failed to translate", rel)
                continue
            text = open(src_out, encoding="utf-8").read()
            residue = len(RESIDUE.findall(text))
            text = RESIDUE.sub("", text)
            for a, b in GLOBAL_TERMS:
                text = text.replace(a, b)
            dst_out = os.path.join(dst_pages, rel)
            os.makedirs(os.path.dirname(dst_out), exist_ok=True)
            with open(dst_out, "w", encoding="utf-8") as f:
                f.write(text)
            if residue:
                print(f"WARN: {residue} placeholder markers cleaned in {rel}")


def sync_images(src_root, dst_root):
    src_img = os.path.join(src_root, "modules/ROOT/images")
    dst_img = os.path.join(dst_root, "modules/ROOT/images")
    if os.path.isdir(src_img):
        shutil.copytree(src_img, dst_img, dirs_exist_ok=True)


def sync_config(src_root, dst_root):
    for name in ("antora-playbook.yml", "antora.yml"):
        src = os.path.join(src_root, name)
        dst = os.path.join(dst_root, name)
        if not os.path.exists(src):
            continue
        if not os.path.exists(dst):
            shutil.copy2(src, dst)
            continue
        text = open(dst, encoding="utf-8").read()
        if name == "antora-playbook.yml":
            text = re.sub(r"^  title:.*$", "  title: Spring AI 参考文档（中文）", text, count=1, flags=re.M)
            text = re.sub(r"^  url:.*$", "  url: https://cv12138.github.io/spring-ai-doc-zh", text, count=1, flags=re.M)
        with open(dst, "w", encoding="utf-8") as f:
            f.write(text)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--dst", required=True)
    args = ap.parse_args()

    src_pages = os.path.join(args.src, "modules/ROOT/pages")
    dst_pages = os.path.join(args.dst, "modules/ROOT/pages")
    src_set = list_adocs(src_pages)
    dst_set = list_adocs(dst_pages)

    removed = sorted(dst_set - src_set)
    added = sorted(src_set - dst_set)
    for rel in removed:
        os.remove(os.path.join(dst_pages, rel))
    print(f"Removed {len(removed)} obsolete pages; adding {len(added)} new pages")

    translate_added(added, src_pages, dst_pages)
    sync_images(args.src, args.dst)
    sync_config(args.src, args.dst)
    print("Existing curated translations, nav.adoc and partials were left untouched.")


if __name__ == "__main__":
    main()
