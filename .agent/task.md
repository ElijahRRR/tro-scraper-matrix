# Task Definition

- Mode: build
- Task: Review and harden dedupe, normalization, and scraper error handling
- Constraints:
  - Keep batch scraping resilient: one scraper failure must not abort `python main.py all`
  - Use normalized `case_number` as the SQLite uniqueness key across sources
  - Preserve existing scraper behavior where possible while adding stronger cleaning
- Acceptance Criteria:
  - Case numbers are normalized into a stable canonical format before persistence
  - Law firm variants like Greer, Burns & Crain / GBC and Hughes Socol Piers / HSP normalize to one value
  - Database upserts deduplicate on canonical `case_number`, not `(source, case_number)`
  - Scraper/network/parse failures are caught and logged without aborting the full batch run
  - Automated tests cover normalization and DB dedupe behavior
- Out of Scope:
  - Rewriting site-specific scraping strategies beyond fault tolerance and normalization integration
