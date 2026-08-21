# 个人主页

学术主页 + 博客，纯静态，托管在 GitHub Pages。

Markdown 写内容 → `build.py` 生成静态 HTML 到 `docs/` → 推到 GitHub 就上线。
没有 Ruby、没有 Node、没有 CI，依赖只有 `markdown` / `pyyaml` / `jinja2`（都已装在 conda env `photonics` 里）。

## 日常两条命令

```bash
PY=/opt/homebrew/Caskroom/miniforge/base/envs/photonics/bin/python
$PY build.py --serve      # 构建 + 本地预览 http://localhost:8000
$PY build.py              # 只构建
```

## 目录

| 路径          | 作用                                                        |
| ------------- | ----------------------------------------------------------- |
| `site.yaml`   | 名字、单位、外链、导航，以及 **News / Publications / Talks / Awards** 四份数据 |
| `content/`    | 静态页面：`index.md`(首页 About)、`cv.md`；`publications.md` / `talks.md` / `awards.md` / `blog.md` **只放各页的开头语**，条目本身在 `site.yaml` |
| `posts/`      | 博客文章，文件名必须是 `YYYY-MM-DD-标题-slug.md`             |
| `assets/`     | CSS、头像、favicon、CV PDF —— 原样拷到 `docs/assets/`        |
| `templates/`  | jinja2 模板，改版式才动                                      |
| `docs/`       | **生成物，别手改**，每次构建会整个删掉重建                   |

## 加一篇博客

在 `posts/` 下新建 `2026-09-01-my-post.md`：

```markdown
---
title: "文章标题"
summary: "列表页显示的一句话摘要"
tags: [modulator, simulation]
math: true      # 要写公式才加，会引入 MathJax
draft: true     # 加上就不发布，写到一半可以留着
---

正文。支持 `$V_\pi$` 行内公式、$$...$$ 独立公式、```python 代码高亮、表格、图片。
图片放 assets/ 里，用 ![说明](/assets/figure.png) 引用。
```

## 加论文 / talk / 奖项 / News

全部在 `site.yaml` 里，按 `year` 自动倒序分组，页面不用动：

| 想加什么 | 改哪个 key | 备注 |
| -------- | ---------- | ---- |
| 论文     | `publications:` | 作者里用 `**你的名字**` 自动加粗；`type:` 填 journal / conference / preprint |
| 报告     | `talks:`        | `type:` 填 invited / contributed / poster，invited 会高亮 |
| 奖项     | `awards:`       | `note:` 可留空 |
| 首页动态 | `news:`         | `text:` 支持 Markdown（能写链接和加粗）；超过 `news_limit` 条自动折叠成 “Earlier news” |

所有条目的 `links:` 里 url 留空的不会显示，所以模板可以先摆着占位。

想合并页面（比如 Awards 不单独占一页、塞进 CV），改 `site.yaml` 的 `nav:` 删掉那一行即可，
页面本身还会生成，只是不出现在导航里。

## 首次部署到 GitHub Pages

1. 在 GitHub 新建仓库，名字必须正好是 **`yanglan2004.github.io`**（public，不要勾 README）。
2. 本地：

   ```bash
   cd ~/Desktop/personal-site
   git init -b main
   git add .
   git commit -m "Initial site"
   git remote add origin https://github.com/yanglan2004/yanglan2004.github.io.git
   git push -u origin main
   ```

3. 仓库页 → **Settings → Pages** → Source 选 `Deploy from a branch`，
   Branch 选 `main`，文件夹选 **`/docs`** → Save。
4. 一两分钟后访问 `https://yanglan2004.github.io`。
5. 回来把 `site.yaml` 里的 `url:` 改成这个真实地址（RSS 用），重新构建再推一次。

以后每次更新：

```bash
PY=/opt/homebrew/Caskroom/miniforge/base/envs/photonics/bin/python
$PY build.py && git add -A && git commit -m "Update" && git push
```

> 记得 `docs/` 也要提交 —— GitHub Pages 就是直接 serve 这个目录，不要把它写进 `.gitignore`。
