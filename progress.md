# Project Progress

## Current Status
- Total: 20 features
- Passing: 16 / 20 (80%)
- Current: Working on feature #16 (ipsebe image collection)

## Session Log
### Session 1 - 2026-03-11 (Original Build)
- Completed: All 12 original features (v1 prototype)

### Session 2 - 2026-03-20 (Full Refactoring)
- Completed: #1-4 infrastructure (BS4, config, DB schema, model)
- Completed: #5-12 all 8 scrapers rewritten
  - sellerdefense: 671 cases (BS4 table parser)
  - saibeiip: 20/page, 9418 total (REST API, 26+ fields)
  - worldtro: 500 cases (replaces maijiazhichi, follows 301)
  - 123tro: 20/page (Nuxt SSR preserved)
  - 61tro: 20/page + detail page scraping
  - qqdip: 16/page + article deep extraction
  - ipsebe: 8/page (article API + getBrand)
  - maijiaxingqiu: 5292 cases (HTMX pagination, was 40!)
- Completed: #13-14 brand cleaning engine + court/state normalization
- Completed: #15 image downloader infrastructure
- Completed: #18 Excel export with v2 fields
- Remaining: #16 ipsebe images, #17 qqdip+maijiaxingqiu images, #19 CLI, #20 e2e verification
