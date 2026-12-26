#!/usr/bin/env python3
"""Unit tests for check_ai_smell.py."""
from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

SCRIPT_PATH = Path(__file__).resolve().parents[1] / "scripts" / "check_ai_smell.py"
SPEC = importlib.util.spec_from_file_location("check_ai_smell", SCRIPT_PATH)
assert SPEC and SPEC.loader
MOD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MOD)


class CheckAiSmellTests(unittest.TestCase):
    def test_clean_article_with_divider_and_code_blocks_passes(self) -> None:
        doc = """---
title: 测试文章
---
> 批注说明：请直接评论

# 如何做一个像真人一样能打电话的 Agent

我想做一个效果比较好、听起来像真人一样、能直接接打真实电话的语音 Agent。

---

## 一、核心依赖的产品

![Retell AI 的核心能力](assets/01-retell.png)

```python
# 代码块里的 **加粗**、底座、全景、非常 不应触发正文误报
EXAMPLE = "**not_bold** 底座 全景 非常 石沉大海"
```

## 二、相关竞品

按场景直接选型。

## 三、需要的成本

保号月租 $1.15/月，通话约 $0.092/分钟。
"""
        errors, warnings, stats = MOD.lint_markdown(doc)
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])
        self.assertEqual(stats["bold_ratio"], 0.0)

    def test_content_after_horizontal_rule_is_checked(self) -> None:
        doc = """# 正常开头

我想做一个能打电话的语音 Agent。

---

## 二、2026 主流竞品六强横评

很多方案一接通就露馅，挂断后线索石沉大海，下面完整摊开。
"""
        errors, _, _ = MOD.lint_markdown(doc)
        joined = "\n".join(errors)
        self.assertIn("一接通就露馅", joined)
        self.assertIn("石沉大海", joined)
        self.assertIn("完整摊开", joined)
        self.assertIn("六强横评", joined)

    def test_packaging_words_and_placeholders_fail(self) -> None:
        doc = """# 完全指南

## 一、两大核心底座与能力全景

这里接一个语音中枢，做一次全方位拆解。

> **[此处嵌入 图 1：系统架构图]**

TODO: 配图 成本对比表
"""
        errors, _, _ = MOD.lint_markdown(doc)
        joined = "\n".join(errors)
        for token in ("底座", "全景", "中枢", "完全指南", "全方位拆解", "[此处嵌入", "TODO: 配图"):
            self.assertIn(token, joined)

    def test_heading_gimmick_words_fail(self) -> None:
        doc = """# 选型说明

## 一、六强横评：五大平台巅峰对决

直接看表。
"""
        errors, _, _ = MOD.lint_markdown(doc)
        joined = "\n".join(errors)
        self.assertIn("六强横评", joined)

    def test_lead_paragraph_metric_stuffing_warns(self) -> None:
        doc = """# 语音 Agent

用真实话单拆解一套端到端延迟 <450ms、待机月租 $1.15/月、通话 $0.092/分钟的方案。
"""
        errors, warnings, _ = MOD.lint_markdown(doc)
        self.assertEqual(errors, [])
        self.assertEqual(len(warnings), 1)
        self.assertIn("开篇首段堆砌过多指标", warnings[0])


if __name__ == "__main__":
    unittest.main()
