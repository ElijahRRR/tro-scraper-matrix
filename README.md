# TRO Scraper Matrix

多站点 TRO（Temporary Restraining Order，临时限制令）案件爬虫矩阵，统一抓取多个中文 TRO 信息站点并合并到单一数据库。

## 站点覆盖

| Source | 文件 |
| --- | --- |
| 123tro | `scrapers/tro123.py` |
| 61tro | `scrapers/tro61.py` |
| ipsebe | `scrapers/ipsebe.py` |
| saibeiip（赛贝） | `scrapers/saibeiip.py` |
| worldtro | `scrapers/worldtro.py` |

## 技术栈

- httpx + BeautifulSoup（HTML 站点）
- Playwright（需要 JS 执行 / 滑块验证的站点）
- SQLite（每站点单独 DB，最终合并到 `merged.db`）
- openpyxl（导出 Excel）

## 快速开始

```bash
# 1. 安装依赖
uv sync
# 或
pip install -e .

# 2. 配置代理（可选）
cp .env.example .env
# 编辑 .env 填入 PROXY_URL，不填则不走代理

# 3. 运行某个 source
python main.py --source 123tro

# 4. 合并所有 DB → merged.db → 导出 Excel
python merge_databases.py
python export_excel.py
```

## 目录结构

```
.
├── main.py              # 入口（按 source 调度）
├── config.py            # 全局配置（代理、HTTP、路径）
├── cleaning_engine.py   # 数据清洗（品牌名归一、原告/法院提取）
├── merge_databases.py   # 多 source DB 合并
├── export_excel.py      # 导出 Excel
├── lark_sync.py         # 同步到飞书电子表格
├── scrapers/            # 各站点 scraper
├── models/              # 数据模型
└── db/                  # SQLite schema + 迁移
```

## 数据流

```
各 source scraper → 各 source *.db
                         ↓
                  merge_databases.py
                         ↓
                     merged.db
                         ↓
                  cleaning_engine.py（去重、品牌归一）
                         ↓
                  export_excel.py / lark_sync.py
```

## 注意事项

- `*.db`、`*.log`、`*.xlsx`、`.env`、`本地数据备份/` 均已被 `.gitignore` 排除
- 代理凭证、飞书 token 等敏感配置请放 `.env`
- `61tro.last_page` 是 61tro 的增量抓取游标，运行时自动维护
