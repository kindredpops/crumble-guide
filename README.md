# 姜饼人放置大战争 · 图鉴数据源

这个仓库只干一件事：**每天自动从 cookieruncrumbles.com 抓一份最新数据，供图鉴页面读取**。

## 结构

```
sync.py                             抓取脚本（91 饼干 / 47 队伍 / 63 宠物）
data.json                           抓出来的数据，Actions 每天自动更新
.github/workflows/sync.yml          每天 UTC 20:17（北京 04:17）自动跑
.github/ISSUE_TEMPLATE/投稿.yml      玩家投稿用的 Issue 表单
```

## 页面怎么读

- jsDelivr：`https://cdn.jsdelivr.net/gh/kindredpops/crumble-guide@main/data.json`
- GitHub raw：`https://raw.githubusercontent.com/kindredpops/crumble-guide/main/data.json`

两个都支持跨域。图鉴页面默认先试 jsDelivr、失败自动换 raw，再失败就用页面内置数据兜底，不会白屏。

## 投稿流程

玩家在 Issues → New issue → 选「饼干配置投稿」填表 → 你审核后改 `data.json` 或让他们攒着一起改 → 提交后约 1 分钟 CDN 生效。

## 本地手动跑

```
pip install lxml opencc-python-reimplemented
python sync.py --out data.json --proxy http://127.0.0.1:10808
```
