#!/usr/bin/env python3
"""Embed flashcards/vocabulary.json into flashcards/index.html and srs/index.html.

Also applies chat-session source tags (source: \"chat\") for words that came from
class chat logs folded into slide lessons. Run after editing vocabulary.json.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VOCAB_PATH = ROOT / "flashcards" / "vocabulary.json"
FLASHCARDS_HTML = ROOT / "flashcards" / "index.html"
SRS_HTML = ROOT / "srs" / "index.html"

# Hanzi keyed by slide lesson. From merged PR chat/session lists; words that also
# appear on slides (or only on other lessons) are omitted here and stay \"slides\".
CHAT_HANZI_BY_LESSON: dict[str, set[str]] = {
    # PR #2 / #4 — chat/2026-09-16 → Slides_20260916 (登机牌 etc. are slide-backed)
    "Slides_20260916": {"通知", "接受"},
    # PR #2 — chat/2026-09-23 (一…就…, 热带, 即使 are slide-backed on this lesson)
    "Slides_20260923": {
        "室内风洞跳伞",
        "亚洲锦标赛",
        "出现",
        "欢迎",
        "分期付款",
        "亚热带",
    },
    # PR #6 — chat session on Slides_20260930
    "Slides_20260930": {"繁体字", "看不懂", "明显", "肤色", "指纹锁"},
    # PR #7 — chat on Slides_20261014 (错误 is from slides; 包括/打折/获得 were deck dupes)
    "Slides_20261014": {
        "也就是说",
        "无线网",
        "有经验",
        "形容词",
        "储蓄",
        "许可证",
        "菜单",
        "打分",
        "旺季",
        "淡季",
        "龙",
        "烫",
    },
    # PR #8 — chat folded into Slides_20261021 (想起 is slide-backed)
    "Slides_20261021": {"灵活", "行李", "颗", "现代", "距离", "通过"},
    # PR #9 / #10 — chat on Slides_20261125 (亲密, 轮流 are slide-backed)
    "Slides_20261125": {
        "细节",
        "夫妻",
        "程度",
        "征求",
        "意见",
        "询问",
        "状况",
        "收入",
        "只有…才…",
        "书面语",
        "口语",
    },
    # Slides_20261204 — chat on 爱的细节 L1 (手指 is slide-backed)
    "Slides_20261204": {
        "离婚率",
        "点头",
        "脖子",
        "指纹",
        "伸手",
        "依靠",
        "接近",
        "靠过道",
        "同屋",
        "项目",
        "哪项",
        "杂志",
    },
    # Slides_20261230 — HSK5 L2 留一串钥匙给父母-1 (成立/含有/古老 are slide-backed)
    "Slides_20261230": {
        "外婆",
        "农场",
        "省",
        "镇",
        "强调",
        "评价",
        "评论",
        "增加",
    },
}


def tag_sources(entries: list[dict]) -> tuple[list[dict], dict[str, int], list[str]]:
    """Set source on each entry; return stats and unmatched list words."""
    chat_lookup = {
        (lesson, hanzi) for lesson, hanzi_set in CHAT_HANZI_BY_LESSON.items() for hanzi in hanzi_set
    }
    per_lesson: dict[str, int] = {}
    matched_keys: set[tuple[str, str]] = set()

    for entry in entries:
        lesson = entry["lesson"]
        hanzi = entry["hanzi"]
        key = (lesson, hanzi)
        if key in chat_lookup:
            entry["source"] = "chat"
            per_lesson[lesson] = per_lesson.get(lesson, 0) + 1
            matched_keys.add(key)
        else:
            entry["source"] = "slides"

    unmatched: list[str] = []
    for lesson, hanzi_set in CHAT_HANZI_BY_LESSON.items():
        for hanzi in sorted(hanzi_set):
            key = (lesson, hanzi)
            if key not in matched_keys:
                unmatched.append(f"{hanzi} ({lesson})")
    return entries, per_lesson, unmatched


def vocab_const_block(var_name: str, entries: list[dict]) -> str:
    """JS const declaration matching flashcards/srs formatting."""
    raw = json.dumps(entries, ensure_ascii=False, indent=2)
    inner = raw.strip()[1:-1].strip()  # drop outer [ ... ]
    padded = "\n".join(f"    {line}" for line in inner.splitlines())
    return f"const {var_name} = [\n{padded}\n  ];"


def embed_var(html_path: Path, var_name: str, entries: list[dict]) -> None:
    text = html_path.read_text(encoding="utf-8")
    pattern = rf"const {re.escape(var_name)} = \[[\s\S]*?\n  \];"
    replacement = vocab_const_block(var_name, entries)
    new_text, n = re.subn(pattern, replacement, text, count=1)
    if n != 1:
        raise SystemExit(f"Could not find {var_name} array in {html_path}")
    html_path.write_text(new_text, encoding="utf-8")


def main() -> None:
    entries = json.loads(VOCAB_PATH.read_text(encoding="utf-8"))
    if not isinstance(entries, list):
        raise SystemExit("vocabulary.json must be a JSON array")

    entries, per_lesson, unmatched = tag_sources(entries)

    VOCAB_PATH.write_text(
        json.dumps(entries, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    embed_var(FLASHCARDS_HTML, "ALL_VOCAB", entries)
    embed_var(SRS_HTML, "VOCAB", entries)

    chat_n = sum(1 for e in entries if e.get("source") == "chat")
    slides_n = len(entries) - chat_n
    print(f"Tagged {len(entries)} cards: {slides_n} slides, {chat_n} chat")
    for lesson in sorted(per_lesson):
        print(f"  {lesson}: {per_lesson[lesson]} chat")
    if unmatched:
        print("Unmatched chat list entries (not in deck at that lesson):")
        for line in unmatched:
            print(f"  - {line}")


if __name__ == "__main__":
    main()