# TRO Scraper Matrix - 完成报告

## 项目概要

基于 Scrapling + httpx 构建的多站点 TRO（临时限制令）案件爬虫矩阵，覆盖8个中文TRO信息站点。

## 技术架构

- **解析**: Scrapling Adaptor (lxml-based CSS/XPath)
- **HTTP**: httpx (sync client, TLS fingerprint)
- **存储**: SQLite (tro_cases.db, UPSERT去重)
- **抽象**: BaseScraper → 8个子类，统一接口
- **CLI**: `python main.py <site|all> [--pages N]`

---

## 各站点冒烟测试结果

### 1. sellerdefense.cn

- **解析方式**: WordPress `<table>` 表格按年分页
- **单页产出**: 576 cases (2026年)
- **可用性**: ✅ 稳定可用，无反爬

| 案件号 | 品牌 | 日期 | 律所 | 州 |
|--------|------|------|------|----|
| 26-cv-02613 | DUNDER MIFFLIN 等商标 | 2026/3/9 | GBC | IL |
| 26-cv-02611 | Fear of God | 2026/3/9 | GBC | IL |
| 26-cv-02607 | Casio 科学计算器 | 2026/3/9 | HSP | IL |
| 26-cv-02600 | PonPom 儿童品牌 | 2026/3/9 | Concord＆Sage | IL |
| 26-cv-00011 | BOSE 博士 | 2026/1/2 | SULLIVAN & CARTER | IL |

### 2. tro.saibeiip.com

- **解析方式**: 开放REST API `/api/tro/o-api/v1/troCase/pageList`
- **单页产出**: 20 cases (共9280+ pages)
- **可用性**: ✅ 稳定可用，无需认证，数据最全

| 案件号 | 案件名 | 日期 | 律所 | 法院 |
|--------|--------|------|------|------|
| 26-cv-02607 | Casio Computer Co., Ltd. V. ... | 2026-03-09 | HSP | IL Northern |
| 26-cv-02613 | NBCUniversal Media, LLC V. ... | 2026-03-09 | GBC | IL Northern |
| 26-cv-02611 | Fear Of God, LLC V. ... | 2026-03-09 | GBC | IL Northern |
| 26-cv-02610 | NBCUniversal Media, LLC V. ... | 2026-03-09 | GBC | IL Northern |
| 26-cv-02608 | NBCUniversal Media, LLC V. ... | 2026-03-09 | GBC | IL Northern |

### 3. case.maijiazhichi.com

- **解析方式**: HTML `<table>` 表格（/trolist页面）
- **单页产出**: 500 cases
- **可用性**: ✅ 稳定可用，案件搜索需验证码但列表页免验证

| 案件号 | 原告 | 日期 | 律所 | 州 |
|--------|------|------|------|----|
| 2026-cv-02604 | Casio Computer Co., Ltd. | 03/09/2026 | - | IL |
| 2026-cv-02611 | Fear of God, LLC | 03/09/2026 | - | IL |
| 2026-cv-00409 | Deckers Outdoor Corporation | 01/14/2026 | GBC | IL |
| 2026-cv-00434 | Hong Kong Yu'En E-Commerce | 01/14/2026 | Bayramoglu | IL |
| 2026-cv-00342 | Daniel Jay Eskridge | 01/13/2026 | keith | IL |

### 4. 123tro.com (青枫案件查询)

- **解析方式**: Nuxt3 SSR `__NUXT_DATA__` payload 反序列化
- **单页产出**: 20 cases (共4656+ cases)
- **可用性**: ✅ 稳定可用，数据结构化程度最高

| 案件号 | 品牌 | 日期 | 律所 | 法院 |
|--------|------|------|------|------|
| 2026-cv-02607 | Casio 卡西欧 | 2026-03-09 | HSP | 伊利诺伊州北区 |
| 2026-cv-02601 | Barbie 芭比 | 2026-03-09 | GBC | 伊利诺伊州北区 |
| 2026-cv-02594 | 女士靴花纹 | 2026-03-09 | Yunting | 伊利诺伊州北区 |
| 2026-cv-02600 | PonPom 儿童玩具 | 2026-03-09 | Clovian | 伊利诺伊州北区 |
| 2026-cv-02604 | Casio 卡西欧 | 2026-03-09 | HSP | 伊利诺伊州北区 |

### 5. 61tro.com

- **解析方式**: HTML `.bid` 卡片元素
- **单页产出**: 20 cases (共463 pages)
- **可用性**: ✅ 稳定可用，支持法院/州/品牌筛选

| 案件号 | 品牌 | 日期 | 律所 | 法院 |
|--------|------|------|------|------|
| 2026-cv-02601 | Barbie芭比 | (missing) | GBC | 伊利诺伊州北区法院 |
| 2026-cv-02596 | NextClimb Investments | 03/09/2026 | - | 伊利诺伊州北区法院 |
| 2026-cv-02613 | NBCUniversal Media | 03/09/2026 | - | 伊利诺伊州北区法院 |
| 2026-cv-02520 | Casio 卡西欧 | 03/06/2026 | HSP | 伊利诺伊州北区法院 |
| 2026-cv-21493 | Omega 欧米茄手表 | 03/06/2026 | SMG | 佛罗里达州南区法院 |

### 6. qqdip.com

- **解析方式**: HTML `<ul><li>` 新闻文章列表
- **单页产出**: 16 articles
- **可用性**: ✅ 稳定可用，内容偏向资讯解读而非纯数据

| 案件号 | 标题 | 日期 |
|--------|------|------|
| 26-cv-2453 | NEXTCLIMB商标侵权诉讼启动 | 2026-03-09 |
| 26-cv-2459 | 博世HYDRO-BOOST商标重拳出击 | 2026-03-08 |
| 26-cv-2400 | KONEKA服饰品牌连发2个TRO | 2026-03-07 |
| 26-cv-1713 | 食谱插画版权 367名被告 | 2026-03-01 |
| 26-cv-280 | lusykoror 画作版权侵权 | 2026-03-02 |

### 7. tro.ipsebe.com (拾贝TRO)

- **解析方式**: POST API `/TroSearch/troContentSearchList`
- **单页产出**: 8 articles (共190 articles)
- **可用性**: ⚠️ 可用但案件列表接口加密，仅资讯文章可抓

| 案件号 | 标题 | 日期 |
|--------|------|------|
| 26-cv-2454 | TRO新案预警-宠物帐篷 | 2026-03-06 |
| 26-cv-343 | TRO新案预警-打草机手柄 | 2026-03-03 |
| 26-cv-294 | TRO新案预警-马桶刷套装/食物切碎器 | 2026-02-26 |
| 26-cv-1496 | 彩色书发卡发起TRO维权 | 2026-02-12 |
| 26-cv-1203 | Aimee Stewart 艺术拼图 | 2026-02-05 |

### 8. maijiaxingqiu.com (麦家星球)

- **解析方式**: HTML `<table>` 表格按年分页
- **单页产出**: 40 cases (2026年)
- **可用性**: ✅ 稳定可用，字段最完整（品牌+原告+律所+州）

| 案件号 | 品牌 | 原告 | 日期 | 律所 | 州 |
|--------|------|------|------|------|----|
| 2026-cv-02613 | Dunder Mifflin 美剧 | NBCUniversal Media | 3/9/2026 | GBC | IL |
| 2026-cv-02611 | Fear of God 潮牌商标 | Fear of God, LLC | 3/9/2026 | GBC | IL |
| 2026-cv-02607 | CASIO卡西欧 | Casio Computer Co. | 3/9/2026 | HSP | IL |
| 2026-cv-02456 | BOSCH 博世 | Robert Bosch GmbH | 3/5/2026 | HSP | IL |
| 2026-cv-02453 | NextClimb 通风口盖 | NextClimb Investments | 3/5/2026 | YoungZeal | IL |

---

## 综合评估

| 站点 | 数据类型 | 单次抓取量 | 字段完整度 | 反爬难度 | 推荐度 |
|------|----------|-----------|-----------|---------|--------|
| sellerdefense | 结构化表格 | 576/年 | ★★★★ | 无 | ★★★★★ |
| saibeiip | REST API | 20/页(9K+) | ★★★★★ | 无 | ★★★★★ |
| maijiazhichi | HTML表格 | 500 | ★★★★ | 搜索需验证码 | ★★★★ |
| 123tro | SSR Payload | 20/页(4.6K+) | ★★★★★ | 无 | ★★★★★ |
| 61tro | HTML卡片 | 20/页(9K+) | ★★★★ | 无 | ★★★★ |
| qqdip | HTML列表 | 16/页 | ★★ | 无 | ★★★ |
| ipsebe | POST API | 8/页(190) | ★★ | 案件列表加密 | ★★ |
| maijiaxingqiu | HTML表格 | 40/年 | ★★★★★ | 无 | ★★★★ |

**最推荐数据源**: saibeiip（API开放,数据量最大）、123tro（结构化最好）、sellerdefense（历史数据完整）

## 文件结构

```
tro-scraper-matrix/
├── main.py                    # CLI入口
├── pyproject.toml             # 项目配置
├── feature_list.json          # 特性清单
├── progress.md                # 进度记录
├── CLAUDE_COMPLETION_REPORT.md
├── models/
│   └── case.py               # TROCase 数据类
├── db/
│   └── database.py           # SQLite CRUD
├── scrapers/
│   ├── base.py               # BaseScraper 抽象类
│   ├── sellerdefense.py      # sellerdefense.cn
│   ├── saibeiip.py           # tro.saibeiip.com
│   ├── maijiazhichi.py       # case.maijiazhichi.com
│   ├── tro123.py             # 123tro.com
│   ├── tro61.py              # 61tro.com
│   ├── qqdip.py              # qqdip.com
│   ├── ipsebe.py             # tro.ipsebe.com
│   └── maijiaxingqiu.py      # maijiaxingqiu.com
└── tests/
```
