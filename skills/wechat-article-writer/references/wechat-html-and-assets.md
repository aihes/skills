# 微信草稿箱 HTML 固定视觉风格、防乱版模板与专属资产

本参考文档完整保留公众号「AI贺贺」推入微信草稿箱时的视觉排版规范、代码块防乱模板、二维码尾卡与专属知识讲解形象「小贺」资产清单。

---

## 1. 固定默认排版风格：墨笺「墨色编辑部 · 鸢尾紫」（强制执行）

所有推送至公众号「AI贺贺」草稿箱的文章，**统一固定采用墨笺（`wechat.aihes.dev` / `wechat.knowflow.work`）默认的「墨色编辑部 · 鸢尾紫」排版风格**（`data-theme="ink"` + `--accent: #6941c6`），确保每篇视觉品牌完全一致：

- **全局容器**：白底 `#ffffff`，正文深墨灰 `#2c2831`，衬线字体 `"Songti SC", "Noto Serif CJK SC", "PingFang SC", serif`，字号 `15px`，行高 `1.78`。
- **强调色与柔紫底**：主强调色 **`#6941c6`**（鸢尾紫），浅紫柔底 **`#f4f1fa`**。
- **标题规范**：
  - `H1`：`28px` 粗体 `#2c2831`，底边 `4px solid #6941c6`（推草稿箱时正文顶部一般不重复放 H1，由公众号标题承担；如放副标题/导语用引用块）。
  - `H2`：`20px` 粗体 `#2c2831`，左侧 `5px solid #6941c6`，`padding-left: 13px; margin: 36px 0 16px;`。
  - `H3`：`17px` 粗体 **`#6941c6`**，`margin: 28px 0 12px;`。
- **重点强调与引用**（正文仍遵守 `SKILL.md` 粗体占比 `≤ 2%` 克制原则）：
  - `<strong>`：统一 **`color: #6941c6; font-weight: 700;`**。
  - `<blockquote>`：左侧 `4px solid #6941c6`，浅紫底 **`#f4f1fa`**，文字 `#4f5953`，`padding: 16px 18px; margin: 22px 0;`。
  - `<hr>`：居中短紫线 `width: 80px; border-top: 3px solid #6941c6; margin: 36px auto;`。
- **表格与行内代码**：
  - `<th>`：`background: #6941c6; color: #ffffff; border: 1px solid #cbd2ce; padding: 10px 9px;`；偶数行 `<td>` 底色 `#f4f1fa`。
  - 行内 `<code>`：`background: #f4f1fa; color: #b23a48; padding: 2px 6px;`。
- **文末外链脚注（`link-notes`）**：公众号正文不鼓励裸塞一堆长 URL，引用链接统一转文末「参考链接」浅灰小字区块（`border-top: 1px solid #d3d8d5; color: #6d7571; font-size: 12px;`）。

---

## 2. 微信代码块防乱硬规范（踩坑根因与模板）

- **踩坑根因**：微信公众平台草稿箱在入库清洗 HTML 时，会**忽略或剥离普通 `<section>` 上的 `white-space: pre-wrap`**，并把正文里的**裸换行 `\n` 和连续普通空格折叠成单个空格**；同时手机端窄屏会把带注释的代码强行折行，导致目录树与代码块全乱。
- **三条硬规矩**：
  1. **非代码文本严禁塞进代码块**：中文步骤（如 1/2/3/4 步流程）、清单、要点总结一律改用**墨色编辑部浅紫卡片 `<section>` + 逐条 `<p>`**，手机端自然换行，永不乱版。
  2. **真代码 / 目录树 / 命令 / 规则模板（需支持复制）**：使用**外层横向滚动容器** + **内层 `<pre><code>`（`white-space: pre`，不强行折行）**，左侧保留 `4px solid #6941c6` 紫色特征边条；**所有行显式用 `<br/>` 换行，所有缩进与对齐空格转成 `&nbsp;`**，`<`/`>`/`&` 做好 HTML 转义。
  3. **只看结构不需复制的复杂架构/配置**：优先直接渲染成 2x 高清等宽代码卡片 PNG（Mac 窗口风），手机/PC 像素级对齐。

### 模板 A：真代码 / 目录树（墨色编辑部紫色边条 + 微信实测防乱）

```html
<section style="background:#171c19;border-left:4px solid #6941c6;border-radius:0 6px 6px 0;padding:12px 14px;margin:22px 0;overflow-x:auto;-webkit-overflow-scrolling:touch;">
  <section style="margin:0 0 8px;line-height:1;">
    <span style="display:inline-block;width:8px;height:8px;border-radius:50%;background:#ff5f56;margin-right:6px;"></span>
    <span style="display:inline-block;width:8px;height:8px;border-radius:50%;background:#ffbd2e;margin-right:6px;"></span>
    <span style="display:inline-block;width:8px;height:8px;border-radius:50%;background:#27c93f;margin-right:10px;"></span>
    <span style="font-family:'SFMono-Regular',Menlo,Consolas,monospace;font-size:11.5px;color:#a79fb5;">文件名或目录名</span>
  </section>
  <pre style="margin:0;padding:0;white-space:pre;overflow-x:auto;"><code style="display:block;font-family:'SFMono-Regular',Menlo,Consolas,monospace;font-size:12.5px;line-height:1.75;color:#e7eee9;white-space:pre;word-break:normal;overflow-wrap:normal;">line1<br/>├──&nbsp;file.md&nbsp;&nbsp;&nbsp;#&nbsp;空格全用&nbsp;&amp;nbsp;，换行全用&nbsp;&lt;br/&gt;</code></pre>
</section>
```

### 模板 B：中文步骤 / 流程卡片（替代伪代码块，墨色编辑部浅紫底）

```html
<section style="background:#f4f1fa;border-left:4px solid #6941c6;border-radius:0 6px 6px 0;padding:14px 16px;margin:22px 0;font-size:14.5px;line-height:1.78;color:#2c2831;">
  <p style="margin:0 0 8px;"><strong style="color:#6941c6;">1. 步骤标题：</strong>具体说明内容。</p>
  <p style="margin:0;"><strong style="color:#6941c6;">2. 步骤标题：</strong>具体说明内容。</p>
</section>
```

---

## 3. 固定文末关注引导卡（「AI贺贺」专属，匹配鸢尾紫风格 + 实测可扫二维码）

- **已存盘永久 QR 图床（原生 PNG，微信 `wx-relay` 自动转存 `mmbiz.qpic.cn`）**：
  - 本地资产：`assets/aihehe-wechat-qr.png`（480×480）
  - CDN 地址：`https://img.aihes.dev/wechat/2026/12/d6697a8891a79f1d.png`
- 每篇公众号文章正文结束后、参考链接之前，默认附带下方紫色编辑部二维码尾卡（使用微信 100% 兼容的表格双栏，避免 `flex` 被微信清洗错位）：

```html
<hr style="margin:36px auto 26px;width:80px;border:0;border-top:3px solid #6941c6;" />
<section style="background:#f4f1fa;border:1px solid #dfd6f2;border-left:4px solid #6941c6;border-radius:8px;padding:16px;margin:0 0 22px;color:#2c2831;font-size:14px;line-height:1.72;">
  <table style="width:100%;border-collapse:collapse;border:0;margin:0;background:transparent;">
    <tr>
      <td style="border:0;padding:0 12px 0 0;vertical-align:middle;background:transparent;">
        <p style="margin:0 0 6px;font-size:15.5px;"><strong style="color:#6941c6;">关注「AI贺贺」 · 只写实测，不水通稿</strong></p>
        <p style="margin:0 0 6px;font-size:13.5px;color:#4f5953;">• <strong style="color:#6941c6;">爆火工具去水体检</strong>：沙箱跑完直接给结论</p>
        <p style="margin:0 0 6px;font-size:13.5px;color:#4f5953;">• <strong style="color:#6941c6;">Agent 工程实战</strong>：RSI / 定时任务 / 多 Agent 避坑</p>
        <p style="margin:0 0 6px;font-size:13.5px;color:#4f5953;">• <strong style="color:#6941c6;">同款配图 &amp; 拿走资产</strong>：<span style="color:#6941c6;">studio.aihes.dev</span> · <span style="color:#6941c6;">signal.aihes.dev</span></p>
        <p style="margin:0 0 8px;font-size:13.5px;color:#4f5953;">• <strong style="color:#6941c6;">1 对 1 诊断与工作流定制</strong>：<span style="color:#6941c6;">aihes.dev/hire</span></p>
        <p style="margin:0;font-size:12.5px;color:#6d6280;">觉得有用点个 <strong>「在看」</strong>，右侧长按关注并设为 <strong>星标 ⭐</strong></p>
      </td>
      <td style="border:0;padding:0;width:118px;text-align:center;vertical-align:middle;background:transparent;">
        <img src="https://img.aihes.dev/wechat/2026/12/d6697a8891a79f1d.png" alt="关注公众号 AI贺贺" style="display:block;width:112px;height:112px;margin:0 auto 4px;border-radius:6px;border:1px solid #dfd6f2;background:#ffffff;" />
        <p style="margin:0;font-size:11px;color:#6941c6;text-align:center;">长按识别关注</p>
      </td>
    </tr>
  </table>
</section>
```

---

## 4. 专属知识讲解形象「小贺」（2026-12-14 定版，方案 A）

在公众号文章讲解复杂原理、实测拆解、避坑提醒或总结重点时，统一使用**专属 Q 版人物形象「小贺」**（方案 A），避免每篇文章临时画风漂移。

- **标准人设与生图一致性锚点（后续扩展新姿势/嵌入长图必带）**：
  - 英文视觉锚点：`2.5-head chibi male tech engineer character "XiaoHe", neat short dark hair, thin rectangular black-framed glasses, wearing a clean iris-purple (#6941c6) pullover hoodie with white drawstrings, dark grey casual pants, purple-accent sneakers, friendly warm expression, accompanied when appropriate by a tiny floating translucent purple-screen AI cube buddy, flat Japanese-editorial vector illustration with crisp dark ink outlines and minimal soft shading on pure solid #FFFFFF white background, no text labels, no drop shadows.`

- **永久资产与图床清单（原生 JPG/PNG，已实测 `img.aihes.dev` 200 可访，`wx-relay` 自动转存微信图床）**：

| 用途 / 动作 | 适用场景 | 本地资产路径（相对本 Skill） | 永久 CDN 地址 |
|---|---|---|---|
| **主设定四连图** | 新姿势参考 / 角色锚定 | `assets/mascot-xiaohe-sheet.jpg` | `https://img.aihes.dev/wechat/2026/12/0b3a2a4cc4f7e86a.jpg` |
| **讲解划重点**（举教鞭） | 拆概念、讲原理、一句话翻成大白话 | `assets/mascot-xiaohe-explain.png` | `https://img.aihes.dev/wechat/2026/12/598c58fb370e8701.png` |
| **去水实测**（放大镜看 `</>`） | 看源码、跑基准、戳破水分宣传 | `assets/mascot-xiaohe-audit.png` | `https://img.aihes.dev/wechat/2026/12/cfa1392e35b42023.png` |
| **踩坑预警**（擦汗举 `!` 牌） | 避坑提醒、易错配置、隐藏成本 | `assets/mascot-xiaohe-warn.png` | `https://img.aihes.dev/wechat/2026/12/9740ac709fc0e0f7.png` |
| **拍板给结论**（竖拇指+灯泡+AI小方块） | 阶段结论、拿走即用、文末收束 | `assets/mascot-xiaohe-aha.png` | `https://img.aihes.dev/wechat/2026/12/328926766b6502b2.png` |

- **使用节奏控制**：全篇出现 **2–3 次**（例如：1 次「小贺划重点」讲解核心原理 + 1 次「小贺踩坑提醒」+ 1 次「小贺给结论」），每段气泡 **≤ 3 句话**，克制点睛不抢正文主图风头。
- **模板 C：微信防错位「小贺对话讲解气泡」（表格双栏，匹配鸢尾紫 `#6941c6`）**：
  - 换姿势只需替换 `<img src="...">` 与标签文案（`小贺划重点` / `小贺实测` / `小贺避坑` / `小贺总结`）；若为避坑预警可将左边框与标签色微调为 `#c95b1e`（暖橙）+ 底色 `#fff7f2`。

```html
<section style="background:#f4f1fa;border:1px solid #dfd6f2;border-left:4px solid #6941c6;border-radius:8px;padding:12px 14px;margin:20px 0;color:#2c2831;font-size:14px;line-height:1.72;">
  <table style="width:100%;border-collapse:collapse;border:0;margin:0;background:transparent;">
    <tr>
      <td style="border:0;padding:0 12px 0 0;width:72px;vertical-align:top;background:transparent;">
        <img src="https://img.aihes.dev/wechat/2026/12/598c58fb370e8701.png" alt="小贺讲解" style="display:block;width:68px;height:68px;border-radius:8px;border:1px solid #e5ddf6;background:#ffffff;" />
      </td>
      <td style="border:0;padding:0;vertical-align:middle;background:transparent;">
        <p style="margin:0 0 4px;font-size:13px;"><strong style="color:#6941c6;">小贺划重点</strong></p>
        <p style="margin:0;font-size:14px;color:#2c2831;">这里放 1–2 句最通俗的大白话解释或核心结论，帮助读者 5 秒看懂这一节真正要记住的事。</p>
      </td>
    </tr>
  </table>
</section>
```

---

## 5. 图床上传、草稿箱同步与 UTM 规范

1. **图床上传**：使用 `r2-upload --raw --folder wechat` 上传原生 JPG/PNG（微信图床拒收 `.webp`，会返回错误码 `40005`）；封面建议裁成 `2.35:1`（如 `1175×500`）。
2. **推草稿箱**：通过墨笺（`wechat.aihes.dev`）或 `wx-relay.aihes.dev/api/wechat/draft` 同步到公众号「AI贺贺」草稿箱（图片由中继服务自动转存 `mmbiz.qpic.cn`）。**永远只推草稿箱，绝不自动群发。**
3. **UTM 归因参数**：
   - 公众号正文自有链接：`?utm_source=wechat&utm_medium=article&utm_campaign=<slug>`
   - 配套 X（`@eric2000ai`）首评链接：`?utm_source=x&utm_medium=post&utm_campaign=<slug>`（主帖不放外链，配 1–2 张最硬核的图）
