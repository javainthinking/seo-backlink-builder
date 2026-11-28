# 数据结构

全部是 JSON，Agent 可以直接编辑。改完运行 `bl validate` 校验。日期统一用 `YYYY-MM-DD`。

```
backlinks/
├── library.json
├── lessons.md
├── reports/report-YYYY-MM-DD.html
└── sites/<slug>/
    ├── profile.json
    └── ledger.json
```

## library.json — 外链库

```json
{
  "updated": "2026-11-04",
  "entries": {
    "producthunt.com": {
      "domain": "producthunt.com",
      "conclusion": "free",            // free | paid | unusable | unclassified
      "method": "register",            // direct | register | unknown
      "scope": null,                   // 仅 unusable：page | site
      "category": "导航与产品发布类",   // 自建类 / 导航与产品发布类 / 社区论坛类 / 目录类 / 新闻稿类 …
      "weight": 89,                    // DR/DA，没查到填 null
      "competitor_link_rel": "dofollow",
      "source_level": "tested",        // auto | reviewed | tested
      "evidence": "注册后 /posts/new 可发布，竞品 launch 页带 dofollow 链接",
      "submit_url": "https://www.producthunt.com/posts/new",
      "needs_account": true,
      "how_to": "注册 → Submit → 填 tagline(60字符) + description",
      "requirements": "tagline ≤60 字符；需要 logo 240x240",
      "has_paid_tier": false,
      "pitfalls": ["新账号需要等 1 周才能 launch"],
      "found_via": ["competitor1.com"],
      "added": "2026-10-20",
      "updated": "2026-11-04"
    }
  }
}
```

| 字段 | 含义 |
|---|---|
| conclusion | 每站只有一个结论：免费能发 / 要付费 / 留不下链接 / 还没判断 |
| scope | `page`：只是竞品那一页留不了链接，以后碰到这个站的别的页面要重新看；`site`：整站不行，以后直接跳过 |
| source_level | 结论可信度：`tested` 真提交过 > `reviewed` 人在浏览器里看过 > `auto` 只看页面自动判断 |
| evidence | 判断依据，必填（unclassified 除外） |

## profile.json — 网站资料卡

```json
{
  "slug": "memeai",
  "domain": "memeaivideo.com",
  "brand": "Meme AI Video",
  "tags": ["AI video generator", "meme maker"],
  "intro_en": "~200 词英文介绍，作为改写各站介绍的底稿",
  "email": "hello@example.com",
  "launch_date": "2026-10-21",
  "target_pages": [
    {"path": "/", "note": "首页"},
    {"path": "/why-would-i-deceive-you", "note": "单独推的内页"}
  ]
}
```

## ledger.json — 台账（一个外链站一行）

```json
{
  "entries": {
    "stackshare.io": {
      "status": "indexed",             // 见下表
      "submitted_at": "2026-11-04",
      "updated": "2026-11-04",
      "notes": "",
      "skip_reason": "",
      "submitted_text": "实际提交的介绍（便于复用和排查）",
      "rechecks": [
        {"at": "2026-11-04 16:10", "result": "found", "note": "站内搜品牌名命中"}
      ],
      "indexed": {
        "url": "https://stackshare.io/why-would-i-deceive-you-meme-ai-video-generator",
        "rel": "dofollow",
        "target_page": "/why-would-i-deceive-you",
        "found_at": "2026-11-04"
      }
    }
  }
}
```

| status | 含义 | 必填 |
|---|---|---|
| todo | 计划提交，还没动 | — |
| needs_login | 卡在登录（邮件确认、风控） | notes |
| needs_human | 需要用户处理（社区先发帖、人工审核材料等） | notes |
| submitted | 已提交，等对方审核 | submitted_at |
| indexed | 找到收录页 | submitted_at, indexed.url |
| not_indexed | 回访 7 次仍未收录 | submitted_at |
| skipped | 跳过 | skip_reason |
| existing | 提交前站内搜到我们已经在了（老站常见），不重复提交，不计入收录率 | indexed.url |

收录率 = indexed ÷（submitted + indexed + not_indexed）。
