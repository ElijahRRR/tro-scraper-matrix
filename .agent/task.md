# Task Definition

- Mode: build
- Task: Rebuild TRO case ingestion around ScrapeGraphAI with goal-first scraping, extraction, and cleaning redesign
- Constraints:
  - Do not reuse the current local scraping implementations as design input for the new pipeline
  - Preserve the local project's product goal: aggregate TRO case intelligence from multiple sources into one trustworthy dataset
  - Use ScrapeGraphAI graph-based extraction as the core extraction layer, choosing graph types by source format
  - Separate acquisition, schema extraction, normalization, persistence, and export into independent layers
  - Do not claim completion without live sample verification and measurable data-quality checks
- Acceptance Criteria:
  - The project's target dataset, source tiers, and unified schema are explicitly defined before implementation
  - New ingestion uses ScrapeGraphAI graphs to extract structured case data from supported source pages or API payloads
  - Cleaning and normalization are rebuilt around deterministic rules plus schema-constrained extraction, not post-hoc patching
  - Persistence deduplicates and merges records around canonical case identity with source provenance retained
  - Verification includes automated tests and live sampled runs with data-quality evidence
- Out of Scope:
  - Preserving legacy parser behavior for compatibility
  - Treating the current scraped database contents as ground truth
