# 📰 我的资讯 - 部署指南

## 项目结构

```
my-news-hub/
├── public/
│   ├── index.html        ← 网站前端页面
│   └── news_data.json    ← 新闻数据（自动更新）
├── src/
│   └── fetch_news.py     ← 新闻抓取+翻译脚本
├── .github/
│   └── workflows/
│       └── update.yml    ← 自动定时任务
├── requirements.txt      ← Python 依赖
└── vercel.json           ← Vercel 部署配置
```

---

## 第一步：上传到 GitHub（约 5 分钟）

1. 打开 [github.com](https://github.com)，登录账号
2. 点击右上角 **+** → **New repository**
3. 填写：
   - Repository name: `my-news-hub`
   - 选择 **Public**（Vercel 免费版需要公开仓库）
4. 点击 **Create repository**
5. 把本项目所有文件上传：
   - 点击 **uploading an existing file**，将整个文件夹拖入即可
   - 或使用命令行：
     ```bash
     git init
     git add .
     git commit -m "初始化新闻聚合器"
     git branch -M main
     git remote add origin https://github.com/你的用户名/my-news-hub.git
     git push -u origin main
     ```

---

## 第二步：配置 API 密钥（约 3 分钟）

在 GitHub 仓库页面：

1. 点击 **Settings** → 左侧 **Secrets and variables** → **Actions**
2. 点击 **New repository secret**，依次添加：

| 名称 | 值 |
|------|-----|
| `GNEWS_API_KEY` | 你的 GNews API Key |
| `ANTHROPIC_API_KEY` | 你的 Anthropic API Key（用于翻译，可在 [console.anthropic.com](https://console.anthropic.com) 获取） |

---

## 第三步：部署到 Vercel（约 3 分钟）

1. 打开 [vercel.com](https://vercel.com)，用 GitHub 账号登录
2. 点击 **Add New Project**
3. 找到你的 `my-news-hub` 仓库，点击 **Import**
4. 所有设置保持默认，点击 **Deploy**
5. 等待 1 分钟，部署完成后你会得到一个网址，例如：
   ```
   https://my-news-hub.vercel.app
   ```

---

## 第四步：触发第一次抓取

Vercel 部署好后，新闻数据还是空的，需要手动触发一次：

1. 回到 GitHub 仓库页面
2. 点击顶部 **Actions** 标签
3. 点击左侧 **每小时更新新闻**
4. 点击右侧 **Run workflow** → **Run workflow**
5. 等待约 2-3 分钟，Actions 运行完成后新闻就会出现在网站上

---

## 后续维护

- **自动更新**：GitHub Actions 每小时自动运行，无需手动操作
- **手动刷新**：在 Actions 页面随时可以手动触发
- **添加新闻源**：编辑 `src/fetch_news.py` 中的 `RSS_SOURCES` 列表
- **调整分类**：修改 `GNEWS_TOPICS` 中的查询关键词

---

## 常见问题

**Q：网站打开但没有新闻？**
A：先手动触发一次 GitHub Actions（第四步），或等待下一个整点自动触发。

**Q：翻译没有生效？**
A：检查 `ANTHROPIC_API_KEY` 是否正确填写，并确认账号有余额。

**Q：部分 RSS 源抓取失败？**
A：有些国内新闻源（如新华网）可能在 GitHub 服务器上无法访问，这是正常的，GNews 会补充相关内容。

**Q：如何修改网址？**
A：在 Vercel 项目设置中可以添加自定义域名（需要你有自己的域名）。
