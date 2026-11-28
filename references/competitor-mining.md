# 挖竞品外链（补充）

视频只讲了"从 4 个竞品网站的外链里挖出来"，没讲用什么工具。下面是可行的做法，按推荐程度排。

## 选竞品

- 和用户网站同品类、同目标市场的 2–4 个网站，最好是上线 1–3 年、有一定排名的
- 搜索 `<核心关键词> alternative`、`<核心关键词> tool` 看谷歌前几名
- 让用户确认竞品列表

## 拿外链列表

1. **用户已有 SEO 工具账号**（Ahrefs、Semrush、Moz、Similarweb）：请用户导出竞品的 Referring Domains 或 Backlinks CSV，直接 `bl import`。脚本会自动识别 `Referring domain` / `Domain` / `Source URL` / `URL` 列
2. **免费查询页**：Ahrefs Free Backlink Checker、Semrush 免费额度、Moz Link Explorer 免费额度。在浏览器里打开查询竞品域名，把结果里的来源域名整理成 txt（一行一个），然后 import。免费版通常只显示前 100 条，多个竞品叠加起来也够用
3. **反查展示页**：竞品官网的 "Featured on"、"As seen on" 和页脚徽章，通常就是它提交过的目录站
4. **搜索**：`"竞品品牌名" -site:竞品域名`，从结果里挑目录、导航、产品发布类网站
5. **同类目录站合集**：搜 `AI tools directory list`、`startup directories list`、`SaaS directories submit`，把合集里的站一并 import

## 导入格式

txt 每行一个域名或 URL：
```
producthunt.com
https://www.saashub.com/some-page
```

```bash
bl import competitorA.txt --competitor competitorA.com
```

重复的域名会合并，`found_via` 记录它出现在哪几个竞品里。出现在多个竞品里的站通常更值得优先判断。

## 权重

`weight` 用 DR（Ahrefs）或 DA（Moz）。可以用免费查询页查（如 Ahrefs Website Authority Checker），查不到就填 null，不要编。
