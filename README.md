# seo-backlink-builder

A Claude Code skill for building free backlinks for an indie / SaaS website (Google SEO). Claude mines competitor backlinks into a reusable link library, judges each site (free / paid / unusable, with evidence), submits your site one by one in a real browser, keeps a ledger, rechecks daily whether the link went live, and generates an HTML report.

为海外独立站自动建设免费外链：建外链库 → 逐站判断 → 浏览器逐个提交 → 台账 → 每日回访 → 报表。外链库多站复用，踩过的坑写回规则。

The workflow was distilled (with [video-to-skill](https://github.com/javainthinking/video-to-skill)) from a WeChat Channels video by 陈朝歌chen; see `references/source.md`.

## Install

```bash
git clone https://github.com/javainthinking/seo-backlink-builder ~/.claude/skills/seo-backlink-builder
```

Needs a browser automation tool in Claude Code (Playwright MCP, gstack `/browse`, Claude in Chrome…). The data script is Python 3 standard library only.

## Usage

```
/seo-backlink-builder example.com
```

Data lives in `./backlinks/` of your project:

```bash
bl() { python3 ~/.claude/skills/seo-backlink-builder/scripts/backlinks.py "$@"; }
bl init
bl add-site mysite --domain example.com --brand "Example"
bl import competitor.txt --competitor competitor.com
bl plan mysite --limit 15        # what to submit today
bl recheck mysite somedir.com --found https://somedir.com/tool/example --rel dofollow
bl due mysite                    # what to recheck today
bl validate && bl report         # HTML report
```

## Rules it follows

- Free, honest submissions only: no paying, no fake identities, no captcha bypass (the user clicks captchas)
- No software installs required by directories; no reciprocal links by default
- Every conclusion has evidence and a confidence level (auto / reviewed / tested); every skip has a reason
- For existing sites, check whether you're already listed before submitting (`existing` status)

## Layout

```
SKILL.md                          workflow
scripts/backlinks.py              library / ledger / plan / recheck / report CLI
references/data-schema.md         JSON fields and statuses
references/rules.md               screening rules and edge cases
references/competitor-mining.md   how to get competitor backlinks
references/source.md              origin of the method
```
