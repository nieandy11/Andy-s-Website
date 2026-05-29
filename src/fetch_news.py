"""
个人新闻聚合器 - 核心抓取脚本
功能：从 GNews API + 官方 RSS 源抓取新闻，调用 Claude API 翻译摘要，输出 JSON
"""

import os
import json
import time
import hashlib
import feedparser
import requests
from datetime import datetime, timezone
from anthropic import Anthropic

# ── 配置 ────────────────────────────────────────────────
GNEWS_API_KEY = os.environ.get("GNEWS_API_KEY", "")
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
OUTPUT_FILE = "public/news_data.json"
MAX_ARTICLES_PER_SOURCE = 6   # 每个来源最多保留几条
MAX_TOTAL = 80                 # 最终保留总条数

# GNews 查询主题（中英文关键词，覆盖五大板块）
GNEWS_TOPICS = [
    {"query": "artificial intelligence technology",  "category": "tech",    "label": "科技/AI"},
    {"query": "AI 人工智能 科技",                   "category": "tech",    "label": "科技/AI"},
    {"query": "stock market economy finance",        "category": "finance", "label": "财经/股市"},
    {"query": "A股 股市 经济 央行",                 "category": "finance", "label": "财经/股市"},
    {"query": "world news politics international",   "category": "news",    "label": "国际新闻"},
    {"query": "中国 国内新闻 政策",                 "category": "news",    "label": "国内新闻"},
    {"query": "sports football basketball",          "category": "sports",  "label": "体育"},
    {"query": "体育 足球 篮球 NBA",                 "category": "sports",  "label": "体育"},
    {"query": "movies entertainment celebrity",      "category": "ent",     "label": "娱乐/影视"},
    {"query": "电影 娱乐 影视",                     "category": "ent",     "label": "娱乐/影视"},
]

# 官方 RSS 源
RSS_SOURCES = [
    # ── 通讯社 ──
    {"url": "https://feeds.reuters.com/reuters/topNews",           "source": "路透社",   "category": "news",    "label": "国际新闻"},
    {"url": "https://feeds.reuters.com/reuters/businessNews",      "source": "路透社",   "category": "finance", "label": "财经/股市"},
    {"url": "https://feeds.reuters.com/reuters/technologyNews",    "source": "路透社",   "category": "tech",    "label": "科技/AI"},
    {"url": "https://rss.app/feeds/AP-topnews.xml",                "source": "美联社",   "category": "news",    "label": "国际新闻"},
    # ── 官媒 ──
    {"url": "http://feeds.bbci.co.uk/news/world/rss.xml",          "source": "BBC",      "category": "news",    "label": "国际新闻"},
    {"url": "http://feeds.bbci.co.uk/news/technology/rss.xml",     "source": "BBC",      "category": "tech",    "label": "科技/AI"},
    {"url": "http://feeds.bbci.co.uk/news/business/rss.xml",       "source": "BBC",      "category": "finance", "label": "财经/股市"},
    {"url": "https://www.nhk.or.jp/rss/news/cat0.xml",             "source": "NHK",      "category": "news",    "label": "国际新闻"},
    # ── 国际组织 ──
    {"url": "https://news.un.org/feed/subscribe/en/news/all/rss.xml", "source": "联合国", "category": "news",   "label": "国际新闻"},
    {"url": "https://www.who.int/rss-feeds/news-english.xml",      "source": "WHO",      "category": "news",    "label": "国际新闻"},
    # ── 国内官方 ──
    {"url": "http://www.xinhuanet.com/rss/world.xml",              "source": "新华网",   "category": "news",    "label": "国际新闻"},
    {"url": "http://www.xinhuanet.com/rss/finance.xml",            "source": "新华网",   "category": "finance", "label": "财经/股市"},
    {"url": "http://www.people.com.cn/rss/politics.xml",           "source": "人民网",   "category": "news",    "label": "国内新闻"},
    # ── 财经 ──
    {"url": "https://www.imf.org/en/News/rss",                     "source": "IMF",      "category": "finance", "label": "财经/股市"},
    {"url": "https://www.bis.org/rss/index.htm",                   "source": "国际清算银行", "category": "finance", "label": "财经/股市"},
    # ── 科技 ──
    {"url": "https://techcrunch.com/feed/",                        "source": "TechCrunch","category": "tech",   "label": "科技/AI"},
    {"url": "https://feeds.arstechnica.com/arstechnica/index",     "source": "ArsTechnica","category": "tech",  "label": "科技/AI"},
]

# ── 工具函数 ─────────────────────────────────────────────

def make_id(url: str) -> str:
    return hashlib.md5(url.encode()).hexdigest()[:12]

def truncate(text: str, max_len: int = 300) -> str:
    return text[:max_len] + "…" if len(text) > max_len else text

# ── GNews 抓取 ───────────────────────────────────────────

def fetch_gnews(topic: dict) -> list[dict]:
    if not GNEWS_API_KEY:
        print(f"  [跳过] GNews API Key 未配置")
        return []
    url = "https://gnews.io/api/v4/search"
    params = {
        "q": topic["query"],
        "lang": "zh,en",
        "max": 5,
        "token": GNEWS_API_KEY,
        "sortby": "publishedAt",
    }
    try:
        resp = requests.get(url, params=params, timeout=15)
        resp.raise_for_status()
        data = resp.json()
        articles = []
        for a in data.get("articles", []):
            articles.append({
                "id":        make_id(a.get("url", "")),
                "title":     a.get("title", ""),
                "summary":   a.get("description", "") or "",
                "url":       a.get("url", ""),
                "source":    a.get("source", {}).get("name", "GNews"),
                "category":  topic["category"],
                "label":     topic["label"],
                "lang":      "zh" if any(ord(c) > 127 for c in a.get("title","")) else "en",
                "published": a.get("publishedAt", ""),
                "via":       "gnews",
            })
        print(f"  [GNews] {topic['query'][:30]:30s} → {len(articles)} 条")
        return articles
    except Exception as e:
        print(f"  [GNews 错误] {topic['query'][:30]}: {e}")
        return []

# ── RSS 抓取 ─────────────────────────────────────────────

def fetch_rss(source: dict) -> list[dict]:
    try:
        feed = feedparser.parse(source["url"])
        articles = []
        for entry in feed.entries[:MAX_ARTICLES_PER_SOURCE]:
            title   = entry.get("title", "").strip()
            summary = entry.get("summary", entry.get("description", "")).strip()
            link    = entry.get("link", "")
            # 清理 HTML 标签（简单处理）
            import re
            summary = re.sub(r"<[^>]+>", "", summary)
            summary = truncate(summary)
            pub = ""
            if hasattr(entry, "published"):
                pub = entry.published
            articles.append({
                "id":        make_id(link),
                "title":     title,
                "summary":   summary,
                "url":       link,
                "source":    source["source"],
                "category":  source["category"],
                "label":     source["label"],
                "lang":      "zh" if any(ord(c) > 127 for c in title) else "en",
                "published": pub,
                "via":       "rss",
            })
        print(f"  [RSS] {source['source']:12s} → {len(articles)} 条")
        return articles
    except Exception as e:
        print(f"  [RSS 错误] {source['source']}: {e}")
        return []

# ── Claude 翻译 ──────────────────────────────────────────

def translate_batch(articles: list[dict]) -> list[dict]:
    """将英文标题/摘要批量翻译成中文"""
    to_translate = [a for a in articles if a.get("lang") == "en"]
    if not to_translate or not ANTHROPIC_API_KEY:
        print(f"  [翻译] 跳过（无需翻译或未配置 API Key）")
        return articles

    client = Anthropic(api_key=ANTHROPIC_API_KEY)
    # 每批最多 20 条，避免超出 token 限制
    batch_size = 20
    id_map = {a["id"]: a for a in articles}

    for i in range(0, len(to_translate), batch_size):
        batch = to_translate[i:i + batch_size]
        payload = json.dumps([
            {"id": a["id"], "title": a["title"], "summary": a["summary"][:200]}
            for a in batch
        ], ensure_ascii=False)

        prompt = f"""你是一个专业新闻翻译助手。请将以下新闻的标题和摘要翻译成简体中文，保持新闻专业风格，简洁准确。

输入 JSON 数组格式：[{{"id":"...","title":"...","summary":"..."}}]
输出同格式 JSON 数组，只替换 title 和 summary 字段为中文，id 保持不变。
只输出 JSON，不要任何解释。

输入：
{payload}"""

        try:
            resp = client.messages.create(
                model="claude-sonnet-4-20250514",
                max_tokens=4000,
                messages=[{"role": "user", "content": prompt}]
            )
            raw = resp.content[0].text.strip()
            # 去除可能的 markdown fence
            if raw.startswith("```"):
                raw = raw.split("```")[1]
                if raw.startswith("json"):
                    raw = raw[4:]
            translated = json.loads(raw.strip())
            for item in translated:
                if item["id"] in id_map:
                    id_map[item["id"]]["title"]   = item.get("title",   id_map[item["id"]]["title"])
                    id_map[item["id"]]["summary"]  = item.get("summary", id_map[item["id"]]["summary"])
                    id_map[item["id"]]["translated"] = True
            print(f"  [翻译] 第{i//batch_size+1}批 {len(batch)} 条 ✓")
        except Exception as e:
            print(f"  [翻译错误] 第{i//batch_size+1}批: {e}")

        time.sleep(0.5)  # 避免频率限制

    return list(id_map.values())

# ── 去重 & 排序 ──────────────────────────────────────────

def dedup_and_sort(articles: list[dict]) -> list[dict]:
    seen = set()
    unique = []
    for a in articles:
        if a["id"] not in seen and a.get("title"):
            seen.add(a["id"])
            unique.append(a)
    # 按来源权重排序：通讯社/官媒 > GNews > 其他
    priority = {"路透社": 1, "美联社": 1, "BBC": 1, "NHK": 2,
                "联合国": 1, "WHO": 1, "新华网": 2, "人民网": 2,
                "IMF": 2, "AFP": 1}
    def sort_key(a):
        src_score = priority.get(a.get("source", ""), 5)
        return (src_score, a.get("category", "z"))
    unique.sort(key=sort_key)
    return unique[:MAX_TOTAL]

# ── 主入口 ───────────────────────────────────────────────

def main():
    print("=" * 50)
    print(f"开始抓取新闻 {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 50)

    all_articles = []

    # 1. GNews
    print("\n── GNews API ──")
    for topic in GNEWS_TOPICS:
        all_articles.extend(fetch_gnews(topic))
        time.sleep(0.3)

    # 2. RSS
    print("\n── RSS 官方源 ──")
    for source in RSS_SOURCES:
        all_articles.extend(fetch_rss(source))

    print(f"\n原始数据：{len(all_articles)} 条")

    # 3. 去重
    all_articles = dedup_and_sort(all_articles)
    print(f"去重后：{len(all_articles)} 条")

    # 4. 翻译英文内容
    print("\n── 翻译处理 ──")
    all_articles = translate_batch(all_articles)

    # 5. 构建分类统计
    category_counts = {}
    for a in all_articles:
        cat = a.get("category", "other")
        category_counts[cat] = category_counts.get(cat, 0) + 1

    # 6. 写入输出文件
    os.makedirs("public", exist_ok=True)
    output = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "total":      len(all_articles),
        "categories": category_counts,
        "articles":   all_articles,
    }
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(f"\n✅ 完成！输出至 {OUTPUT_FILE}，共 {len(all_articles)} 条")
    print(f"   分类统计：{category_counts}")

if __name__ == "__main__":
    main()
