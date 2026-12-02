# Ingestion report

<!-- generated:start -->
_Generated 02 Dec 2026 14:55 from the database._

| What | Count |
|---|---|
| Documents in the database | 23 |
| Pages | 878 |
| Tokens of text (characters ÷ 4) | 627,997 |
| Files the parser gave up on | 0 |
| Documents with an extracted record | 7 |
| Documents whose extraction failed | 0 |

| Queue | Count |
|---|---|
| Ingest jobs started | 2 |
| Items finished (done or skipped) | 12 |
| Items that needed more than one try | 2 |
| Items in the dead-letter list | 2 |

Model calls for extraction: 22 · tokens in 43,810 · tokens out 5,287 · cost at list price Rs 2.50

Last job `ca975b6d99a04f0c83f54bf53e1c4316`: 5 requested, 3 ok, 2 failed, 892.6 minutes.

Dead-letter list by stage: gave up 2
<!-- generated:end -->

## What I learnt

1. I learned how PostgreSQL, Redis, and ARQ work together to manage asynchronous document ingestion, maintain job states, and recover unfinished tasks after worker restarts.

2. I understood the importance of idempotency, retry handling, and dead-letter queues in preventing duplicate processing and identifying documents that repeatedly fail.

3. I learned how to monitor ingestion performance using database reports, track extraction model usage and costs, and evaluate corpus capacity using document, page, and token counts.
