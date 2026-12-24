#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""AsciiDoc-aware Chinese translator for the official Spring AI reference docs.

Only prose, headings, list items and table cells are translated. All AsciiDoc
structure (code blocks, directives, xrefs, images, attributes, inline code)
is preserved verbatim.
"""
import argparse
import concurrent.futures
import hashlib
import json
import os
import re
import threading
import time
from collections import defaultdict

import requests

SRC = os.environ.get("DOCS_SRC", "/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1da3-f815ab337000/spring-ai-official/spring-ai-docs/src/main/antora")
DST = os.environ.get("DOCS_DST", "/workspace/spring-ai-doc-zh/spring-ai-docs/src/main/antora")
CACHE = os.environ.get("DOCS_CACHE", "/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1da3-f815ab337000/translation_cache_v2.jsonl")
API = "https://translate.googleapis.com/translate_a/single"

FENCES = {"----", "....", "++++", "--", "____", "****"}
SKIP_PREFIX = (
    "//", "include::", "image::", "video::", "audio::", "ifdef::", "ifndef::",
    "endif::", "ifeval::", "anchor:", "kbd:", "btn:", "menu:", "icon:",
)
ADMONITION = re.compile(r"^([A-Z]{3,9}):\s+(.*)$")
HEADING = re.compile(r"^(={1,5})\s+(.*)$")
BLOCK_TITLE = re.compile(r"^(\.)([^\s.].*)$")
LIST_ITEM = re.compile(r"^(\s*(?:[*\-]{1,4}|\d+\.|\.)\s+)(.*)$")
CELL = re.compile(r"^(\s*\|+\s*)(.*)$")
ATTR_DEF = re.compile(r"^:[!a-zA-Z0-9_-]+:")
ATTR_LINE = re.compile(r"^\[.*\]$")
ANCHOR = re.compile(r"^\[\[.*\]\]$|^\[#[^\]]+\]$")
MACRO = re.compile(r"((?:xref|link|https?|ftp|mailto|image|video|audio|javadoc|spring-javadoc|api|source):[^\s\[\]]+\[([^\]]*)\])")
INLINE_CODE = re.compile(r"(`+)([^`]+?)\1")
BRACE_ATTR = re.compile(r"\{[a-zA-Z0-9_.-]+\}")
HTML_TAG = re.compile(r"</?[a-zA-Z][^>]*>")
PLAIN_URL = re.compile(r"https?://[^\s\[\]<>)]+")
UI_MACRO = re.compile(r"\b(?:kbd|btn|menu|icon|pass|footnote):\[[^\]]*\]")

# Glossary: keep identifiers in English, translate established concepts consistently.
TERMS = [
    (r"\bSpring AI\b", "Spring AI"),
    (r"\bSpring Boot\b", "Spring Boot"),
    (r"\bSpring Framework\b", "Spring Framework"),
    (r"\bChatClient\b", "ChatClient"),
    (r"\bChatModel\b", "ChatModel"),
    (r"\bEmbeddingModel\b", "EmbeddingModel"),
    (r"\bImageModel\b", "ImageModel"),
    (r"\bAudioModel\b", "AudioModel"),
    (r"\bModerationModel\b", "ModerationModel"),
    (r"\bStreamingChatModel\b", "StreamingChatModel"),
    (r"\bAdvisor\b", "Advisor"),
    (r"\bAdvisors\b", "Advisor"),
    (r"\bToolCallback\b", "ToolCallback"),
    (r"\bToolCallingAdvisor\b", "ToolCallingAdvisor"),
    (r"\bMCP\b", "MCP"),
    (r"\bRAG\b", "RAG"),
    (r"\bLLM[s]?\b", "大语言模型"),
    (r"\bAI\b", "AI"),
    (r"\bAPI[s]?\b", "API"),
    (r"\bSDK\b", "SDK"),
    (r"\bBOM\b", "BOM"),
    (r"\bJSON\b", "JSON"),
    (r"\bHTTP\b", "HTTP"),
    (r"\bSSE\b", "SSE"),
    (r"\bSTDIO\b", "STDIO"),
    (r"\bXML\b", "XML"),
    (r"\bSQL\b", "SQL"),
    (r"\bJDBC\b", "JDBC"),
    (r"\bUUID\b", "UUID"),
    (r"\bDTO\b", "DTO"),
    (r"\bPOJO\b", "POJO"),
    (r"\bToken[s]?\b", "Token"),
    (r"\bOpenAI\b", "OpenAI"),
    (r"\bAnthropic\b", "Anthropic"),
    (r"\bAzure\b", "Azure"),
    (r"\bGoogle\b", "Google"),
    (r"\bBedrock\b", "Bedrock"),
    (r"\bOllama\b", "Ollama"),
    (r"\bDeepSeek\b", "DeepSeek"),
    (r"\bMistral\b", "Mistral"),
    (r"\bVertex AI\b", "Vertex AI"),
    (r"\bGemini\b", "Gemini"),
    (r"\bClaude\b", "Claude"),
    (r"\bDocker\b", "Docker"),
    (r"\bKubernetes\b", "Kubernetes"),
    (r"\bMaven\b", "Maven"),
    (r"\bGradle\b", "Gradle"),
    (r"\bJava\b", "Java"),
    (r"\bKotlin\b", "Kotlin"),
    (r"\bPostgreSQL\b", "PostgreSQL"),
    (r"\bRedis\b", "Redis"),
    (r"\bMongoDB\b", "MongoDB"),
    (r"\bElasticsearch\b", "Elasticsearch"),
    (r"\bNeo4j\b", "Neo4j"),
    (r"\bPinecone\b", "Pinecone"),
    (r"\bQdrant\b", "Qdrant"),
    (r"\bMilvus\b", "Milvus"),
    (r"\bChroma\b", "Chroma"),
    (r"\bWeaviate\b", "Weaviate"),
    (r"\bTestcontainers\b", "Testcontainers"),
    (r"\bJUnit\b", "JUnit"),
    (r"\bGitHub\b", "GitHub"),
    (r"\bAntora\b", "Antora"),
    (r"\bAsciiDoc\b", "AsciiDoc"),
    (r"\bJavadoc\b", "Javadoc"),
    (r"\bWebClient\b", "WebClient"),
    (r"\bRestClient\b", "RestClient"),
    (r"\bvector stores?\b", "向量存储"),
    (r"\bchat models?\b", "聊天模型"),
    (r"\bembedding models?\b", "嵌入模型"),
    (r"\bimage models?\b", "图像模型"),
    (r"\btext-to-speech\b", "文本转语音"),
    (r"\btool calling\b", "工具调用"),
    (r"\bfunction calling\b", "函数调用"),
    (r"\bstructured output\b", "结构化输出"),
    (r"\bretrieval augmented generation\b", "检索增强生成（RAG）"),
    (r"\bmodel context protocol\b", "模型上下文协议（MCP）"),
    (r"\bsession memory\b", "会话记忆"),
    (r"\bchat memory\b", "聊天记忆"),
    (r"\bauto-configuration\b", "自动配置"),
    (r"\bauto-configures?\b", "自动配置"),
    (r"\bprompt engineering\b", "提示词工程"),
    (r"\bprompts?\b", "提示词"),
    (r"\bembeddings?\b", "嵌入"),
    (r"\bstreaming\b", "流式输出"),
    (r"\bmetadata\b", "元数据"),
]
TERMS_COMPILED = [(re.compile(p, re.I), v) for p, v in sorted(TERMS, key=lambda x: -len(x[0]))]


def protect(text):
    tokens = []

    def stash(s, restore=None):
        k = f"ZZT{len(tokens)}ZZ"
        tokens.append(s if restore is None else restore)
        return k

    text = INLINE_CODE.sub(lambda m: stash(m.group(0)), text)
    def macro_sub(m):
        whole, label = m.group(1), m.group(2)
        if not label.strip():
            return stash(whole)
        prefix, _ = whole.split("[", 1)
        return stash(prefix + "[") + label + stash("]")
    text = MACRO.sub(macro_sub, text)
    def xref_sub(m):
        inner = m.group(1)
        if "," in inner:
            head, label = inner.split(",", 1)
            return stash("<<" + head + ",") + label + stash(">>")
        return stash(m.group(0))
    text = re.sub(r"<<([^<>]+)>>", xref_sub, text)
    text = UI_MACRO.sub(lambda m: stash(m.group(0)), text)
    text = HTML_TAG.sub(lambda m: stash(m.group(0)), text)
    text = BRACE_ATTR.sub(lambda m: stash(m.group(0)), text)
    text = PLAIN_URL.sub(lambda m: stash(m.group(0)), text)
    text = re.sub(r"[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}", lambda m: stash(m.group(0)), text)
    for pat, canonical in TERMS_COMPILED:
        text = pat.sub(lambda m, c=canonical: stash(m.group(0), c), text)
    return text, tokens


PLACEHOLDER = re.compile(r"ZZT(\d+)ZZ{0,2}")


POST_TERMS = [
    ("聊天客户端", "ChatClient"),
    ("顾问", "Advisor"),
    ("积木", "构建块"),
    ("矢量存储", "向量存储"),
    ("嵌入物", "嵌入"),
]


def restore(text, tokens):
    def sub(m):
        i = int(m.group(1))
        return tokens[i] if i < len(tokens) else m.group(0)
    text = PLACEHOLDER.sub(sub, text)
    text = re.sub(r"\[\s+([^\]]*?)\s+\]", r"[\1]", text)
    text = re.sub(r"(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])", "", text)
    for a, b in POST_TERMS:
        text = text.replace(a, b)
    text = re.sub(r"提示(?!词|工程)", "提示词", text)
    return text


class LineClassifier:
    def __init__(self):
        self.fence = None
        self.in_table = False

    def parse(self, line):
        s = line.strip()
        if self.fence is not None:
            if s == self.fence:
                self.fence = None
            return "skip", line, ""
        if not s:
            return "blank", line, ""
        if s == "|===":
            self.in_table = not self.in_table
            return "skip", line, ""
        if self.in_table:
            if s.startswith(SKIP_PREFIX) or ATTR_LINE.match(s):
                return "skip", line, ""
            m = CELL.match(line)
            if m:
                return "text", m.group(1), m.group(2)
            return "text", "", line
        if s in FENCES and not HEADING.match(line):
            self.fence = s
            return "skip", line, ""
        if s.startswith(SKIP_PREFIX) or ATTR_DEF.match(s) or ANCHOR.match(s) or ATTR_LINE.match(s) or s == "+":
            return "skip", line, ""
        m = HEADING.match(line)
        if m:
            return "text", m.group(1) + " ", m.group(2)
        m = BLOCK_TITLE.match(line)
        if m:
            return "text", m.group(1), m.group(2)
        m = ADMONITION.match(line)
        if m:
            return "text", m.group(1) + ": ", m.group(2)
        m = LIST_ITEM.match(line)
        if m:
            return "text", m.group(1), m.group(2)
        m = CELL.match(line)
        if m:
            return "text", m.group(1), m.group(2)
        return "text", "", line


def collect_blocks(root, max_chars=1600):
    """Group consecutive translatable lines into translation blocks."""
    blocks = []
    for dirpath, _, filenames in os.walk(root):
        for fn in sorted(filenames):
            if not fn.endswith(".adoc"):
                continue
            path = os.path.join(dirpath, fn)
            with open(path, "r", encoding="utf-8") as f:
                lines = f.read().split("\n")
            clf = LineClassifier()
            cur = []
            cur_len = 0
            def flush():
                nonlocal cur, cur_len
                if cur:
                    blocks.append((path, cur))
                    cur, cur_len = [], 0
            for i, line in enumerate(lines):
                kind, prefix, body = clf.parse(line)
                if kind != "text" or not body.strip() or not re.search(r"[A-Za-z]{2}", body):
                    flush()
                    continue
                masked, tokens = protect(body)
                item = {"line": i, "prefix": prefix, "masked": masked, "tokens": tokens, "raw": body}
                add = len(masked) + 1
                if cur and (cur_len + add > max_chars or len(cur) >= 20):
                    flush()
                cur.append(item)
                cur_len += add
            flush()
    return blocks


_THROTTLE = threading.Lock()
_NEXT_SLOT = [0.0]
_INTERVAL = [0.10]
_CLIENT_IDX = [0]
CLIENTS = ["dict-chrome-ex"]


def _wait_slot():
    with _THROTTLE:
        now = time.time()
        wait = max(0.0, _NEXT_SLOT[0] - now)
        _NEXT_SLOT[0] = max(now, _NEXT_SLOT[0]) + _INTERVAL[0]
        client = CLIENTS[_CLIENT_IDX[0] % len(CLIENTS)]
        _CLIENT_IDX[0] += 1
    if wait > 0:
        time.sleep(wait)
    return client


def google_translate(text, retries=10):
    for attempt in range(retries):
        client = _wait_slot()
        try:
            r = requests.get(API, params={
                "client": client, "sl": "en", "tl": "zh-CN", "dt": "t", "q": text,
            }, timeout=20)
            if r.status_code == 200:
                data = r.json()
                with _THROTTLE:
                    _INTERVAL[0] = max(0.10, _INTERVAL[0] * 0.98)
                return "".join(seg[0] for seg in data[0])
            if r.status_code == 429:
                with _THROTTLE:
                    _INTERVAL[0] = min(0.6, _INTERVAL[0] * 1.25)
                time.sleep(min(3, 0.5 * (attempt + 1)))
                continue
        except Exception:
            time.sleep(min(4, 0.5 * (attempt + 1)))
    return None


def load_cache():
    cache = {}
    if os.path.exists(CACHE):
        with open(CACHE, "r", encoding="utf-8") as f:
            for line in f:
                try:
                    d = json.loads(line)
                    cache[d["k"]] = d["v"]
                except Exception:
                    pass
    return cache


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", action="store_true")
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()

    cache = load_cache()
    blocks = collect_blocks(SRC)
    if args.test:
        blocks = [b for b in blocks if b[0].endswith("/pages/index.adoc") or b[0].endswith("/nav.adoc")]
    tasks = []
    for path, items in blocks:
        key = hashlib.md5("\n".join(x["masked"] for x in items).encode("utf-8")).hexdigest()
        if key not in cache:
            tasks.append((key, path, items))
    print(f"Blocks: {len(blocks)} | cached: {len(blocks)-len(tasks)} | pending: {len(tasks)}", flush=True)

    if tasks:
        def work(t):
            key, path, items = t
            src = "\n".join(x["masked"] for x in items)
            zh = google_translate(src)
            if zh is not None and len(zh.split("\n")) == len(items):
                return key, zh, None
            # Fallback: translate line by line to preserve line alignment
            line_results = []
            for x in items:
                r = google_translate(x["masked"])
                if r is None:
                    return key, None, path
                line_results.append(r)
            return key, "\n".join(line_results), None

        t0 = time.time()
        done = 0
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex, \
             open(CACHE, "a", encoding="utf-8") as cf:
            for key, zh, err in ex.map(work, tasks):
                done += 1
                if zh is not None:
                    cache[key] = zh
                    cf.write(json.dumps({"k": key, "v": zh}, ensure_ascii=False) + "\n")
                    cf.flush()
                if done % 200 == 0 or done == len(tasks):
                    print(f"  {done}/{len(tasks)} ({time.time()-t0:.0f}s)", flush=True)
        print(f"Translation finished in {time.time()-t0:.1f}s", flush=True)

    by_path = defaultdict(dict)
    for path, items in blocks:
        key = hashlib.md5("\n".join(x["masked"] for x in items).encode("utf-8")).hexdigest()
        zh = cache.get(key)
        if zh is None:
            print("MISSING:", path, flush=True)
            continue
        lines = zh.split("\n")
        for item, line_zh in zip(items, lines):
            by_path[path][item["line"]] = item["prefix"] + restore(line_zh, item["tokens"])
    for path, replacements in by_path.items():
        with open(path, "r", encoding="utf-8") as f:
            lines = f.read().split("\n")
        for idx, val in replacements.items():
            lines[idx] = val
        rel = os.path.relpath(path, SRC)
        out = os.path.join(DST, rel)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
    print(f"Wrote {len(by_path)} files to {DST}", flush=True)


if __name__ == "__main__":
    main()
