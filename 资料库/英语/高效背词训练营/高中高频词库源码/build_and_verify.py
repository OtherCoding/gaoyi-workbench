# -*- coding: utf-8 -*-
import glob
import json
import os
import re
import subprocess
import tempfile

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ENGLISH_DIR = os.path.dirname(BASE_DIR)
MANIFEST_PATH = os.path.join(BASE_DIR, "word_manifest_500.json")
SHARDS_DIR = os.path.join(BASE_DIR, "shards")
TEMPLATE_PATH = os.path.join(BASE_DIR, "template.html")
SQL_PATH = os.path.join(BASE_DIR, "supabase-hs-vocab-upgrade.sql")
OLD_HTML_PATH = os.path.join(ENGLISH_DIR, "高效背词训练营.html")
OUTPUT_HTML_PATH = os.path.join(ENGLISH_DIR, "高中高频词汇_字母拆分版.html")

VALID_ROLES = {"p", "r", "s", "w"}
VALID_KINDS = {"构词分块", "词源分块", "复合词", "读音分块", "整体·拼读", "整体记忆"}
REQUIRED_WORD_FIELDS = {"id", "w", "ipa", "pos", "kind", "lvl", "day", "chunks", "zh", "usage", "note"}
REQUIRED_PASSAGE_FIELDS = {"day", "lvl", "theme", "title", "en", "zh"}


def safe_json_for_script(obj):
    raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    return raw.replace("</", "<\\/")


def main():
    errors = []

    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        manifest_list = json.load(f)
    manifest = {g["day"]: g for g in manifest_list}

    if len(manifest_list) != 50:
        errors.append(f"Manifest group count={len(manifest_list)}, expected 50")

    shard_files = sorted(glob.glob(os.path.join(SHARDS_DIR, "day*.json")))
    if len(shard_files) != 10:
        errors.append(f"Shard file count={len(shard_files)}, expected 10")

    all_words = []
    all_passages = []
    for fp in shard_files:
        with open(fp, "r", encoding="utf-8") as f:
            data = json.load(f)
        all_passages.extend(data.get("passages", []))
        all_words.extend(data.get("words", []))

    all_words.sort(key=lambda x: x["id"])
    all_passages.sort(key=lambda x: x["day"])

    if len(all_words) != 500:
        errors.append(f"Word count={len(all_words)}, expected 500")
    if len(all_passages) != 50:
        errors.append(f"Passage count={len(all_passages)}, expected 50")

    expected_ids = [f"w{i:03d}" for i in range(1, 501)]
    actual_ids = [w.get("id") for w in all_words]
    if actual_ids != expected_ids:
        errors.append(f"ID sequence mismatch! unique={len(set(actual_ids))}")

    lower_words = [w["w"].lower() for w in all_words]
    if len(set(lower_words)) != 500:
        errors.append(f"Duplicate words found! unique={len(set(lower_words))}")

    # 校验原有 164 词 100% 收录
    with open(OLD_HTML_PATH, "r", encoding="utf-8") as f:
        old_txt = f.read()
    old_words = sorted(set(w.lower() for w in re.findall(r"w:'([^']+)'", old_txt)))
    missing_old = sorted(set(old_words) - set(lower_words))
    if missing_old:
        errors.append(f"Missing original 164 words: {missing_old}")

    # 逐词严格校验
    kind_stats = {}
    lvl_stats = {}
    for w in all_words:
        miss_fields = REQUIRED_WORD_FIELDS - set(w.keys())
        if miss_fields:
            errors.append(f"{w.get('id')} missing fields: {miss_fields}")
            continue
        for k in ("id", "w", "ipa", "pos", "kind", "lvl", "zh", "usage", "note"):
            if not str(w[k]).strip():
                errors.append(f"{w['id']} empty field: {k}")
        if not (w["ipa"].startswith("/") and w["ipa"].endswith("/")):
            errors.append(f"{w['id']} bad ipa format: {w['ipa']}")
        if w["kind"] not in VALID_KINDS:
            errors.append(f"{w['id']} invalid kind: {w['kind']}")
        chunks = w["chunks"]
        if not isinstance(chunks, list) or not chunks:
            errors.append(f"{w['id']} empty chunks")
        else:
            joined = "".join(c[0] for c in chunks)
            if joined.lower() != w["w"].lower():
                errors.append(f"{w['id']} ({w['w']}) chunks join mismatch: {joined}")
            for c in chunks:
                if len(c) != 3 or c[1] not in VALID_ROLES:
                    errors.append(f"{w['id']} invalid chunk tuple: {c}")
        kind_stats[w["kind"]] = kind_stats.get(w["kind"], 0) + 1
        lvl_stats[w["lvl"]] = lvl_stats.get(w["lvl"], 0) + 1

    # 逐篇微文严格校验
    if [p["day"] for p in all_passages] != list(range(1, 51)):
        errors.append("Passage day numbers are not exactly 1..50")

    word_counts = []
    for p in all_passages:
        miss_fields = REQUIRED_PASSAGE_FIELDS - set(p.keys())
        if miss_fields:
            errors.append(f"Passage D{p.get('day')} missing fields: {miss_fields}")
            continue
        d = p["day"]
        tags = re.findall(r"\{\{([^}|]+)(?:\|([^}]+))?\}\}", p["en"])
        tag_bases = [t[0].strip().lower() for t in tags]
        expected_day_words = [x.lower() for x in manifest[d]["words"]]
        if sorted(tag_bases) != sorted(expected_day_words):
            extra = sorted(set(tag_bases) - set(expected_day_words))
            miss = sorted(set(expected_day_words) - set(tag_bases))
            dups = len(tag_bases) - len(set(tag_bases))
            errors.append(f"Passage D{d} marker mismatch: extra={extra} miss={miss} dups={dups}")
        if not str(p["zh"]).strip():
            errors.append(f"Passage D{d} empty zh")
        clean_en = re.sub(r"\{\{([^}|]+)\|([^}]+)\}\}", r"\2", p["en"])
        clean_en = re.sub(r"\{\{([^}]+)\}\}", r"\1", clean_en)
        wc = len(re.findall(r"[A-Za-z0-9'-]+", clean_en))
        word_counts.append(wc)
        if wc < 65 or wc > 180:
            errors.append(f"Passage D{d} word count out of range (65-180): {wc}")

    if errors:
        print(f"FAIL: {len(errors)} validation error(s):")
        for e in errors:
            print("  -", e)
        raise SystemExit(1)

    # 打包注入 template.html
    with open(TEMPLATE_PATH, "r", encoding="utf-8") as f:
        tpl = f.read()
    with open(SQL_PATH, "r", encoding="utf-8") as f:
        sql_txt = f.read()

    vocab_payload = {"words": all_words, "passages": all_passages}
    out_html = tpl.replace("/*__VOCAB_DATA__*/", safe_json_for_script(vocab_payload))
    out_html = out_html.replace("/*__UPGRADE_SQL__*/", safe_json_for_script(sql_txt))

    if "/*__VOCAB_DATA__*/" in out_html or "/*__UPGRADE_SQL__*/" in out_html:
        raise RuntimeError("Placeholder replacement incomplete!")

    with open(OUTPUT_HTML_PATH, "w", encoding="utf-8") as f:
        f.write(out_html)

    # 提取 <script> 用 node --check 验证 0 语法错误
    m = re.search(r"<script>([\s\S]*?)</script>\s*</body>", out_html)
    if not m:
        raise RuntimeError("Could not extract main <script> block")
    js_code = m.group(1)
    with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8", delete=False) as tf:
        tf.write(js_code)
        tmp_js = tf.name
    try:
        proc = subprocess.run(["node", "--check", tmp_js], capture_output=True, text=True)
        if proc.returncode != 0:
            print("JS SYNTAX CHECK FAILED:\n", proc.stderr)
            raise SystemExit(1)
    finally:
        if os.path.exists(tmp_js):
            os.remove(tmp_js)

    size_kb = os.path.getsize(OUTPUT_HTML_PATH) / 1024.0
    print("PASS: All checks passed and single-file HTML built successfully!")
    print(f"  Output: {OUTPUT_HTML_PATH} ({size_kb:.1f} KB)")
    print(f"  Words: {len(all_words)} (100% unique, {len(old_words)}/{len(old_words)} original covered)")
    print(f"  Levels: {lvl_stats}")
    print(f"  Kinds: {kind_stats}")
    print(f"  Passages: {len(all_passages)} (word count min={min(word_counts)}, avg={sum(word_counts)/len(word_counts):.1f}, max={max(word_counts)})")
    print("  Node --check: 0 errors")


if __name__ == "__main__":
    main()
