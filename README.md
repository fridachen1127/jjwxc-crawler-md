# jjwxc-crawler-md-only

一个精简版晋江小说 Markdown 导出工具。

本项目只支持抓取**免费且公开可访问的章节**，并保存为本地 `.md` 文件。它不支持、也不应被用于抓取付费章节、登录后可见章节、受访问限制的内容，或绕过网站规则。

## 功能

- 按小说 ID 抓取单本小说
- 输出每章独立的 Markdown 文件
- 可选择合并为一个完整 `.md` 文件
- 支持自定义输出目录，例如 Obsidian vault
- 已移除 DOCX、TXT、批量扫描、封面下载和交互预览等功能

## 环境

建议使用 Python 3.11 或 3.12。

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -U pip
pip install -r requirements.txt
```

依赖：

```txt
Scrapy>=2.13,<2.17
```

## 使用

进入 Scrapy 项目目录：

```bash
cd jjcrawler
```

抓取一本小说：

```bash
scrapy crawl novel -a id=<novel_id>
```

指定输出目录：

```bash
scrapy crawl novel -a id=<novel_id> -a output="/path/to/output"
```

默认会生成章节文件，并额外合并出一个整本 `.md`：

```bash
scrapy crawl novel -a id=<novel_id> -a merge=true
```

只保留单章文件，不生成合并文件：

```bash
scrapy crawl novel -a id=<novel_id> -a merge=false
```

`merge` 支持：

```text
true / false
yes / no
1 / 0
on / off
```

## 输出结构

```text
novels/
└── <novel_id>-<title>/
    ├── 0000_intro.md
    ├── chapters/
    │   ├── 0001_<chapter_title>.md
    │   ├── 0002_<chapter_title>.md
    │   └── ...
    └── <novel_id>-<title>.md
```

说明：

```text
0000_intro.md              小说简介与基础信息
chapters/*.md              每章一个 Markdown 文件
<novel_id>-<title>.md      合并后的整本 Markdown，仅在 merge=true 时生成
```

## 日志说明

Scrapy 可能打印类似信息：

```text
[scrapy.extensions.logstats] INFO: Crawled 50 pages, scraped 0 items
```

这不是错误。脚本直接写入 Markdown 文件，没有使用 Scrapy item pipeline，所以 Scrapy 会显示 `0 items`。

如需关闭这类统计日志，可在 `jjcrawler/jjcrawler/settings.py` 中加入：

```python
EXTENSIONS = {
    "scrapy.extensions.logstats.LogStats": None,
}
```

## 合规说明

本项目仅用于学习 Scrapy 和整理自己有权访问的公开免费内容。

请不要使用本项目：

- 抓取付费章节
- 抓取需要登录或权限验证的章节
- 绕过反爬、访问控制或平台规则
- 批量转载、分发或公开传播小说正文

使用者需要自行遵守目标网站的服务条款、版权规则和当地法律。本项目与晋江文学城 / JJWXC 没有关联。

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE) for details.
