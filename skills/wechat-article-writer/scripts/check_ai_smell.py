#!/usr/bin/env python3
"""Deterministic AI-smell, packaging-buzzword & placeholder linter for long-form / WeChat drafts."""
from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Dict, List, Tuple

BANNED_PHRASES: List[str] = [
    # 传统书面 AI 套话
    "值得注意的是", "总而言之", "综上所述", "不仅如此", "毋庸置疑", "换句话说",
    "本质上是", "首先", "其次", "再次", "标志着", "彰显", "至关重要", "不言而喻",
    # 互联网 / 公众号黑话与架构包装词
    "赋能", "赛道", "闭环", "抓手", "范式", "降维打击", "心智", "体感", "印证了",
    "对得上", "分水岭", "沉淀", "底层逻辑", "护城河",
    "底座", "全景", "中枢", "完全指南", "全方位拆解", "一文看懂", "深度解析", "终极指南",
    # 伪口语戏剧化形容词 / 副词 / 废话铺垫（2026-12-26 两批老板批注重点清剿）
    "一口气", "轻飘飘", "直接炸了", "轰炸烦了", "看共情", "倒出来的苦水", "苦水",
    "挺真实的", "挺损", "挺工整", "全是暗雷", "暗雷", "寒心到极点", "更离谱",
    "很明显的", "直接翻倍", "感触应该更深", "当场就露馅", "一接通就露馅",
    "石沉大海", "完整摊开", "真管用", "说白了", "巧的是", "先说个去水事实",
    "拉满", "破防", "炸锅", "扎心", "一针见血", "一眼 AI 味", "修罗场",
]

REGEX_PATTERNS: List[Tuple[str, str]] = [
    (r"不是.{1,18}而是", "禁用「不是…而是…」否定排比句式"),
    (r"(?m)^-\s+\*\*.+?\*\*[：:]", "禁用「- **加粗小标题**：」机械列表结构，请改用普通自然段"),
    (
        r"(?m)^#{1,6}\s+.*(撕开|痛点|悖论|真相|启示|洞察|破局|自救|铁律|横评|六强|巅峰对决|底座|全景|中枢|完全指南|一文看懂|深度解析|终极指南|全方位拆解)",
        "标题含公众号/AI 包装词或噱头词",
    ),
    (
        r"(\[此处嵌入[^\]]*\]?|此处配图|此处插图|配图占位|TODO\s*[:：]\s*(?:配图|插图|补图|画图|图)|【\s*(?:配图|插图|此处配图|待补图)[^】]*】?)",
        "正文中存在未嵌入真实图片的文字占位符，请先生成清晰 @2x 配图并内嵌 Markdown 图片",
    ),
]

DEGREE_ADVERB_RE = re.compile(r"(非常|极其|极为|格外|无比|彻底|疯狂|简直|拼命|死死|狠狠|悄悄|往往)")
LEAD_METRIC_RE = re.compile(
    r"(?:\d+(?:\.\d+)?\s*(?:ms|s|秒|分钟|%|倍)|[$¥]\s*\d+(?:\.\d+)?(?:/(?:月|分钟|次|年))?)",
    flags=re.IGNORECASE,
)


def extract_prose(raw: str) -> str:
    """Strip YAML frontmatter, fenced code blocks, annotation headers, and bare HR dividers.

    Important: unlike the legacy implementation that split on '\\n---\\n' and dropped everything
    after the first horizontal rule, this preserves 100% of prose and headings across the entire
    article while excluding code inside fenced code blocks (```...``` or ~~~...~~~).
    """
    # 1. Strip YAML frontmatter at top of document
    body = re.sub(r"\A---\r?\n.*?\r?\n---\r?\n?", "", raw, flags=re.S)

    # 2. Strip fenced code blocks (``` or ~~~) so code syntax doesn't skew prose checks
    body = re.sub(r"(?ms)^[ \t]*(`{3,}|~{3,})[^\n]*\n.*?(?:^[ \t]*\1[ \t]*$|\Z)", "", body)

    # 3. Drop top annotation prompt lines and standalone horizontal-rule lines (--- / *** / ___)
    kept_lines: List[str] = []
    for ln in body.splitlines():
        stripped = ln.strip()
        if ln.startswith("> 批注"):
            continue
        if re.fullmatch(r"(?:-{3,}|\*{3,}|_{3,})", stripped):
            continue
        kept_lines.append(ln)

    return "\n".join(kept_lines).strip()


def first_body_paragraph(prose: str) -> str:
    """Return the first prose paragraph (skipping headings, images, tables, and blockquotes)."""
    blocks = re.split(r"\n\s*\n", prose)
    for block in blocks:
        lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
        if not lines:
            continue
        first = lines[0]
        if first.startswith(("#", "![", "|", ">", "-", "*", "1.")):
            continue
        return " ".join(lines)
    return ""


def lint_markdown(raw: str) -> Tuple[List[str], List[str], Dict[str, object]]:
    prose = extract_prose(raw)
    errors: List[str] = []
    warnings: List[str] = []

    for phrase in BANNED_PHRASES:
        if phrase in prose:
            errors.append(f"命中禁用 AI/修饰/包装词：「{phrase}」")

    for pat, msg in REGEX_PATTERNS:
        seen_matches = set()
        for m in re.finditer(pat, prose):
            snippet = m.group(0).strip()
            if snippet not in seen_matches:
                seen_matches.add(snippet)
                errors.append(f"{msg} -> {snippet}")

    # Exclude Markdown image URLs from visible char count while keeping prose/table text
    prose_no_img_url = re.sub(r"!\[([^\]]*)\]\([^)]+\)", r"\1", prose)
    bold_chars = sum(len(m.group(1)) for m in re.finditer(r"\*\*(.+?)\*\*", prose_no_img_url))
    total_chars = max(len(re.sub(r"\s+", "", prose_no_img_url)), 1)
    bold_ratio = bold_chars / total_chars
    if bold_ratio > 0.02:
        errors.append(f"加粗占比过高（{bold_ratio:.1%} > 2%），请去掉刻意强调的粗体")

    non_empty = [ln.strip() for ln in prose.splitlines() if ln.strip()]
    if non_empty and non_empty[-1].startswith(">"):
        errors.append(f"文末疑似金句引用收尾：{non_empty[-1]}")

    em_dashes = prose.count("——")
    if em_dashes > 2:
        warnings.append(f"破折号「——」出现 {em_dashes} 次（建议 ≤2 次，改用逗号或句号断句）")

    adj_adv_hits = DEGREE_ADVERB_RE.findall(prose)
    if adj_adv_hits:
        errors.append(f"命中高危程度副词：{sorted(set(adj_adv_hits))}")

    lead_para = first_body_paragraph(prose)
    lead_metrics = LEAD_METRIC_RE.findall(lead_para)
    if len(lead_metrics) >= 3:
        warnings.append(
            f"开篇首段堆砌过多指标/价格数字（{lead_metrics}），建议第一句直接用人话说清想做什么，隐含指标留到后文"
        )

    stats: Dict[str, object] = {
        "total_chars": total_chars,
        "bold_ratio": bold_ratio,
        "em_dashes": em_dashes,
    }
    return errors, warnings, stats


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: check_ai_smell.py <markdown_file>")
        return 2

    path = Path(sys.argv[1])
    raw = path.read_text(encoding="utf-8")
    errors, warnings, stats = lint_markdown(raw)

    print(
        f"Checked {path.name} "
        f"({stats['total_chars']} visible chars, bold={stats['bold_ratio']:.1%}, em-dash={stats['em_dashes']})"
    )
    for w in warnings:
        print(f"  [WARN] {w}")
    for e in errors:
        print(f"  [FAIL] {e}")

    if errors:
        print(f"RESULT: FAIL ({len(errors)} issues)")
        return 1
    print("RESULT: PASS (0 FAIL)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
