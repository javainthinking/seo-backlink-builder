#!/usr/bin/env python3
"""
seo-backlink-builder 数据工具（仅用 Python 标准库）。

数据目录（默认 ./backlinks，可用 --dir 指定）:
  library.json              外链库：所有候选外链网站及结论
  lessons.md                踩坑规则（越攒越多）
  sites/<slug>/profile.json 目标网站资料卡
  sites/<slug>/ledger.json  该网站的外链台账

命令:
  init                                   初始化数据目录
  add-site <slug> --domain D [--brand B] 新建目标网站（资料卡模板 + 空台账）
  import <file> --competitor NAME        导入竞品外链（csv/txt，自动提取域名去重）
  plan <slug> [--limit N]                列出今天可提交的免费外链站（库里有、台账里没有）
  recheck <slug> <domain> (--found URL [--rel dofollow|nofollow] [--target /page] | --miss) [--note TEXT]
                                         记录一次回访
  due <slug>                             列出今天该回访的条目；查满 7 次未收录自动标 not_indexed
  validate                               校验字段与枚举值
  stats [<slug>]                         打印统计
  report [--out FILE]                    生成 HTML 报表（外链库 + 各网站进度）

字段与状态定义见 references/data-schema.md。
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import html
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

MAX_RECHECKS = 7

CONCLUSIONS = {"free": "免费类", "paid": "付费类", "unusable": "不可用", "unclassified": "未判断"}
METHODS = {"direct": "直接提交", "register": "注册账号提交", "unknown": "未知"}
SOURCE_LEVELS = {"tested": "提交实测", "reviewed": "人工复核", "auto": "自动预判"}
SCOPES = {"page": "页面级", "site": "整站级"}
STATUSES = {
    "todo": "待提交",
    "needs_login": "待登录",
    "needs_human": "要人动手",
    "submitted": "等对方审核",
    "indexed": "已收录",
    "not_indexed": "未收录",
    "skipped": "跳过",
    "existing": "历史已有",
}


def today() -> str:
    return dt.date.today().isoformat()


def load(p: Path, default):
    if not p.exists():
        return default
    return json.loads(p.read_text(encoding="utf-8"))


def save(p: Path, data) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(p)


def norm_domain(s: str) -> str | None:
    s = s.strip().strip('"').lower()
    if not s or s.startswith("#"):
        return None
    if "://" not in s:
        s = "http://" + s
    host = urlparse(s).hostname or ""
    host = host.removeprefix("www.")
    if "." not in host or not re.fullmatch(r"[a-z0-9.-]+", host):
        return None
    return host


class Store:
    def __init__(self, root: Path):
        self.root = root

    @property
    def lib_path(self) -> Path:
        return self.root / "library.json"

    def library(self) -> dict:
        return load(self.lib_path, {"updated": None, "entries": {}})

    def save_library(self, lib: dict) -> None:
        lib["updated"] = today()
        save(self.lib_path, lib)

    def site_dir(self, slug: str) -> Path:
        return self.root / "sites" / slug

    def sites(self) -> list[str]:
        d = self.root / "sites"
        return sorted(p.name for p in d.iterdir() if (p / "profile.json").exists()) if d.exists() else []

    def profile(self, slug: str) -> dict:
        p = self.site_dir(slug) / "profile.json"
        if not p.exists():
            sys.exit(f"没有这个网站：{slug}（先运行 add-site）")
        return load(p, {})

    def ledger(self, slug: str) -> dict:
        return load(self.site_dir(slug) / "ledger.json", {"entries": {}})

    def save_ledger(self, slug: str, led: dict) -> None:
        save(self.site_dir(slug) / "ledger.json", led)


def new_lib_entry(domain: str) -> dict:
    return {
        "domain": domain,
        "conclusion": "unclassified",
        "method": "unknown",
        "category": "",
        "weight": None,
        "competitor_link_rel": "",
        "source_level": "auto",
        "scope": None,
        "evidence": "",
        "submit_url": "",
        "needs_account": None,
        "how_to": "",
        "requirements": "",
        "has_paid_tier": False,
        "pitfalls": [],
        "found_via": [],
        "added": today(),
        "updated": today(),
    }


# ---------------------------------------------------------------- 命令

def cmd_init(st: Store, a) -> None:
    st.root.mkdir(parents=True, exist_ok=True)
    if not st.lib_path.exists():
        st.save_library({"updated": None, "entries": {}})
    lessons = st.root / "lessons.md"
    if not lessons.exists():
        lessons.write_text(
            "# 踩坑规则\n\n每踩一次坑追加一条。格式：\n"
            "- [YYYY-MM-DD] 现象 → 判定/处理（例：domain.com）\n\n",
            encoding="utf-8",
        )
    (st.root / "sites").mkdir(exist_ok=True)
    print(f"已初始化：{st.root}")


def cmd_add_site(st: Store, a) -> None:
    d = st.site_dir(a.slug)
    if (d / "profile.json").exists():
        sys.exit(f"已存在：{d}")
    save(d / "profile.json", {
        "slug": a.slug,
        "domain": a.domain,
        "brand": a.brand or "",
        "tags": [],
        "intro_en": "",
        "email": "",
        "launch_date": "",
        "target_pages": [{"path": "/", "note": "首页"}],
    })
    st.save_ledger(a.slug, {"entries": {}})
    print(f"已创建 {d}/profile.json，请补全资料卡（品牌词、标签、200 词英文介绍、邮箱）")


def cmd_import(st: Store, a) -> None:
    lib = st.library()
    ents = lib["entries"]
    text = Path(a.file).read_text(encoding="utf-8", errors="replace")
    domains: list[str] = []
    if a.file.lower().endswith(".csv"):
        rows = list(csv.reader(text.splitlines()))
        if rows:
            header = [h.strip().lower() for h in rows[0]]
            pref = ["referring domain", "domain", "source url", "referring page url", "url", "source"]
            col = next((header.index(h) for h in pref if h in header), None)
            body = rows[1:] if col is not None else rows
            for r in body:
                cells = [r[col]] if col is not None and col < len(r) else r
                for c in cells:
                    dm = norm_domain(c)
                    if dm:
                        domains.append(dm)
                        break
    else:
        for line in text.splitlines():
            dm = norm_domain(line.split()[0]) if line.strip() else None
            if dm:
                domains.append(dm)

    added = merged = 0
    for dm in dict.fromkeys(domains):
        if dm == norm_domain(a.competitor or ""):
            continue
        e = ents.get(dm)
        if e is None:
            e = ents[dm] = new_lib_entry(dm)
            added += 1
        else:
            merged += 1
        if a.competitor and a.competitor not in e["found_via"]:
            e["found_via"].append(a.competitor)
    st.save_library(lib)
    print(f"读取 {len(domains)} 条，新增 {added} 个网站，已存在 {merged} 个。外链库共 {len(ents)} 个。")


def cmd_plan(st: Store, a) -> None:
    st.profile(a.slug)
    lib = st.library()["entries"]
    led = st.ledger(a.slug)["entries"]
    cands = [e for d, e in lib.items() if e["conclusion"] == "free" and d not in led]
    cands.sort(key=lambda e: (e["method"] != "direct", -(e["weight"] or 0)))
    for e in cands[: a.limit]:
        print(f"{e['domain']:<32} 权重 {e['weight'] if e['weight'] is not None else '-':>4}  "
              f"{METHODS.get(e['method'], e['method'])}  {e['submit_url'] or ''}")
    print(f"\n可提交 {len(cands)} 个，列出前 {min(a.limit, len(cands))} 个。")


def cmd_recheck(st: Store, a) -> None:
    led = st.ledger(a.slug)
    e = led["entries"].get(a.domain)
    if not e:
        sys.exit(f"台账里没有 {a.domain}")
    rec = {"at": dt.datetime.now().strftime("%Y-%m-%d %H:%M"), "result": "found" if a.found else "miss", "note": a.note or ""}
    e.setdefault("rechecks", []).append(rec)
    if a.found:
        e["status"] = "indexed"
        e["indexed"] = {"url": a.found, "rel": a.rel or "unknown", "target_page": a.target or "", "found_at": today()}
        print(f"{a.domain} → 已收录（{a.rel or 'rel 未知'}）")
    else:
        misses = sum(1 for r in e["rechecks"] if r["result"] == "miss")
        if misses >= MAX_RECHECKS and e["status"] == "submitted":
            e["status"] = "not_indexed"
            print(f"{a.domain} → 已查 {misses} 次未收录，标记为 not_indexed")
        else:
            print(f"{a.domain} → 未收录（第 {misses}/{MAX_RECHECKS} 次）")
    st.save_ledger(a.slug, led)


def cmd_due(st: Store, a) -> None:
    led = st.ledger(a.slug)
    t = today()
    due, changed = [], False
    for d, e in led["entries"].items():
        if e.get("status") != "submitted":
            continue
        misses = sum(1 for r in e.get("rechecks", []) if r["result"] == "miss")
        if misses >= MAX_RECHECKS:
            e["status"] = "not_indexed"
            changed = True
            continue
        last = max((r["at"][:10] for r in e.get("rechecks", [])), default="")
        if last != t:
            due.append((d, misses, e.get("submitted_at", "")))
    if changed:
        st.save_ledger(a.slug, led)
    for d, m, s in sorted(due, key=lambda x: x[2]):
        print(f"{d:<32} 提交于 {s}  已查 {m}/{MAX_RECHECKS}")
    print(f"\n今天待回访 {len(due)} 个。")


def cmd_validate(st: Store, a) -> None:
    errs = []
    for d, e in st.library()["entries"].items():
        if e.get("conclusion") not in CONCLUSIONS:
            errs.append(f"library {d}: conclusion={e.get('conclusion')}")
        if e.get("method") not in METHODS:
            errs.append(f"library {d}: method={e.get('method')}")
        if e.get("source_level") not in SOURCE_LEVELS:
            errs.append(f"library {d}: source_level={e.get('source_level')}")
        if e.get("conclusion") == "unusable" and e.get("scope") not in SCOPES:
            errs.append(f"library {d}: 不可用必须写 scope=page|site")
        if e.get("conclusion") != "unclassified" and not e.get("evidence"):
            errs.append(f"library {d}: 有结论但缺 evidence（判断依据）")
    for slug in st.sites():
        for d, e in st.ledger(slug)["entries"].items():
            s = e.get("status")
            if s not in STATUSES:
                errs.append(f"{slug} {d}: status={s}")
            if s == "skipped" and not e.get("skip_reason"):
                errs.append(f"{slug} {d}: 跳过必须写 skip_reason")
            if s in ("indexed", "existing") and not (e.get("indexed") or {}).get("url"):
                errs.append(f"{slug} {d}: 已收录/历史已有必须有收录页 URL")
            if s in ("submitted", "indexed", "not_indexed") and not e.get("submitted_at"):
                errs.append(f"{slug} {d}: 缺 submitted_at")
    print("\n".join(errs) if errs else "OK")
    if errs:
        sys.exit(1)


# ---------------------------------------------------------------- 统计

def lib_stats(lib: dict) -> dict:
    ents = list(lib["entries"].values())
    c = lambda **kw: sum(1 for e in ents if all(e.get(k) == v for k, v in kw.items()))
    return {
        "total": len(ents),
        "free": c(conclusion="free"),
        "free_direct": c(conclusion="free", method="direct"),
        "free_register": c(conclusion="free", method="register"),
        "free_unknown": c(conclusion="free", method="unknown"),
        "paid": c(conclusion="paid"),
        "free_with_paid_tier": c(conclusion="free", has_paid_tier=True),
        "unusable": c(conclusion="unusable"),
        "unusable_page": c(conclusion="unusable", scope="page"),
        "unusable_site": c(conclusion="unusable", scope="site"),
        "unclassified": c(conclusion="unclassified"),
        "by_source": {k: c(source_level=k) for k in SOURCE_LEVELS},
    }


def site_stats(st: Store, slug: str, lib: dict) -> dict:
    led = st.ledger(slug)["entries"]
    ents = list(led.values())
    cnt = lambda s: sum(1 for e in ents if e.get("status") == s)
    indexed = [e for e in ents if e.get("status") == "indexed"]
    submitted_total = sum(1 for e in ents if e.get("status") in ("submitted", "indexed", "not_indexed"))
    days = []
    for e in indexed:
        try:
            d0 = dt.date.fromisoformat(e["submitted_at"][:10])
            d1 = dt.date.fromisoformat(e["indexed"]["found_at"][:10])
            days.append((d1 - d0).days)
        except Exception:
            pass
    free_left = sum(1 for d, e in lib["entries"].items()
                    if e["conclusion"] == "free" and d not in led)
    rel = lambda r: sum(1 for e in indexed if (e.get("indexed") or {}).get("rel") == r)
    return {
        "ledger": len(ents),
        "indexed": len(indexed),
        "dofollow": rel("dofollow"),
        "nofollow": rel("nofollow"),
        "rel_unknown": len(indexed) - rel("dofollow") - rel("nofollow"),
        "submitted": cnt("submitted"),
        "submitted_total": submitted_total,
        "rate": (len(indexed) / submitted_total) if submitted_total else 0,
        "needs_human": cnt("needs_human") + cnt("needs_login") + cnt("todo"),
        "skipped": cnt("skipped"),
        "existing": cnt("existing"),
        "not_indexed": cnt("not_indexed"),
        "avg_days": (sum(days) / len(days)) if days else None,
        "same_day": sum(1 for x in days if x == 0),
        "free_left": free_left,
    }


def cmd_stats(st: Store, a) -> None:
    lib = st.library()
    print(json.dumps({"library": lib_stats(lib)}, ensure_ascii=False, indent=1))
    for slug in ([a.slug] if a.slug else st.sites()):
        print(json.dumps({slug: site_stats(st, slug, lib)}, ensure_ascii=False, indent=1))


# ---------------------------------------------------------------- 报表

CSS = """
:root{--bg:#f6f7f9;--card:#fff;--fg:#1d2330;--mut:#6b7280;--line:#e5e7eb;--blue:#2563eb;--green:#16a34a;--orange:#ea580c;--gray:#9ca3af;--amber:#d97706}
@media (prefers-color-scheme:dark){:root{--bg:#0f1218;--card:#171b23;--fg:#e5e7eb;--mut:#9ca3af;--line:#2a303b}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:14px/1.5 -apple-system,BlinkMacSystemFont,"PingFang SC","Segoe UI",sans-serif}
header{padding:20px 24px;border-bottom:1px solid var(--line);display:flex;gap:16px;align-items:center;flex-wrap:wrap}
header h1{font-size:18px;margin:0}header .mut{color:var(--mut);font-size:12px}
nav{margin-left:auto;display:flex;gap:6px;flex-wrap:wrap}nav button{border:1px solid var(--line);background:var(--card);color:var(--fg);padding:6px 12px;border-radius:8px;cursor:pointer}
nav button.on{background:var(--blue);color:#fff;border-color:var(--blue)}
main{padding:20px 24px;max-width:1280px;margin:0 auto}section{display:none}section.on{display:block}
h2{font-size:16px;margin:24px 0 10px}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px}.card .k{color:var(--mut);font-size:12px}
.card .v{font-size:28px;font-weight:700;margin:2px 0}.card .s{color:var(--mut);font-size:12px}
.dot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:6px}
.tw{overflow-x:auto;background:var(--card);border:1px solid var(--line);border-radius:12px}
table{border-collapse:collapse;width:100%;min-width:720px}th,td{padding:8px 10px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
th{color:var(--mut);font-weight:500;font-size:12px;white-space:nowrap}tr:last-child td{border-bottom:0}
.tag{display:inline-block;padding:1px 8px;border-radius:999px;font-size:12px;background:var(--line)}
.free{color:var(--blue)}.paid{color:var(--orange)}.unusable{color:var(--gray)}.indexed{color:var(--green)}.submitted{color:var(--amber)}
.bar{height:6px;background:var(--line);border-radius:3px;width:90px;display:inline-block;vertical-align:middle}.bar i{display:block;height:100%;background:var(--amber);border-radius:3px}
.filters{display:flex;gap:8px;margin:8px 0;flex-wrap:wrap}.filters input,.filters select{padding:6px 10px;border:1px solid var(--line);border-radius:8px;background:var(--card);color:var(--fg)}
.small{font-size:12px;color:var(--mut)}
@media (max-width:640px){header,main{padding:16px}}
"""

JS = """
document.querySelectorAll('nav button').forEach(b=>b.onclick=()=>{
 document.querySelectorAll('nav button,section').forEach(x=>x.classList.remove('on'));
 b.classList.add('on');document.getElementById(b.dataset.t).classList.add('on');});
const q=document.getElementById('q'),f=document.getElementById('f');
function flt(){const s=q.value.toLowerCase(),c=f.value;
 document.querySelectorAll('#libtable tbody tr').forEach(r=>{
  r.style.display=(!s||r.textContent.toLowerCase().includes(s))&&(!c||r.dataset.c===c)?'':'none';});}
if(q){q.oninput=flt;f.onchange=flt;}
"""


def esc(x) -> str:
    return html.escape("" if x is None else str(x))


def card(k, v, s="", color=None) -> str:
    dot = f'<span class="dot" style="background:var(--{color})"></span>' if color else ""
    return f'<div class="card"><div class="k">{dot}{esc(k)}</div><div class="v">{esc(v)}</div><div class="s">{esc(s)}</div></div>'


def table(headers: list[str], rows: list[list[str]], tid: str = "", row_attrs: list[str] | None = None) -> str:
    th = "".join(f"<th>{esc(h)}</th>" for h in headers)
    body = ""
    for i, r in enumerate(rows):
        attr = row_attrs[i] if row_attrs else ""
        body += f"<tr {attr}>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>"
    if not rows:
        body = f'<tr><td colspan="{len(headers)}" class="small">暂无</td></tr>'
    return f'<div class="tw"><table id="{tid}"><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div>'


def render_library(lib: dict, st: Store) -> str:
    s = lib_stats(lib)
    used: dict[str, list[str]] = {}
    for slug in st.sites():
        for d, e in st.ledger(slug)["entries"].items():
            used.setdefault(d, []).append(f"{slug}:{STATUSES.get(e.get('status'), e.get('status'))}")
    confirmed = sum(1 for d in used if any("已收录" in x for x in used[d]))
    out = '<div class="cards">'
    out += card("外链库网站总数", s["total"], f"未判断 {s['unclassified']}")
    out += card("免费类", s["free"], f"直接提交 {s['free_direct']} · 要注册 {s['free_register']} · 方式未知 {s['free_unknown']}", "blue")
    out += card("付费类", s["paid"], f"另有 {s['free_with_paid_tier']} 个免费站带付费加速档", "orange")
    out += card("不可用", s["unusable"], f"页面级 {s['unusable_page']} · 整站级 {s['unusable_site']}", "gray")
    out += card("提交后确认收录", confirmed, "至少给一个网站上过链", "green")
    out += "</div>"
    bs = s["by_source"]
    out += f'<p class="small">结论来源：提交实测 {bs["tested"]} · 人工复核 {bs["reviewed"]} · 自动预判 {bs["auto"]}（可信度依次降低）</p>'

    rows, attrs = [], []
    ents = sorted(lib["entries"].values(), key=lambda e: (["free", "paid", "unclassified", "unusable"].index(e["conclusion"]), -(e["weight"] or 0)))
    for e in ents:
        concl = CONCLUSIONS[e["conclusion"]] + (f"（{SCOPES[e['scope']]}）" if e["conclusion"] == "unusable" and e.get("scope") in SCOPES else "")
        rows.append([
            f"<b>{esc(e['domain'])}</b>" + (f'<div class="small">{esc(e["submit_url"])}</div>' if e.get("submit_url") else ""),
            f'<span class="{e["conclusion"]}">{esc(concl)}</span>' + (' <span class="tag">有付费档</span>' if e.get("has_paid_tier") else ""),
            esc(METHODS.get(e["method"], e["method"])),
            esc(e.get("category")),
            esc(e.get("weight") if e.get("weight") is not None else "—"),
            esc(e.get("competitor_link_rel") or "—"),
            esc(SOURCE_LEVELS.get(e.get("source_level"), "")),
            f'<span class="small">{esc(e.get("evidence"))}</span>'
            + (f'<div class="small">要求：{esc(e["requirements"])}</div>' if e.get("requirements") else "")
            + "".join(f'<div class="small">⚠ {esc(p)}</div>' for p in e.get("pitfalls", [])),
            "<br>".join(esc(x) for x in used.get(e["domain"], [])) or "—",
        ])
        attrs.append(f'data-c="{e["conclusion"]}"')
    out += "<h2>外链库清单</h2>"
    out += '<div class="filters"><input id="q" placeholder="搜索网站 / 依据 / 类型"><select id="f"><option value="">全部结论</option>' + "".join(
        f'<option value="{k}">{v}</option>' for k, v in CONCLUSIONS.items()) + "</select></div>"
    out += table(["网站", "结论", "发外链方式", "业务类型", "权重", "竞品链接", "结论来源", "判断依据 / 要求 / 坑", "我们的使用情况"], rows, "libtable", attrs)
    return out


def render_site(st: Store, slug: str, lib: dict) -> str:
    p = st.profile(slug)
    led = st.ledger(slug)["entries"]
    s = site_stats(st, slug, lib)
    libe = lib["entries"]
    days_live = ""
    if p.get("launch_date"):
        try:
            days_live = f" · {p['launch_date']} 上线 · 今天是第 {(dt.date.today() - dt.date.fromisoformat(p['launch_date'])).days + 1} 天"
        except ValueError:
            pass
    out = f'<h2 style="margin-top:4px">{esc(p.get("brand") or slug)} <span class="small">{esc(p.get("domain"))}{esc(days_live)}</span></h2>'
    out += '<div class="cards">'
    out += card("已拿到的外链", s["indexed"], f"dofollow {s['dofollow']} · nofollow {s['nofollow']} · 未记录 {s['rel_unknown']}", "green")
    out += card("等对方审核", s["submitted"], "每天回访，查满 7 次未收录改为未收录", "amber")
    out += card("收录率", f"{s['rate']*100:.0f}%", f"提交过 {s['submitted_total']} 个，收录 {s['indexed']} 个", "green")
    out += card("要人动手", s["needs_human"], "待提交 / 待登录 / 需人工", "orange")
    out += card("跳过", s["skipped"], f"台账一共 {s['ledger']} 个外链网站", "gray")
    out += card("历史已有", s["existing"], "提交前就已上线的外链，不计入收录率", "green")
    avg = f"{s['avg_days']:.1f} 天" if s["avg_days"] is not None else "—"
    out += card("平均上链用时", avg, f"当天上链 {s['same_day']} 个")
    out += card("库里还没发的免费站", s["free_left"], "可用 plan 命令列出")
    out += "</div>"

    by = lambda st_: [(d, e) for d, e in led.items() if e.get("status") == st_]
    rows = []
    for d, e in sorted(by("indexed"), key=lambda x: x[1].get("indexed", {}).get("found_at", ""), reverse=True):
        ix = e.get("indexed", {})
        try:
            used = (dt.date.fromisoformat(ix["found_at"][:10]) - dt.date.fromisoformat(e["submitted_at"][:10])).days
            used = "当天" if used == 0 else f"{used} 天"
        except Exception:
            used = "—"
        rows.append([f"<b>{esc(d)}</b>", f'<a href="{esc(ix.get("url"))}">{esc(ix.get("url"))}</a>',
                     f'<span class="{"indexed" if ix.get("rel") == "dofollow" else "unusable"}">{esc(ix.get("rel"))}</span>',
                     esc(ix.get("target_page") or "首页"), esc(libe.get(d, {}).get("category", "")),
                     esc(e.get("submitted_at", "")[5:10]), esc(ix.get("found_at", "")[5:10]), esc(used)])
    out += "<h2>已拿到的外链</h2>" + table(["外链网站", "收录页", "链接属性", "链到我们哪一页", "业务类型", "提交", "发现收录", "用了几天"], rows)

    rows = [[f"<b>{esc(d)}</b>", f'<a href="{esc((e.get("indexed") or {}).get("url"))}">{esc((e.get("indexed") or {}).get("url"))}</a>',
             esc((e.get("indexed") or {}).get("rel")), f'<span class="small">{esc(e.get("notes", ""))}</span>']
            for d, e in sorted(by("existing"))]
    if rows:
        out += "<h2>历史已有（提交前就在）</h2>" + table(["外链网站", "页面", "链接属性", "备注"], rows)

    rows = []
    for d, e in sorted(by("submitted"), key=lambda x: x[1].get("submitted_at", "")):
        n = sum(1 for r in e.get("rechecks", []) if r["result"] == "miss")
        try:
            waited = (dt.date.today() - dt.date.fromisoformat(e["submitted_at"][:10])).days
        except Exception:
            waited = "—"
        last = (e.get("rechecks") or [{}])[-1]
        checked_today = last.get("at", "")[:10] == today()
        rows.append([f"<b>{esc(d)}</b>", f"{waited} 天",
                     f'<span class="bar"><i style="width:{n / MAX_RECHECKS * 100:.0f}%"></i></span> {n}/{MAX_RECHECKS}',
                     "已复查" if checked_today else "待复查",
                     f'<span class="small">{esc(last.get("note", ""))}</span>'])
    out += "<h2>等对方审核</h2>" + table(["外链网站", "等了几天", "复查进度", "今天", "最近一次查了什么"], rows)

    rows = [[f"<b>{esc(d)}</b>", esc(STATUSES[e["status"]]), f'<span class="small">{esc(e.get("notes", ""))}</span>']
            for st_ in ("needs_human", "needs_login", "todo") for d, e in by(st_)]
    out += "<h2>要人动手</h2>" + table(["外链网站", "状态", "说明"], rows)

    rows = [[f"<b>{esc(d)}</b>", f'<span class="small">{esc(e.get("skip_reason", ""))}</span>', esc(e.get("updated", ""))]
            for d, e in by("skipped")]
    out += "<h2>跳过</h2>" + table(["外链网站", "跳过原因", "日期"], rows)

    rows = [[f"<b>{esc(d)}</b>", esc(e.get("submitted_at", "")),
             f'<span class="small">{esc((e.get("rechecks") or [{}])[-1].get("note", ""))}</span>'] for d, e in by("not_indexed")]
    out += "<h2>未收录（查满 7 次）</h2>" + table(["外链网站", "提交", "最后一次回访"], rows)
    return out


def cmd_report(st: Store, a) -> None:
    lib = st.library()
    sites = st.sites()
    tabs = '<button class="on" data-t="lib">外链库</button>' + "".join(
        f'<button data-t="s-{esc(s)}">{esc(st.profile(s).get("brand") or s)}</button>' for s in sites)
    secs = f'<section id="lib" class="on">{render_library(lib, st)}</section>' + "".join(
        f'<section id="s-{esc(s)}">{render_site(st, s, lib)}</section>' for s in sites)
    doc = f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>外链报告</title><style>{CSS}</style></head>
<body><header><div><h1>外链报告</h1><div class="mut">生成于 {dt.datetime.now():%Y-%m-%d %H:%M} · 外链库 {len(lib['entries'])} 个网站 · {len(sites)} 个我们的网站</div></div>
<nav>{tabs}</nav></header><main>{secs}</main><script>{JS}</script></body></html>"""
    out = Path(a.out) if a.out else st.root / "reports" / f"report-{today()}.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(doc, encoding="utf-8")
    print(f"报表已生成：{out.resolve()}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", default="backlinks", help="数据目录（默认 ./backlinks）")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init")
    p = sub.add_parser("add-site"); p.add_argument("slug"); p.add_argument("--domain", required=True); p.add_argument("--brand")
    p = sub.add_parser("import"); p.add_argument("file"); p.add_argument("--competitor", default="")
    p = sub.add_parser("plan"); p.add_argument("slug"); p.add_argument("--limit", type=int, default=15)
    p = sub.add_parser("recheck"); p.add_argument("slug"); p.add_argument("domain")
    g = p.add_mutually_exclusive_group(required=True); g.add_argument("--found", metavar="URL"); g.add_argument("--miss", action="store_true")
    p.add_argument("--rel", choices=["dofollow", "nofollow", "unknown"]); p.add_argument("--target"); p.add_argument("--note")
    p = sub.add_parser("due"); p.add_argument("slug")
    sub.add_parser("validate")
    p = sub.add_parser("stats"); p.add_argument("slug", nargs="?")
    p = sub.add_parser("report"); p.add_argument("--out")
    a = ap.parse_args()
    st = Store(Path(a.dir).expanduser().resolve())
    if a.cmd != "init" and not st.lib_path.exists():
        sys.exit(f"数据目录未初始化：{st.root}（先运行 init）")
    {"init": cmd_init, "add-site": cmd_add_site, "import": cmd_import, "plan": cmd_plan, "recheck": cmd_recheck,
     "due": cmd_due, "validate": cmd_validate, "stats": cmd_stats, "report": cmd_report}[a.cmd](st, a)


if __name__ == "__main__":
    main()
