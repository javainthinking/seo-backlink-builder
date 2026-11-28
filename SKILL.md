---
name: seo-backlink-builder
description: 为海外独立站（谷歌 SEO）自动建设免费外链。从竞品外链挖出候选网站建外链库，逐站判断免费/付费/不可用并写依据，按网站资料卡在浏览器里逐个注册、登录、找入口、按各站要求改写介绍并提交，维护台账、每日回访确认上链、生成外链报表；踩坑写回规则，外链库多站复用。触发场景：发外链、做外链、建外链库、backlink、link building、外链台账、外链回访、外链报表、独立站 SEO 外链、给网站提交到目录站/导航站/产品发布站。
---

# SEO 外链建设

让 Agent 替你把"找外链 → 判断 → 提交 → 回访 → 报表"做完，有依据、有记录、可复用。

核心思路：
- **外链库是资产**：从竞品挖、逐站判断、写依据，一次建立，所有网站共用，越用越准。
- **一站一站在浏览器里提交**，不批量刷；验证码交给用户。
- **每个结论、每次跳过、每次回访都留记录**，报表一眼看清进展。

## 前置条件

- 能操控浏览器的工具（Playwright MCP、Claude in Chrome、gstack `/browse` 等任一）
- 用户提供：目标网站、注册用邮箱（并能帮忙收确认邮件）、2–4 个竞品域名
- 数据工具：`python3 ~/.claude/skills/seo-backlink-builder/scripts/backlinks.py`（下文简写 `bl`），数据默认放在当前项目的 `./backlinks/`

字段与状态枚举 → `references/data-schema.md`。提交时的规则与异常处理 → `references/rules.md`。

## 流程

### 0. 初始化（首次）

```bash
bl init
bl add-site <slug> --domain example.com --brand "Example"
```

然后**补全资料卡** `backlinks/sites/<slug>/profile.json`：先读用户网站首页、关于页、产品页，总结出品牌词、3–8 个标签、约 200 词的英文介绍、注册用邮箱、上线日期、重点推的内页。给用户过目确认。

### 1. 建外链库

1. **挖竞品外链** → 见 `references/competitor-mining.md`（补充）。每个竞品导出一份域名或 URL 列表，然后：
   ```bash
   bl import competitor1.csv --competitor competitor1.com
   ```
2. **逐站判断**：对 `library.json` 里 `conclusion=unclassified` 的条目，打开该站点判断并更新字段：
   - `conclusion`：free / paid / unusable（每站只有一个结论）
   - `method`：direct（不用注册）/ register（要注册账号）
   - `scope`（仅 unusable）：`page` = 只是竞品那一页留不了链接（编辑写的文章、评论关了），以后碰到该站别的页还要重看；`site` = 整站不行，以后直接跳过
   - `evidence`：**判断依据，必填**，写看到了什么
   - `source_level`：auto（只看页面自动判断）/ reviewed（在浏览器里实际看过）/ tested（真提交过）。之后有更可靠的证据就往上升级
   - 顺手记下：`submit_url`、`needs_account`、`how_to`、`requirements`（介绍字数、人称等）、`category`、`weight`、`competitor_link_rel`、`has_paid_tier`
   - 规则见 `references/rules.md` §1，命中任一条就判 unusable 或 paid
3. 每判断完 20 个左右就跑一次 `bl validate`。

### 2. 每日提交

```bash
bl plan <slug> --limit 15      # 库里免费、台账里还没有的，直接提交类和高权重优先
```

对每个站，按这个顺序做：

0. **先查是否已经在了**（老站必做）：站内搜品牌名、猜 `/tool/<slug>` 等页面。已在就写 `status=existing` 加 `indexed.url`，不重复提交
1. 打开 `submit_url`（没有就自己找："Submit"、"Add your tool"、"Launch"、"List your product" 等入口）
2. 需要账号就用资料卡邮箱注册，再登录。确认邮件请用户代收，或者用已接入的邮箱工具
3. **按该站要求重写介绍**，不要一段到处贴：字数上限或下限、第三人称、禁用 We/Our/I、禁止夸张用语、语言（含繁体中文）。把要求写回 library 的 `requirements`
4. 填表（含 Notion 表单、多步长表单）并提交
5. 碰到验证码 → 停下来请用户点，点完继续
6. 异常按 `references/rules.md` §2 处理。**提交后页面报错不要轻信，回去核查是否已经上线**
7. 写台账（`ledger.json`）：成功写 `status=submitted`、`submitted_at`；卡在要人处理写 `needs_human` 或 `needs_login` 加 `notes`；跳过写 `skipped` 加 `skip_reason`
8. 同步更新 library：提交过的站 `source_level` 升为 `tested`；新踩的坑追加到 `pitfalls`，同时写进 `backlinks/lessons.md`

建议每天 ≥10 个。一个站最多花 ~10 分钟，超过就记成 `needs_human` 写明卡点，然后换下一个。

### 3. 每日回访

```bash
bl due <slug>                  # 列出今天该回访的；查满 7 次未收录会自动标 not_indexed
```

对每个条目：
1. 站内搜品牌名；按产品名 slug 猜页面 URL（如 `/tool/<slug>`、`/products/<slug>`）；查看最新列表页；必要时用 `site:外链站 品牌名` 搜索
2. 找到收录页后，检查指向我们网站的 `<a>` 标签：`rel` 含 nofollow / ugc / sponsored 记为 nofollow，否则记 dofollow；同时记下链到我们哪一页
3. 记录：
   ```bash
   bl recheck <slug> <domain> --found <收录页URL> --rel dofollow --target /some-page --note "站内搜品牌名命中"
   bl recheck <slug> <domain> --miss --note "站内搜无结果；/tool/xxx 404"
   ```
   每次都写清楚**查了什么**。没有真正找到收录页 URL 的，一律不算上链

### 4. 报表

```bash
bl validate && bl report       # 生成 backlinks/reports/report-YYYY-MM-DD.html
```

报表内容：外链库总览（结论构成、来源级别、清单可筛选），以及每个网站的已拿到外链、收录率、等审核和复查进度、要人动手、跳过原因、平均上链天数、库里还没发的免费站数。完成后把报表路径和当日摘要告诉用户：提交几个、新收录几个、哪些需要他处理。

### 5. 扩库与复用

- 新网站：`bl add-site` 之后直接复用同一个外链库，从第 2 步开始
- 用户发来新的竞品或外链站：`bl import` 进来，再走第 1 步判断
- 每次运行前先读 `backlinks/lessons.md`，已知的坑直接判定，不再浪费时间

## 质量自检

- [ ] 每个有结论的库条目都有 `evidence` 和 `source_level`
- [ ] 每个 unusable 都有 `scope`
- [ ] 每个跳过都有 `skip_reason`
- [ ] 每个已收录都有收录页 URL 和 rel
- [ ] 新踩的坑已经写进 `lessons.md` 和对应条目的 `pitfalls`
- [ ] `bl validate` 输出 OK

## 边界

- 只做免费且正当的提交，信息真实。不刷量，不用一次性虚假身份，不绕过验证码
- 不在用户电脑上安装外链站要求的软件；不付费；不做"先挂对方链接"的互链（新站阶段）
- 出处 → `references/source.md`
