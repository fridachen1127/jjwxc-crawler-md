from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import parse_qs, urljoin, urlparse

import scrapy

from .config import DEFAULT_OUTPUT_DIR
from .md import merge_markdown, safe_filename, safe_text, write_chapter_md, write_intro_md


def parse_bool_option(value: str | bool | None, default: bool = True) -> bool:
    """Parse Scrapy -a style boolean options.

    Examples:
        -a merge=true   -> True
        -a merge=false  -> False
    """
    if value is None:
        return default
    if isinstance(value, bool):
        return value

    normalized = str(value).strip().lower()
    if normalized in {"1", "true", "t", "yes", "y", "on"}:
        return True
    if normalized in {"0", "false", "f", "no", "n", "off"}:
        return False

    raise ValueError(f"无法解析布尔选项：{value!r}。请使用 true/false、yes/no 或 1/0。")


class NovelSpider(scrapy.Spider):
    name = "novel"
    allowed_domains = ["www.jjwxc.net", "m.jjwxc.net"]

    def __init__(
        self,
        id: str | None = None,
        output: str | None = None,
        merge: str | bool | None = True,
        *args,
        **kwargs,
    ):
        super().__init__(*args, **kwargs)
        if not id:
            raise ValueError("缺少小说 ID：scrapy crawl novel -a id=1552903")

        self.novel_id = str(id)
        self.start_urls = [f"https://www.jjwxc.net/onebook.php?novelid={self.novel_id}"]
        self.output_root = Path(output).expanduser() if output else DEFAULT_OUTPUT_DIR
        self.merge_enabled = parse_bool_option(merge, default=True)
        self.book_dir: Path | None = None
        self.book_title: str | None = None
        self.chapter_count = 0

    def parse(self, response):
        novel = self._parse_novel_info(response)
        if not novel:
            self.logger.error("没有解析到小说信息，可能是页面不可访问、已删除、被锁定，或选择器需要更新。")
            return

        self.book_title = novel["title"]
        self.book_dir = self.output_root / f"{self.novel_id}-{safe_filename(self.book_title)}"
        write_intro_md(self.book_dir, novel)
        self.logger.info("已写入文案：%s", self.book_dir / "0000_intro.md")

        chapter_urls = self._find_chapter_urls(response)
        if not chapter_urls:
            self.logger.warning("没有找到章节链接；将尝试把当前页面按单章处理。")
            yield response.follow(response.url, callback=self.parse_chapter)
            return

        for url in chapter_urls:
            yield response.follow(url, callback=self.parse_chapter)

    def parse_chapter(self, response):
        if self.book_dir is None:
            return

        chapter = {
            "id": self._get_chapter_id(response.url),
            "title": self._get_chapter_title(response),
        }
        if not chapter["title"]:
            self.logger.warning("跳过无标题章节：%s", response.url)
            return

        chapter["body"] = self._clean_chapter_body(response, chapter["title"])
        if not chapter["body"]:
            self.logger.warning("章节正文为空：%s", response.url)
            return

        write_chapter_md(self.book_dir, chapter)
        self.chapter_count += 1
        self.logger.info("已写入章节 %s：%s", chapter["id"], chapter["title"])

    def closed(self, reason):
        if self.book_dir is None:
            return
        if not self.merge_enabled:
            self.logger.info("已跳过 Markdown 合并；章节数：%s", self.chapter_count)
            return

        output_path = merge_markdown(self.book_dir)
        if output_path:
            self.logger.info("Markdown 合并完成：%s；章节数：%s", output_path, self.chapter_count)
        else:
            self.logger.warning("没有可合并的章节 Markdown。")

    def _parse_novel_info(self, response) -> dict | None:
        title = self._get_novel_title(response)
        if not title:
            return None

        desc = self._parse_intro(response.xpath('//*[@id="novelintro"]/node()').getall())
        smallreadbody = response.css("div.smallreadbody span::text")

        oneliner = ""
        meaning = ""
        if len(smallreadbody) >= 2:
            oneliner = self._strip_label(smallreadbody[-2].get())
            meaning = self._strip_label(smallreadbody[-1].get())

        return {
            "id": self.novel_id,
            "title": title,
            "desc": desc,
            "tag_list": response.css("div.smallreadbody span a::text").getall(),
            "oneliner": oneliner,
            "meaning": meaning,
        }

    def _get_novel_title(self, response) -> str:
        title = response.css("h1 span::text").get()
        if not title:
            title = response.css("h2 *::text").get()
        title = safe_text(title)
        title = title.replace("*", "[锁]")
        return safe_filename(title, limit=80)

    def _find_chapter_urls(self, response) -> list[str]:
        urls: list[str] = []
        seen: set[str] = set()
        for href in response.css("a::attr(href)").getall():
            if "chapterid=" not in href:
                continue
            absolute_url = urljoin(response.url, href)
            parsed = urlparse(absolute_url)
            query = parse_qs(parsed.query)
            if query.get("novelid", [""])[0] != self.novel_id:
                continue
            chapter_id = query.get("chapterid", [""])[0]
            if not chapter_id or chapter_id in seen:
                continue
            seen.add(chapter_id)
            urls.append(absolute_url)
        return urls

    def _get_chapter_id(self, url: str) -> str:
        query = parse_qs(urlparse(url).query)
        return query.get("chapterid", ["0"])[0]

    def _get_chapter_title(self, response) -> str:
        title = response.css("div.novelbody div div h2::text").get()
        if not title:
            title = response.css("h2::text").get()
        return safe_text(title)

    def _parse_intro(self, raw_nodes: list[str]) -> list[str]:
        paragraphs: list[str] = []
        buffer: list[str] = []

        for raw in raw_nodes:
            text = re.sub(r"<[^>]+>", "", raw).strip()
            is_break = raw.lower().strip() in {"<br>", "<br/>", "<br />"}
            if is_break:
                if buffer:
                    paragraphs.append("".join(buffer).strip())
                    buffer = []
                continue
            if text:
                buffer.append(text)

        if buffer:
            paragraphs.append("".join(buffer).strip())
        return [p for p in paragraphs if p]

    def _strip_label(self, text: str | None) -> str:
        text = safe_text(text)
        return re.sub(r"^.*?[：:]", "", text).strip() if "：" in text or ":" in text else text

    def _clean_chapter_body(self, response, chapter_title: str) -> list[str]:
        raw_parts = response.xpath(
            "//div[contains(concat(' ', normalize-space(@class), ' '), ' novelbody ')]"
            "//text()[normalize-space() and not(ancestor::script) and not(ancestor::style) and not(ancestor::noscript)]"
        ).getall()

        def compact(value: str) -> str:
            return re.sub(r"[\s\u3000]+", "", value or "")

        title_key = compact(chapter_title)
        skip_exact = {
            "[", "]", "+", "新增", "取消", "请稍候", "上一章", "下一章", "返回书页", "插入书签", "《", "》",
        }
        skip_markers = [
            "收藏此章节", "推荐给朋友", "投诉", "文章收藏", "为收藏文章分类", "新增收藏类别", "定制收藏类别",
            "查看收藏列表", "支持手机扫描二维码阅读", "wap阅读点击", "打开晋江App扫码即可阅读",
        ]
        stop_markers = [
            "作者有话说", "显示所有文的作话", "作者其他作品", "作者其它作品", "作者专栏",
            "App下载点击", "期待你的评论", "随便说点啥吧", "打分：", "2分｜鲜花一捧", "1分｜一朵小花",
            "0分｜交流灌水", "0分｜别字捉虫", "-1分｜一块小砖", "-2分｜砖头一堆",
        ]

        cleaned: list[str] = []
        seen_title = False
        for raw in raw_parts:
            text = safe_text(raw)
            ctext = compact(text)
            if not text:
                continue

            if not seen_title:
                if title_key and (title_key in ctext or ctext in title_key):
                    seen_title = True
                continue

            if text == chapter_title or ctext == title_key:
                continue
            if text in skip_exact:
                continue
            if any(compact(marker) in ctext for marker in skip_markers):
                continue
            if "var novelid" in text or "chapterid" in text and "authorid" in text:
                continue
            if "jjwxc.net/sp/JJ-app-download" in text or "m.jjwxc.net/book2/" in text:
                continue

            if cleaned and any(compact(marker) in ctext for marker in stop_markers):
                break
            if not cleaned and any(compact(marker) in ctext for marker in stop_markers):
                continue

            cleaned.append(text)

        return cleaned
