# Engineering notes: RentRight

## D03 · PostgreSQL

### Migrations (upgrade, downgrade, upgrade)

```text
paste the output of:
uv run alembic downgrade -1
uv run alembic current
uv run alembic upgrade head
uv run alembic history
```

### The loader is idempotent

```text
run 1: records=20 inserted=20 updated=0 unchanged=0
run 2: records=20 inserted=0 updated=0 unchanged=20
run 3 (after editing one record): records=20 inserted=0 updated=1 unchanged=19
```

### EXPLAIN for ?section=VALUE

(rentright) PS C:\Users\Ganga Devi\OneDrive\Documents\Projects\prince28-law03-rentright>uv run python scripts/explain.py section "Rental Agreement"
-- 1) What the planner chooses on its own:
Seq Scan on documents  (cost=0.00..11.00 rows=1 width=36) (actual time=0.021..0.021 rows=0.00 loops=1)
  Filter: (metadata @> '{"section": "Rental Agreement"}'::jsonb)
  Rows Removed by Filter: 20
  Buffers: shared hit=1
Planning:
  Buffers: shared hit=149
Planning Time: 0.389 ms
Execution Time: 0.055 ms

-- 2) Seq scan switched off, to prove the index can be used:
Bitmap Heap Scan on documents  (cost=12.81..16.82 rows=1 width=36) (actual time=0.033..0.033 rows=0.00 loops=1)
  Recheck Cond: (metadata @> '{"section": "Rental Agreement"}'::jsonb)
  Buffers: shared hit=3
  ->  Bitmap Index Scan on ix_documents_metadata_gin  (cost=0.00..12.81 rows=1 width=0) (actual time=0.010..0.010 rows=0.00 loops=1)
        Index Cond: (metadata @> '{"section": "Rental Agreement"}'::jsonb)
        Index Searches: 1
        Buffers: shared hit=3
Planning:
  Buffers: shared hit=1
Planning Time: 0.079 ms
Execution Time: 0.087 ms

Why did the planner choose a Seq Scan on my table? (2 lines, your own words)
Sequential Scan is a method that checks all the 20 rows of a table to check for a given record instead of using an index. Because checking all the rows is comparatively cheaper.

When would it switch to the GIN index? (1 line)
GIN stands for Generalized Inverted Index.
PostgreSQL may switch to using a GIN when the table grows (becomes a large data set) and the query planner estimates that searching through the index is more efficient than scanning the entire table.



It is a method that stores mappings between individual values in complex data types and the rows containing them, allowing PostgreSQL to find matching records efficiently instead of scanning the entire table. This saves time and cost in case of laarge data sets (compared to Seq Scan).



## D04 · Docker, Compose and tests

### The image

```text
docker images rentright:dev
Output:
IMAGE           ID             DISK USAGE   CONTENT SIZE   EXTRA
rentright:dev   f7de2d45c2cc        300MB           70MB

docker run --rm rentright:dev id
Output:
uid=999(app) gid=999(app) groups=999(app)
```

- Size: 300 MB (target: under 400 MB) (Content Size: 70 MB)
- First build: 314.6 seconds. After changing one line of code: 14.7 seconds.
- Which step said CACHED, and why? Docker reused previously built layers such as dependency installation and system-user setup because their inputs had not changed. The changed application code was copied again.

### The stack

```text
docker compose ps -a
Output:
NAME                  IMAGE                    COMMAND                  SERVICE   CREATED              STATUS                        PORTS
rentright-api-1       rentright-api            "sh -c 'exec uvicorn…"   api       About a minute ago   Up 52 seconds (healthy)       0.0.0.0:8000->8000/tcp, [::]:8000->8000/tcp
rentright-db-1        pgvector/pgvector:pg17   "docker-entrypoint.s…"   db        About a minute ago   Up About a minute (healthy)   0.0.0.0:5433->5432/tcp, [::]:5433->5432/tcp
rentright-migrate-1   rentright-migrate        "sh -c 'alembic upgr…"   migrate   About a minute ago   Exited (0) 52 seconds ago
rentright-redis-1     redis:7-alpine           "docker-entrypoint.s…"   redis     About a minute ago   Up About a minute (healthy)   0.0.0.0:6379->6379/tcp, [::]:6379->6379/tcp

Explanation:
API - Healthy
DB - Healthy
Migrate - Exited
Redis - Healthy


docker compose logs migrate   (first up, then after down + up)
Output (UP):
migrate-1  | INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.
migrate-1  | INFO  [alembic.runtime.migration] Will assume transactional DDL.
migrate-1  | INFO  [alembic.runtime.migration] Running upgrade  -> 9e6ea1b83dab, create documents and pages
migrate-1  | INFO  [alembic.runtime.migration] Running upgrade 9e6ea1b83dab -> 23130b270b11, add gin index on metadata
migrate-1  | records=20 inserted=20 updated=0 unchanged=0

Output (DOWN+UP): <docker compose down>
✔ Container rentright-api-1     Removed
✔ Container rentright-migrate-1 Removed
✔ Container rentright-redis-1   Removed
✔ Container rentright-db-1      Removed
✔ Network rentright_default     Removed
<docker compose up -d>
✔ Container rentright-redis-1   Healthy
✔ Container rentright-db-1      Healthy
✔ Container rentright-migrate-1 Exited
✔ Container rentright-api-1     Started
Explanation:
The Docker successfully removed and recreated all containers and the network while preserving named-volume data. PostgreSQL and Redis became healthy, migrations completed successfully, and the FastAPI container started.
```

### Breaking the database on purpose

```text
db stopped:  /health → {"status":"ok","app":"rentright","env":"local"}
db stopped:  /ready  → {"status":"not_ready","checks":{"database":false}}
db started:  /ready  → {"status":"ready","checks":{"database":true}}
```

Why should a load balancer stop sending traffic here but not restart the app? (2 lines)
The load balancer should stop routing traffic because the application cannot access its database. The application itself is still alive, so restarting it is unnecessary. Once the database recovers, readiness becomes healthy and traffic can resume.

### Tests and coverage

```text
uv run poe test              → 16 passed
uv run poe test-integration  → 7 passed
coverage TOTAL, unit only    → 73%
coverage TOTAL, with integration tests → 84%
```

Two files or lines my coverage report says are never run, and whether they matter: (2 lines)
src/rentright/store.py – 0% coverage; investigate whether this module is used by the current application flow and add tests if needed.

src/rentright/db/repository.py – initially 27% unit-only coverage; integration tests increased it to 89%. A few branches and lines remain untested.



## D05 · CI/CD and going live

- Live URL: https://rentright-r7vs.onrender.com
- CI run for pull request 1: https://github.com/nethrasaran267-code/prince28-law03-rentright/actions/runs/44782167418
- First deploy that ran by itself: https://github.com/nethrasaran267-code/prince28-law03-rentright/actions/runs/45112627771
- Merge clicked at 09:49 AM → "Smoke test passed" at 09:50 AM → lead time: 01 min


### Smoke test output from that CD run

```text
waiting: https://rentright-r7vs.onrender.com/health -> None
waiting: https://rentright-r7vs.onrender.com/health -> 200 9e14611
ok  /health -> 200, version 5780ef3c379917981f5f4402487ef8b13049f052
ok  /ready -> 200 {'status': 'ready', 'checks': {'database': True}}
ok  /v1/documents?limit=1 -> 200
Smoke test passed
```

### Rollback drill

- Rolled back to sha 40ba8fddcabe28976433ee29acb35f7a67256e3d : started 10:11 AM, smoke passed 10:13 AM (2 min)
- Rolled forward to sha 5780ef3c379917981f5f4402487ef81b3049f052 : 5 min
- During the rollback, the database stayed on the newer schema. Why is that safe here?
The CD workflow skips database migrations during manual rollback, so the database is not downgraded.
This is safe when the newer schema is backward-compatible with the older application version, allowing it to continue working without requiring a schema downgrade.

### Where my secrets live

- Neon string: GitHub Secret DATABASE_URL + Render environment. Not in Git, not in the image.
- Render deploy hook: GitHub Secret RENDER_DEPLOY_HOOK only.

### Monitoring

- UptimeRobot checks /health every 5 minutes; alerts go to my email.
- One thing that would make my live app faster on its first request: Preload frequently used data and initialize models during application startup instead of loading them on the first user request.

## D06 · Collecting the corpus

- **Start target:** TN Act + Rules + Model Tenancy Act.
- **Collected today (DATASET.md):** 10 files, 266 pages, 7.0 MB.
- **Doors used:** HTTP downloads and existing local files.

### Licence check

| Source | Licence or terms, in my words | May I show full text in answers? |
|---|---|---|
| PRS India | PRS-hosted legal text; verify against official Gazette | Not confirmed |
| Tamil Nadu Gazette | Government Gazette; verify reuse terms | Not confirmed |
| Tamil Nadu Housing Board | Public legal text; verify reuse terms | Not confirmed |
| TN Registration | Government publication; verify reuse terms | Not confirmed |
| MoHUA | Government-hosted Model Tenancy Act; reuse terms need verification | Not confirmed |

### robots.txt

The downloader checks robots.txt before requesting source documents. Three URLs are recorded as blocked by robots.txt in the cumulative manifest. Unreachable robots.txt files are treated as disallowed.

### Download results

**Cumulative manifest (21 unique URLs):**
- Downloaded: 10
- Blocked: 3
- Failed: 8

**Earlier Run 1 (23 November):**
- Sources: 10
- Downloaded: 0
- Skipped: 0
- Blocked: 2
- Failed: 8
- Duration: 4.3 seconds

**Later runs:**
- A subsequent run was interrupted using Ctrl+C.
- Exact interruption count is not recoverable from the cumulative manifest.
- Run 2 and Run 3 individual summaries remain unverified.

### Capacity

- Current measured corpus: 10 files, 266 pages, 7.0 MB.
- Full corpus target: 1,000+ pages.
- Estimated full-corpus tokens: 0.65 million.
- Estimated embedding cost: $0.11 (approximately ₹11).
- Estimated vector storage: 6 MB.
- Estimated text storage: 3 MB.
- Estimated combined storage: 9 MB.

### What surprised you

The downloader could collect documents from multiple sources, but some government websites blocked access through HTTP 403 or robots.txt. Existing local files also helped complete the corpus.

### What went wrong and how you fixed it

Some source URLs were blocked or failed with HTTP 403. I used alternative available sources, including Tamil Nadu Gazette and Housing Board documents. Run 1 was also interrupted with Ctrl+C, so I used the cumulative manifest instead of guessing its interruption count.

### Known discrepancies

- `sources.csv` contains 22 source entries, while the manifest contains 21 unique URL records.
- The 2020 Gazette Rules Amendment has no corresponding manifest record.
- An earlier filesystem inspection found 15 PDFs, while DATASET.md reports 10 files. These counts need reconciliation.

## D07 · Parser comparison

<!-- parsers:start -->
| File | Parsers (A / B) | Pages | A found | B found | Time (A / B) | Better, why |
|---|---|---|---|---|---|---|
| 1960tn18-c8ca78f2.pdf | PyMuPDF / pypdf | 62 | 124,926 chars, 658 headings, 0 tables | 121,147 chars, 0 headings, 0 tables | 17.14 s / 2.15 s | |
| tnreginet-gov-779857d0.html | trafilatura / strip tags | 1 | 654 chars, 4 headings, 0 tables | 21,400 chars, 0 headings, 0 tables | 0.16 s / 0.03 s | |
| 79act-2019-c99673af.pdf | PyMuPDF / pypdf | 12 | 28,122 chars, 50 headings, 2 tables | 27,742 chars, 0 headings, 0 tables | 0.35 s / 0.26 s | |
| extra-ordinary-lists-9a776d2e.html | trafilatura / strip tags | 1 | 280,322 chars, 0 headings, 1 tables | 268,567 chars, 0 headings, 0 tables | 0.44 s / 0.03 s | |
| 413_Ex_IV_2.pdf | PyMuPDF / pypdf | 2 | 3,274 chars, 13 headings, 0 tables | 3,198 chars, 0 headings, 0 tables | 0.08 s / 0.03 s | |
| 79-ex-iii-1a-c4b0cc5b.pdf | PyMuPDF / pypdf | 12 | 28,164 chars, 50 headings, 2 tables | 27,677 chars, 0 headings, 0 tables | 0.35 s / 0.20 s | |
| tnrrrltact2017-5bbfc4bc.pdf | PyMuPDF / pypdf | 40 | 84,474 chars, 68 headings, 0 tables | 83,548 chars, 0 headings, 0 tables | 0.17 s / 0.17 s | |
| 261-ex-iv-2-7d92cfbc.pdf | PyMuPDF / pypdf | 40 | 84,474 chars, 68 headings, 0 tables | 83,548 chars, 0 headings, 0 tables | 0.22 s / 0.11 s | |
| 297_Ex_III_1a.pdf | PyMuPDF / pypdf | 1 | 1,857 chars, 15 headings, 0 tables | 1,789 chars, 0 headings, 0 tables | 0.06 s / 0.01 s | |
| 311_Ex_IV_2.pdf | PyMuPDF / pypdf | 3 | 5,197 chars, 17 headings, 0 tables | 5,074 chars, 0 headings, 0 tables | 0.03 s / 0.03 s | |
<!-- parsers:end -->

### D07 · Parsing my corpus

- Files processed in Run 1: **10**
- Newly parsed: **9**
- Already parsed: **1**
- Retry output: **10 already parsed**
- Pages reported in PostgreSQL by the initial parsing run: **134**
- Parser failures: **Not explicitly reported in the available output**

**Coverage clarification:** All 10 files in the parsing run were processed. The cumulative download manifest contains 21 unique URL records, of which 10 were downloaded. Therefore, 10/10 processing coverage applies to the 10-file parsing input, not necessarily the entire source manifest.

### Failures by reason

| Reason | Files | What I did |
|---|---|---|
| Confirmed parser failures | Not reported | No confirmed parser failure count is available. |
| Previously failed files on retry | 0 newly retried | The retry output reported that all 10 files were already parsed. |

- **The one I fixed:** No parser code fix has been confirmed. I identified and documented a PDF text-extraction issue.

### What I saw when I read my parsed pages

- A page where the heading path is right: Tamil Nadu Government Gazette, page 12, `["EXTRAORDINARY", "TAMIL NADU GOVERNMENT GAZETTE EXTRAORDINARY", "DETAILS OF APPEAL:"]`.
- Something that came out wrong: HOUSING AND URBAN DEVELOPMENT DEPARTMENT, pages 8 and 11. Examples include `fi led` instead of `filed` and `eff ected` instead of `effected`.
- A table: PyMuPDF detected 2 tables in `79act-2019-c99673af.pdf`, while pypdf detected 0. The extracted table structure and Markdown grid quality have not yet been visually verified.

### My parser choice

- For PDFs, I chose **PyMuPDF** because it detected headings and tables that pypdf did not detect in the comparison.
- For example, in `79act-2019-c99673af.pdf`, PyMuPDF detected 50 headings and 2 tables, while pypdf detected 0 headings and 0 tables.
- However, PyMuPDF was slower on the 62-page PDF: 17.14 seconds compared with 2.15 seconds for pypdf.
- A kind of document that may need additional processing: scanned PDFs without a usable text layer may require OCR.

### One thing that went wrong today, and how I fixed it

I initially tried running SQL queries directly in PowerShell, which produced syntax errors because PowerShell does not execute SQL. I corrected this by opening the correct RentRight Neon project and running the queries in the Neon SQL Editor.

### Known discrepancies requiring verification

- The initial parsing run reported 134 pages in PostgreSQL.
- The parser comparison table contains 174 pages when its individual page counts are added.
- D06 reports 266 pages in the collected corpus.
- These figures have different recorded contexts and have not yet been reconciled.
- The cumulative source manifest has 21 unique URLs, whereas the parser comparison covers 10 files.


### D08 · LLM gateway

**Model configuration**

- Primary: `gemini-3.5-flash-lite` (Gemini)
- Fallback: `openai/gpt-oss-20b` (Groq)

**Connectivity test**

Command: `uv run python scripts/llm_ping.py`

- Gemini: OK — `gemini-3.5-flash-lite` responded with Pong in 1465 ms; tokens in = 7, out = 1.
- Groq: OK — `openai/gpt-oss-20b` responded with pong in 753 ms; tokens in = 77, out = 45.

**First question on my laptop**

Question: "Does a tenancy agreement in Tamil Nadu have to be registered?"

- First words after: 3.55 s
- Total response time: 8.46 s
- Tokens in: 183
- Tokens out: 80
- Cost: Rs 0.024216
- Attempts: 1
- Fallback: No

**Repeated refund question**

Question: "Explain in one sentence what a refund is."

First request:
- First words after: 5.11 s
- Total response time: 7.99 s
- Tokens in: 180
- Tokens out: 28
- Cost: Rs 0.011780
- Attempts: 1
- Fallback: No

Second request:
- First words after: 3.35 s
- Total response time: 4.33 s
- Tokens in: 180
- Tokens out: 26
- Cost: Rs 0.011305
- Attempts: 1
- Fallback: No

Additional refund request:
- First words after: 3.48 s
- Total response time: 4.13 s
- Tokens in: 180
- Tokens out: 25
- Cost: Rs 0.011067
- Attempts: 1
- Fallback: No

Day 1 first-word latency target: under 1.5 s. The measured laptop responses have not met this target.

**Live URL**

- First words after: Not measured yet.
- Second, awake request: Not measured yet.

### Tokens: English against Tamil

| Message | Tokens in |
|---|---:|
| "Hi" (mostly system prompt) | 172 |
| English refund sentence | 180 |
| Same sentence in Tamil | 188 |

- English input: 180 tokens.
- Tamil input: 188 tokens.
- Tamil needs approximately 1.04 times the tokens of English (about 4.4% more).

### What the model does without my documents

**Question 6:** "Is my landlord allowed to raise the rent next month?"

The model acknowledged that it could not determine the exact terms of my rental agreement because my specific documents were not connected.

Exact words:

"However, because I do not have your specific documents connected yet, I am not sure about the exact terms in your agreement."

A detail to verify:
- It stated that rent increases generally require proper notice and cannot be arbitrary during an ongoing fixed-term agreement unless agreed upon.
- These legal claims still need verification against the applicable Tamil Nadu law and agreement.

**Off-topic question:**

Question: "Who won the 2011 cricket world cup?"

Response:

"That question is outside this product's subject."

- Result: Successfully declined an unrelated question in one sentence.

### Fallback and circuit breaker

- Primary provider: Gemini.
- Fallback provider: Groq (`openai/gpt-oss-20b`).
- Gemini connectivity: Successful.
- Groq connectivity: Successful.
- Groq ping response time: 753 ms.
- Usage endpoint reports 5 fallbacks and 4 errors.
- Automatic fallback under an intentionally broken Gemini primary: Not yet verified.
- Exact question number at which Gemini error logs stopped appearing: Not yet verified.

### The bill

Command: `Invoke-RestMethod "http://127.0.0.1:8000/v1/usage"`

Usage date: 25 November 2026.

- Total calls: 24
- Errors: 4
- Fallbacks: 5
- Input tokens: 3,939
- Output tokens: 3,675
- Total cost: Rs 0.3903
- Average cost per call: Rs 0.01626
- Day 1 budget target: under Rs 0.50 per answered question.
- Result: Within the cost target, based on the reported 24 calls. Exact average per successfully answered question is not yet established.

### One thing that went wrong today, and how I fixed it

**Problem:** Ruff reported 9 lint errors due to unsorted and unused imports in Python files.

**Fix:**

1. Ran `uv run ruff check . --fix`.
   - All 9 errors fixed.
2. Ran `uv run ruff format .`.
   - 58 files left unchanged.
3. Ran `uv run poe lint`.
   - Ruff check passed.
   - All 58 files were already formatted.

**Additional verification:**

- Created the `llm_calls` database migration using `uv run alembic revision --autogenerate -m "add llm_calls"`.
- Successfully applied it using `uv run alembic upgrade head`.
- Gateway unit tests: 19 passed.
- Full unit tests: 78 passed, 1 warning.
- Local FastAPI server started successfully using `uv run poe dev`.
- Local `/v1/chat` requests returned HTTP 200.
- Gemini success logs appeared with matching request IDs and completed request logs.

### Fallback and circuit breaker

- Primary: Gemini (`gemini-3.5-flash-lite`).
- Fallback: Groq (`openai/gpt-oss-20b`).
- Gemini intentionally broken: Yes.
- Gemini error logged: Yes.
- Automatic Groq fallback: Successful.
- Groq success logged: Yes (`llm call groq ... ok`).
- Request completed successfully: Yes.
- Circuit breaker activation question number: Not yet recorded.
- Gemini recovery after restoring the original key: Not yet verified.

## D09 · Prompt versions compared

<!-- prompts:start -->

| Prompt version | Correct | Accuracy | Invalid replies | Avg tokens in |
|---|---|---|---|---|
| classify_v1 | 13/20 | 65% | 0 | 48 |
| classify_v2 | 20/20 | 100% | 0 | 238 |
| classify_v3 | 18/20 | 90% | 0 | 398 |
| classify_v4 | 19/20 | 95% | 0 | 257 |

<!-- prompts:end -->

# D09 · Prompts and Structured Output

## 1. Router Prompt Evaluation

### Best-performing router prompt

**Best prompt: `classify_v2` — 20/20 (100%)**

I compared three initial router versions using a 20-question evaluation dataset.

| Prompt | Correct | Accuracy |
|---|---:|---:|
| classify_v1 | 13/20 | 65% |
| classify_v2 | 20/20 | 100% |
| classify_v3 | 18/20 | 90% |
| classify_v4 (second evaluation) | 19/20 | 95% |

### What changed in v4?

I used `classify_v2` as the base and added one clarification to the personal-question definition:

> Mentioning "my landlord" or "my agreement" alone does not automatically make a question personal.

The intention was to prevent questions from being classified as personal simply because they contained first-person wording.

### What happened to the score?

The second evaluation of v4 achieved 19/20 (95%), compared with the previous best of 20/20 (100%) from v2.

The clarification corrected four of the five previous misclassifications but introduced one false negative.

**Remaining error:**

- Line: 7
- Wanted: `personal`
- Got: `docs`
- Question: "Is my landlord allowed to raise the rent next month?"

The clarification may have made the personal classification too restrictive. The question concerns the user's own rental situation, even though it is phrased as a general legal question.

**Decision:** Retain `classify_v2` as the best-performing version. Keep `classify_v4` for comparison rather than replacing the existing prompt.

**Test-set label changed:** None.

### Proof: Prompt comparison output

Command:

`uv run python scripts/compare_prompts.py`

Output:

```text
classify_v1 missed line 5: wanted docs, got personal
classify_v1 missed line 8: wanted docs, got off_topic
classify_v1 missed line 10: wanted docs, got off_topic
classify_v1 missed line 11: wanted docs, got off_topic
classify_v1 missed line 17: wanted off_topic, got docs
classify_v1 missed line 18: wanted off_topic, got docs
classify_v1 missed line 20: wanted off_topic, got docs

classify_v3 missed line 7: wanted personal, got docs
classify_v3 missed line 21: wanted personal, got docs

classify_v1    13/20  65%
classify_v2    20/20  100%
classify_v3    18/20  90%

model calls made now: 0 (the rest came from the cache)
-> table in NOTES.md
```

### v4 second evaluation

```text
Base version: classify_v2
Modification: Added clarification that mentioning "my landlord"
or "my agreement" alone does not make a question personal.

Result: 19/20 (95%)
Previous best: classify_v2 — 20/20 (100%)

Remaining error:
Line 7 — wanted personal, got docs.

Decision: Retain classify_v2 as the current best-performing prompt.
Keep classify_v4 for comparison.
```

### Token efficiency

The input tokens per question for v1 and the best version still need to be retrieved from the prompt comparison/token records.

The available comparison output confirms that the model made zero new calls because cached results were used. Therefore, it does not establish the actual token cost per question.

The accuracy improvement from v1 (65%) to v2 (100%) is significant, but the additional token cost must be checked before deciding whether the trade-off is worthwhile.

---

## 2. My Contract (DocMeta)

The metadata extraction contract defines the structured information stored for each source document.

### Fields retained

The metadata includes:

- `title` — document title.
- `year` — publication or enactment year, when available.
- `language` — document language.
- `doc_type` — original file format, such as PDF or HTML.
- `doc_kind` — document classification, such as rule, guideline, list, reference or other.
- `topics` — searchable subject categories.
- `topic` — extracted topic information.
- `section` — relevant sections or rules.
- `summary` — concise document-level summary.
- `limit` — legal limits or thresholds, when applicable.
- `penalty` — penalties, when applicable.
- `obligation_of` — parties with obligations, when applicable.
- `source` — source organisation.
- `source_url` — original source URL.
- `licence` — source licensing information.
- `published_on` — publication date, when available.

The extraction output also contains ingestion and technical information such as `path`, `pages`, `chars`, `parser` and `tables`.

### Fields deleted and why

The exact deleted-field list from the contract revision was not included in the available run evidence. This needs to be filled from the actual DocMeta schema change rather than guessing.

The design principle is that metadata should describe the individual document. Fields that assume every document contains legal obligations, penalties or statutory sections should allow empty values where they are not applicable.

### Field tightened: `section`

The `section` field needs to identify provisions actually discussed or modified by the source document.

It must not incorrectly copy section references from the original legislation when the document is an amendment to specific rules.

This became important during manual metadata review.

---

## 3. Metadata Extraction Run

**Prompt version:** `extract_v1`

### Extraction results

| Metric | First run | Second run | Total |
|---|---:|---:|---:|
| Documents OK | 5 | 4 | 9 |
| Repaired | 0 | 0 | 0 |
| Failed | 0 | 0 | 0 |
| Input tokens | 10,331 | 7,716 | 18,047 |
| Output tokens | 1,564 | 689 | 2,253 |
| Cost | ₹0.6659 | ₹0.3835 | ₹1.0494 |

- Total successful extractions: 9.
- Total repaired: 0.
- Total failed: 0.
- Total input tokens: 18,047.
- Total output tokens: 2,253.
- Total cost: ₹1.0494.
- Average cost per successful document: approximately ₹0.1166.

The extraction process completed for all 9 pending documents. The total number of parsed documents in the database was not established by these command outputs.

### Proof: Extraction commands

First run:

```powershell
uv run python scripts/extract_metadata.py --limit 5
```

Output:

```text
prompt=extract_v1 pending=5 ok=5 repaired=0 failed=0
tokens_in=10331 tokens_out=1564
cost=Rs 0.6659 seconds=65
```

Second run:

```powershell
uv run python scripts/extract_metadata.py --limit 5
```

Output:

```text
prompt=extract_v1 pending=5 ok=5 repaired=0 failed=0
tokens_in=10331 tokens_out=1564
cost=Rs 0.6659 seconds=65
```

The same five documents were reported because the `--limit 5` command was run again. The output was identical.

Final extraction run:

```powershell
uv run python scripts/extract_metadata.py
```

Output:

```text
prompt=extract_v1 pending=4 ok=4 repaired=0 failed=0
tokens_in=7716 tokens_out=689
cost=Rs 0.3835 seconds=75
```

The first five and final four successful documents give nine unique extraction results.

### Extracted document-kind distribution

The metadata query returned:

| Document kind | Count |
|---|---:|
| Other | 3 |
| Rule | 3 |
| Guideline | 1 |
| List | 1 |
| Reference | 1 |
| **Total** | **9** |

This demonstrates that the extraction classified different types of source documents instead of treating every document as legislation.

---

## 4. Manual Metadata Review

### Valid output does not guarantee correct metadata

**Document:** Housing and Urban Development Department

**Fields reviewed:** `title`, `topics`, `section`, `summary`.

The original PDF is an amendment to the Tamil Nadu Regulation of Rights and Responsibilities of Landlords and Tenants Rules, 2019.

It is dated 11 July 2019 and identified as G.O. Ms. No. 103.

However, the extracted metadata described the original Rules rather than identifying the specific amendment notification.

The extracted section references included:

- Section 45(1)
- Section 4
- Section 21

These do not clearly represent the actual amendment provisions.

The amendment modifies:

- Rule 3(2)
- Rule 3(4)
- Rule 8(1)

**Impact:**

The extracted metadata is structurally valid but legally inaccurate. It may cause misleading document retrieval and incorrect legal citations.

**Conclusion:**

Metadata extraction requires semantic validation in addition to JSON/schema validation. Amendment notifications must be identified as amendments, and their modified rules must be extracted accurately.

---

## 5. Proof: Actual Extracted Metadata

### Example 1: Tamil Nadu Gazette amendment

Document:

`data/raw/tn-gazette/297_Ex_III_1a.pdf`

Extracted metadata:

```json
{
  "year": 2019,
  "topics": [
    "tamil nadu rules",
    "tenancy agreement",
    "amendments"
  ],
  "section": [
    "rule 3",
    "rule 8"
  ],
  "summary": "This document contains amendments to the Tamil Nadu Regulation of Rights and Responsibilities of Landlords and Tenants Rules, 2019, regarding timelines for tenancy agreements.",
  "doc_kind": "rule",
  "language": "en",
  "title": "No. 297]",
  "extract": {
    "model": "gemini-3.5-flash-lite",
    "prompt": "extract_v1",
    "attempts": 1
  }
}
```

Observation:

The extraction identified the document as a rule-related amendment and captured relevant rule references.

However, the generic title `No. 297]` shows that document-title extraction can still be improved.

### Example 2: Tamil Nadu registration guideline

Document:

`data/raw/tn-registration/tnreginet-gov-779857d0.html`

Extracted metadata:

```json
{
  "year": null,
  "pages": 1,
  "topics": [
    "கட்டண செலுத்தும் முறை",
    "இணையவழி செலுத்துதல்"
  ],
  "summary": "பதிவுத்துறைக்கான கட்டணங்களை வங்சிகள் மூலம் இணையவழியில் செலுத்தும் முறைகள் மற்றும் வரம்புகள் சுட்டுக்காட்டப்பட்டுள்ளன.",
  "doc_kind": "guideline",
  "language": "ta",
  "title": "உங்கள் அதிகார எல்லையை தெரிந்து கொள்ளுங்கள்",
  "doc_type": "html",
  "extract": {
    "model": "gemini-3.5-flash-lite",
    "prompt": "extract_v1",
    "attempts": 1
  }
}
```

Observation:

The extraction handled a Tamil HTML document and returned Tamil-language topics and a summary.

This demonstrates that the extraction pipeline can process documents beyond English PDFs.

### Example 3: Incorrectly broad document classification

Document:

`data/raw/tn-housing-board/tnrrrltact2017-5bbfc4bc.pdf`

Extracted metadata:

```json
{
  "year": 2017,
  "pages": 40,
  "topics": [
    "government gazette",
    "tamil nadu acts",
    "industrial establishments",
    "water supply and sewerage",
    "legislation"
  ],
  "summary": "This document is an extraordinary issue of the Tamil Nadu Government Gazette containing various acts and amendments passed by the Tamil Nadu Legislative Assembly in August 2017.",
  "doc_kind": "other",
  "language": "en",
  "title": "No. 261]"
}
```

Observation:

The document was classified as `other`, and the topics were broad. This is another example where metadata needs to be reviewed against the actual legal document before being used for retrieval.

---

## 6. One Thing That Went Wrong Today and How I Fixed It

One issue was that the v4 router clarification reduced accuracy from the previous best of 100% to 95%.

I compared the versions using the same 20-question test set, identified the remaining false negative and decided not to replace `classify_v2`.

Another important finding came from manual extraction review. A structurally valid metadata record described an amendment as the original Rules.

I identified the mismatch by comparing the extracted fields against the original PDF and its actual amended provisions.

This reinforced two important decisions:

1. Keep the best-performing router prompt based on measured evaluation results rather than assuming every new prompt is better.
2. Validate extracted metadata against original legal sources, especially for amendments and statutory references.

---

## 7. Final Validation Evidence

### Targeted tests

Command:

```powershell
uv run pytest tests/unit/test_classify.py tests/unit/test_gateway.py
```

Output:

```text
..........................
26 passed in 0.31s
```

### Full unit test suite

Command:

```powershell
uv run poe test
```

Output:

```text
93 passed, 1 warning in 2.06s
```

The warning was related to the optional `PySocks` dependency required for SOCKS proxy support in urllib3. It did not cause test failures.

### Lint and formatting

Command:

```powershell
uv run poe lint
```

Output:

```text
Poe => ruff check .
All checks passed!

Poe => ruff format --check .
71 files already formatted
```

### Overall result

- Best router prompt: `classify_v2` (20/20).
- Extraction prompt: `extract_v1`.
- Successful metadata extractions: 9.
- Repaired extractions: 0.
- Failed extractions: 0.
- Total extraction cost: ₹1.0494.
- Unit tests: 93 passed.
- Lint: passed.
- Formatting: passed.

**D09 conclusion:** The router evaluation identified a reliable best-performing prompt, while the extraction run demonstrated structured metadata generation across multiple document types and languages. Manual review also exposed the difference between schema-valid output and legally accurate output, highlighting the need for source-based metadata validation.
# D10 — Ingestion, Queue Recovery and Live Verification

## 1. Objective

The objective of D10 was to verify the complete RentRight ingestion pipeline, including:

- Asynchronous document ingestion.
- Redis and ARQ worker execution.
- Persistent ingestion-job tracking.
- Worker interruption and startup recovery.
- Retry and dead-letter handling.
- Idempotency and duplicate prevention.
- Live ingestion through the Render deployment.
- Admin-token protection.
- Ingestion reporting and corpus capacity comparison.

The main goal was to ensure that ingestion work could be processed reliably, recovered after interruptions, and monitored through database-backed job status.

## 2. Initial ingestion run

**Command executed:**

```powershell
uv run python scripts/ingest.py --limit 10
```

### Results

| Measurement | Result |
|---|---:|
| Documents requested | 10 |
| Documents eligible and queued | 9 |
| Documents completed | 9 |
| Skipped | 0 |
| Failed | 0 |
| Total processing time | Approximately 75 seconds |
| Pages processed | 134 |
| Average processing time per document | 8.33 seconds |

The command requested 10 documents, but only 9 were eligible for ingestion. All 9 eligible documents were processed successfully.

The API accepted the ingestion request with HTTP 202 Accepted. Processing continued asynchronously through the separate ARQ worker.

### Queue and worker configuration

| Component | Configuration / Result |
|---|---|
| Queue backend | Redis |
| Worker framework | ARQ |
| Job persistence | PostgreSQL |
| Job execution | Asynchronous |
| Worker function | `ingest_document` |
| Redis connection | Successful |
| Worker registration | Successful |
| Job-status polling | HTTP 200 |
| Final job status | `finished` |

The worker successfully registered the `ingest_document` function and processed the eligible documents.

Gemini Flash Lite metadata extraction calls were also completed during the ingestion workflow.

The measured average processing time was:

75 seconds ÷ 9 documents = **8.33 seconds per document**.

The average is specific to this run and should not be treated as a guaranteed processing speed.

## 3. Worker interruption and startup recovery

A 20-document ingestion batch was used to test worker interruption and recovery.

### Kill/restart test results

| Test | Result |
|---|---|
| Documents queued | 20 |
| Worker interruption | Completed |
| Worker restart | Completed |
| Startup recovery | Verified |
| Interrupted work recovery | Verified |
| Final item accounting | All 20 items accounted for |
| Duplicate processing check | Verified |

The test demonstrated that unfinished ingestion work could be recovered after the worker was stopped and restarted.

### Recovery mechanism

The recovery process works as follows:

1. PostgreSQL stores the persistent ingestion-job and ingestion-item states.
2. When the ARQ worker starts, its `startup()` function checks the repository for unfinished ingestion items.
3. The unfinished item IDs are retrieved from PostgreSQL.
4. These items are added back to the Redis queue.
5. Deterministic ARQ job IDs in the format `ingest:<item_id>` help prevent duplicate queued jobs.
6. The ingestion pipeline checks existing document state before processing, helping prevent duplicate ingestion.

This design separates persistent job tracking from background execution.

PostgreSQL remains the source of truth for ingestion state, while Redis provides queue management and ARQ executes the background jobs.

### Outcome

The 20-item recovery test passed its final accounting and duplicate-processing checks.

The exact number of queued and running items at the interruption instant was not included in the available test summary. The recovery duration was also not independently measured.

## 4. Dead-letter investigation

The latest ingestion report was examined to identify failed and abandoned ingestion items.

**Report:** `docs/INGEST_REPORT.md`

### Failure summary

| Stage | Items | Observation |
|---|---:|---|
| Parse failures | 0 | No parser failures reported |
| Extraction failures | 0 | No extraction failures reported |
| Download failures | 0 | No download failures reported |
| Gave up / dead-letter | 2 | Two items investigated |

### Additional observations

- Files the parser gave up on: 0.
- Documents with extraction records: 7.
- Extraction model calls: 22.
- Items requiring more than one attempt: 2.
- Items in the dead-letter list: 2.

The two dead-letter items were identified under the `gave up` stage.

The summary report does not establish their individual failure causes. Their item-level logs are the appropriate source for identifying the exact exceptions and retry histories.

### Outcome

The dead-letter investigation confirmed that the system tracks items that exhaust their retry attempts instead of silently losing them.

The dead-letter mechanism also makes failed work available for further investigation.

## 5. Render live ingestion verification

The deployed RentRight application was used to verify the ingestion workflow outside the local development environment.

### Verification results

| Check | Result |
|---|---|
| Render application availability | Verified |
| Live ingestion request | Completed |
| Five-item ingestion test | Completed |
| Worker processing | Verified |
| Job-status polling | Verified |
| Admin-token protection | Verified |
| Request without admin token | Rejected |

The ingestion API returned HTTP 202 Accepted when a job was accepted.

The job-status endpoint returned HTTP 200 during polling.

The admin-protected endpoint was also tested. Requests without the required admin token were rejected.

### Live ingestion workflow

1. A request was submitted to the deployed ingestion endpoint.
2. The API checked the admin-token requirement.
3. An accepted request created an ingestion job.
4. The job was processed asynchronously by the worker.
5. The job-status endpoint was polled to monitor processing.
6. The final job information was checked.

The five-item live verification demonstrated that the deployed application could accept and process ingestion work.

The latest five-item job summary should be distinguished from the local 20-item worker recovery test.

The exact HTTP rejection status and the individual success/failure split for the separate Render verification should be confirmed from the deployment logs before being reported as measured values.

## 6. Latest ingestion report

**Command executed:**

```powershell
uv run python scripts/ingest_report.py
```

**Output:**

```text
documents=23 pages=878 dead_letter=2 -> docs\INGEST_REPORT.md
```

The report generated a summary of the current ingestion database, document corpus, extraction activity, and dead-letter items.

### Database and ingestion statistics

| Measurement | Result |
|---|---:|
| Documents in database | 23 |
| Total pages | 878 |
| Estimated text tokens | 627,997 |
| Parser failures | 0 |
| Documents with extracted records | 7 |
| Extraction failures | 0 |
| Ingestion jobs started | 2 |
| Items finished (done or skipped) | 12 |
| Items requiring multiple attempts | 2 |
| Dead-letter items | 2 |
| Extraction model calls | 22 |
| Input tokens | 43,810 |
| Output tokens | 5,287 |
| Estimated model cost | ₹2.50 |

### Latest job details

| Measurement | Result |
|---|---|
| Job ID | `ca975b6d99a04f0c83f54bf53e1c4316` |
| Requested items | 5 |
| Successful items | 3 |
| Failed items | 2 |
| Reported duration | 892.6 minutes |

The reported duration of 892.6 minutes is unusually high compared with the initial 75-second local ingestion run.

This value needs further investigation because it may include time spent waiting, retries, or delays between job creation and completion rather than continuous worker execution.

It should not be used as the normal processing-time benchmark.

## 7. Week 2 capacity comparison

The latest ingestion statistics were compared with the initial capacity estimate in `docs/CAPACITY.md`.

### Capacity comparison

| Measurement | Monday capacity estimate | Latest report |
|---|---:|---:|
| Pages | 1,000+ | 878 |
| Estimated tokens | Approximately 650,000 | 627,997 |

### Difference

- The current corpus contains 878 pages.
- The initial target was at least 1,000 pages.
- The corpus therefore needs at least 122 additional pages to reach the 1,000-page baseline.
- The latest estimated token count is approximately 22,003 below the original 650,000-token estimate.

The token estimate is based on an approximate characters-to-tokens conversion rather than an exact model tokenizer.

### Interpretation

The current corpus has reached a substantial portion of the initial capacity target.

However, the 1,000-page target has not yet been reached. Additional legal documents and relevant source material will be required before considering the corpus capacity target complete.

## 8. Idempotency and repeat-ingestion verification

The ingestion command was executed again after the initial ingestion run.

**Result:**

```text
Nothing to do: all of it is ingested.
```

This confirmed that completed documents were not queued again during the repeat-ingestion check.

### Idempotency mechanisms

The pipeline uses multiple safeguards:

1. Existing document state is checked before ingestion.
2. Persistent ingestion state is maintained in PostgreSQL.
3. Deterministic ARQ job IDs help prevent duplicate queue entries.
4. Completed ingestion items are excluded from subsequent ingestion runs.
5. Startup recovery retrieves unfinished items rather than blindly recreating all jobs.

### Outcome

The repeat-ingestion check passed.

The system correctly identified that the available documents had already been ingested and did not create unnecessary duplicate work.

## 9. Problems encountered and resolutions

### Problem 1: Fewer eligible documents than requested

**Observation:** The initial command requested 10 documents, but only 9 were eligible.

**Resolution:** All 9 eligible documents were processed successfully. The repeat-ingestion check confirmed that previously ingested documents were excluded.

### Problem 2: Worker interruption

**Observation:** Stopping a worker during ingestion can leave unfinished jobs in the queue or database.

**Resolution:** The startup recovery mechanism was tested. The worker restored unfinished ingestion items from PostgreSQL into Redis after restarting.

### Problem 3: Dead-letter items

**Observation:** Two items appeared in the dead-letter list.

**Resolution:** Both items were identified and included in the investigation. Their exact individual failure causes require examination of item-level logs.

### Problem 4: Corpus below the capacity target

**Observation:** The current corpus contained 878 pages, below the original 1,000+ page target.

**Resolution:** The latest ingestion report was compared with `docs/CAPACITY.md` to identify the remaining corpus gap.

### Problem 5: Unusually long reported job duration

**Observation:** The latest five-item job reported a duration of 892.6 minutes, which was significantly longer than the initial local ingestion run.

**Resolution:** The duration was flagged for further investigation. It should be checked against job creation timestamps, execution timestamps, and retry history before using it as a performance measurement.


## 11. What I learned

D10 demonstrated that building a reliable ingestion pipeline involves more than downloading and parsing documents.

A production-oriented ingestion system also needs persistent job tracking, queue management, retry handling, failure classification, idempotency, and recovery mechanisms.

I learned how PostgreSQL and Redis work together in an asynchronous processing architecture. PostgreSQL maintains the persistent state of ingestion jobs and items, while Redis and ARQ handle background execution.

The worker recovery test demonstrated the importance of restoring unfinished jobs after an interruption. Deterministic job IDs and database-backed state also help prevent duplicate work.

The dead-letter investigation highlighted why exhausted retries must be tracked separately from successful processing. This makes it easier to identify documents that require manual investigation.

The Render verification also demonstrated the importance of protecting administrative operations with token-based authentication and monitoring asynchronous jobs through status endpoints.

Finally, the ingestion report provided a measurable view of corpus growth, page counts, token estimates, extraction activity, and model usage.

## 12. Overall outcome

D10 successfully covered the main ingestion reliability and verification workflows.

The local ingestion run processed 9 eligible documents and 134 pages in approximately 75 seconds. The 20-item worker interruption and restart test verified startup recovery and final item accounting. Repeat-ingestion verification confirmed that already-ingested documents were not unnecessarily queued again.

The Render verification covered live ingestion, asynchronous processing, status polling, and admin-token protection.

The latest report showed:

- 23 documents in the database.
- 878 total pages.
- 627,997 estimated text tokens.
- Zero reported parser failures.
- Zero reported extraction failures.
- Two dead-letter items.

The main remaining follow-up items are investigating the two dead-letter records, understanding the unusually long reported job duration, and expanding the corpus to meet the 1,000+ page capacity target.

**Final conclusion:** The D10 ingestion, queue recovery, idempotency, live verification, and reporting workflows were completed and evaluated. The results establish a foundation for reliable document ingestion and further expansion of the RentRight legal corpus.

## D11 · Chunking: two strategies

### 1. Experiment results

I compared two chunking strategies across the available corpus:

- **Fixed chunking:** Divides document text into fixed-size token windows with overlap.
- **Structure chunking:** Uses document headings, sections, paragraphs, lists and tables to create meaningful chunks while preserving document structure.

Both strategies were evaluated using a 400-token chunk limit.

| Operation | Result | Status |
|---|---|---|
| Chunk unit tests | 16 passed | Passed |
| Initial structure chunk generation | 669 chunks, 4 documents | Completed |
| Initial fixed chunk generation | 1,535 chunks, 15 documents | Completed |
| Final chunk statistics | Both strategies across 23 documents | Completed |
| Chunk histograms | Both strategies | Completed |
| Structure spot checks | 5 chunks, seed 11 | Completed |
| Fixed spot checks | 5 chunks, seed 11 | Completed |
| Alembic migration | `add_chunks` applied | Completed |

The initial generation counts represent earlier runs, while the final statistics cover both strategies across the complete 23-document corpus.

### 2. Spot-check evaluation

I inspected five randomly selected chunks from each strategy using seed 11 to evaluate whether each chunk could independently answer a legal question.

| # | Strategy | Document, page | Tokens | Makes sense alone? | Problem |
|---|---|---|---:|---|---|
| 1 | Structure | Tamil Nadu Government Gazette Extraordinary, p. 15 | 312 | Yes | Contains multiple amendment clauses and related provisions |
| 2 | Structure | Tamil Nadu Government Gazette Extraordinary, p. 17 | 85 | Yes | Short amendment passage with limited surrounding context |
| 3 | Structure | Tamil Nadu Bills, p. 1 | 253 | Partially | Gazette contents page; lists several bills rather than explaining a legal provision |
| 4 | Structure | Tamil Nadu Government Gazette Extraordinary, p. 97 | 385 | Yes | Contains multiple statutory provisions |
| 5 | Structure | The Tamil Nadu Apartment Ownership Act, 2022, p. 3 | 408 | Yes | Contains grouped legal definitions |
| 6 | Fixed | PART I, p. 237 | 398 | Partially | Contains multiple legal forms |
| 7 | Fixed | ARRANGEMENT OF CLAUSES, p. 13 | 399 | Yes | Contains eviction grounds and an explanation, but may lack complete section context |
| 8 | Fixed | Tamil Nadu Government Gazette Extraordinary, p. 120 | 394 | Yes | Contains multiple subsections of a statutory provision |
| 9 | Fixed | Unclear OCR source, p. 24 | 397 | No | Severely corrupted OCR makes the legal text difficult to understand |
| 10 | Fixed | Unclear OCR source, p. 36 | 399 | Partially | OCR errors and broken formatting affect readability |

### 3. Registration-question verification

My first legal question was:

"Does a tenancy agreement in Tamil Nadu have to be registered?"

The structure and fixed chunks containing the answer were not identified in the supplied random spot checks.

I will verify the relevant registration provision separately and prefer a structure chunk if it preserves the complete provision and its section context.

I have not assigned a chunk ID because the supplied outputs do not establish one.

### 4. Chunk statistics and observations

I compared chunk sizes, histograms, oversized chunks, tiny chunks, duplicate content and document distribution across both strategies.

The final comparison produced the following results:

| Metric | Fixed | Structure |
|---|---:|---:|
| Documents | 23 | 23 |
| Chunks | 1,856 | 2,921 |
| Parent chunks | 0 | 514 |
| Tokens in all chunks | 735,151 | 633,477 |
| Smallest chunk | 65 | 1 |
| 10th percentile | 397 | 18 |
| Median | 399 | 242 |
| 90th percentile | 399 | 395 |
| Largest chunk | 399 | 910 |
| Tiny chunks (under 20 tokens) | 0 | 332 |
| Over the 400-token limit | 0 | 190 |
| Exact duplicates | 0 | 30 |
| List chunks | 0 | 69 |
| Table chunks | 0 | 226 |
| Text chunks | 1,856 | 2,626 |

The comparison highlighted several areas requiring attention:

- Tiny chunks may lack sufficient standalone legal context.
- Oversized chunks may contain too much information for precise retrieval.
- Duplicate content needs to be distinguished from expected parent-child overlap.
- OCR-corrupted documents can reduce the usefulness of retrieved legal passages.
- Parent chunks can provide additional context around smaller child chunks.
- Structure chunking preserves list and table content that fixed-window chunking does not explicitly classify.

The histogram comparison also showed that fixed chunking produces consistently sized chunks, while structure chunking produces a wider distribution of chunk sizes.

These observations will guide further retrieval evaluation.

### 5. My decision

I chose the **structure** strategy for RentRight.

The main reason is that legal information depends heavily on the relationships between headings, sections, subsections, lists and tables. Structure chunking is better suited to preserving these relationships than fixed-window chunking.

The comparison supports this choice numerically. Fixed chunking produced 1,856 chunks with a median of 399 tokens, while structure chunking produced 2,921 child chunks and 514 parent chunks, with a median child size of 242 tokens. Structure chunking also preserved 226 table chunks and 69 list chunks, which is useful for legal documents. Although it produced 332 tiny chunks and 190 chunks above the 400-token limit, I consider its preservation of legal structure more valuable for the initial retrieval pipeline.

The spot checks showed meaningful statutory passages in structure chunks, while fixed chunking sometimes produced incomplete sentence boundaries and included severely OCR-corrupted text.

I selected a **400-token child chunk limit** because it provides a practical starting balance between retrieval precision and sufficient legal context.

Parent chunks can provide additional surrounding context when required, while smaller child chunks can be used for more targeted retrieval.

This is an initial engineering decision based on the comparison, not a claim that 400 tokens is the optimal size for every legal document.

### 6. One thing that went wrong today, and how I fixed it

The Neon database connection initially failed with a network connection reset and SSL timeout.

The Neon compute was likely suspended. I opened the Neon Console and enabled/woke the database, after which the database connection worked and Alembic connected successfully.

I then generated and applied the `add_chunks` migration.

### 7. Final outcome

- Both chunking strategies were implemented and compared.
- Unit tests passed (16 tests).
- Initial chunk generation runs completed successfully.
- Final statistics and histograms were generated across 23 documents for both strategies.
- Ten spot checks were completed using seed 11.
- The `add_chunks` database migration was applied successfully.
- Structure chunking was selected as the initial strategy for RentRight, with a 400-token child chunk limit and parent chunks for additional context.
- Registration-question retrieval and further chunk-quality validation remain future verification tasks.
- Live-worker chunk generation remains to be verified.

**Final decision: Use structure chunking with a 400-token child chunk limit and parent chunks for additional legal context.**

<!-- chunks:start -->
| | fixed | structure |
|---|---|---|
| Documents | 23 | 23 |
| Chunks | 1,856 | 2,921 |
| Parents (bigger context) | 0 | 514 |
| Tokens in all chunks | 735,151 | 633,477 |
| Smallest | 65 | 1 |
| 10% are below | 397 | 18 |
| Median | 399 | 242 |
| 90% are below | 399 | 395 |
| Largest | 399 | 910 |
| Tiny (under 20 tokens) | 0 | 332 |
| Over the limit | 0 | 190 |
| Exact duplicates | 0 | 30 |
| Document with most chunks | PART I (43%) | PART I (29%) |
| of kind `list` | 0 | 69 |
| of kind `table` | 0 | 226 |
| of kind `text` | 1,856 | 2,626 |

Chunk limit: 400 tokens. Histogram (tokens: chunks):

```text
fixed
       0-49                                0
      50-99                                3
    100-199                                6
    200-299                                9
    300-399 ############################## 1838
    400-599                                0
    600-999                                0
      1000+                                0

structure
       0-49 ####################           715
      50-99 #########                      328
    100-199 #########                      309
    200-299 ########                       287
    300-399 ############################## 1068
    400-599 ######                         212
    600-999                                2
      1000+                                0
```
<!-- chunks:end -->
