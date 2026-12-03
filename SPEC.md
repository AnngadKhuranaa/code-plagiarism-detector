# Doppel — Code Plagiarism Detector for Programming Assignments

## 1. One-liner
Faculty upload a zip of student submissions; Doppel finds copied code even when variables are renamed, functions reordered or logic rewritten, explains every match side by side, and groups students into copy clusters.

## 2. Problem
- Faculty cannot manually compare 100–300 lab submissions (that's up to ~45,000 pairs).
- Students defeat simple text diff by renaming variables, reformatting, reordering functions, adding dead code, or swapping `for` for `while`.
- Starter/template code given by the instructor causes false positives in naive tools.
- Student code is private; sending it to third-party APIs is not acceptable.

## 3. Scope

### In scope (v1)
- Instructor accounts; Course → Assignment → Batch (one zip upload)
- Languages: C++ and Python (Java in a later prompt)
- Three detectors: normalized-token winnowing, AST structure similarity, code embeddings
- Candidate generation so we never compare all n² pairs
- Score fusion with per-detector breakdown and plain-language "why flagged"
- Starter-code exclusion
- Matched-region mapping (which lines in A match which lines in B)
- Copy clusters (who copied with whom)
- Reviewer workflow: mark pair Confirmed / Cleared with a note
- Export: CSV of pairs + printable pair report
- Evaluation benchmark: synthetic obfuscation suite (+ public dataset if available) with precision/recall per detector
- All processing local to our servers; no external AI APIs

### Out of scope (later)
- Java (Prompt 12), cross-semester history (compare against previous years' batches, Prompt 12)
- LMS integrations, AI-generated-code detection, student-facing accounts

## 4. Tech stack
| Layer | Choice |
|---|---|
| Backend | Python 3.12 + FastAPI, SQLAlchemy 2 + Alembic, pydantic settings |
| Parsing | tree-sitter (tree-sitter-cpp, tree-sitter-python) |
| Detectors | Winnowing (k-gram hashing, window w) on normalized tokens; AST subtree hashing; embeddings with `microsoft/unixcoder-base` (CPU) via transformers |
| Vector search | PostgreSQL 16 + pgvector (HNSW index) |
| Jobs | Celery + Redis (progress reported per stage) |
| Storage | Local disk in dev, Azure Blob Storage in prod (uploads) |
| Clustering | networkx (connected components / Louvain on flagged-pair graph) |
| Frontend | Next.js (App Router) + TypeScript + Tailwind; Monaco Editor for code view; Recharts; react-force-graph (or vis-network) for clusters |
| Tests | pytest |
| Dev | docker-compose: postgres (pgvector image), redis |
| Deploy | Vercel (web); Azure Container Apps (api + worker, one image, two commands); Neon Postgres with pgvector; Upstash Redis; Azure Blob; GitHub Actions |

## 5. Repo structure
```
doppel/
  backend/
    app/            # FastAPI app: routes, auth, schemas
    core/           # config, db, storage
    detection/      # tokenize/normalize, winnowing, ast_sim, embeddings, fusion, regions, clusters
    jobs/           # Celery app + pipeline tasks
    eval/           # obfuscator, benchmark runner
    tests/
    alembic/
  web/              # Next.js
  infra/            # docker-compose.yml
  samples/          # small demo zips (C++ and Python) + starter code
  SPEC.md
  CLAUDE.md
```

## 6. Data model
- **User**: id, name, email, password_hash, role (INSTRUCTOR | ADMIN), created_at
- **Course**: id, owner_id, name, code, term
- **Assignment**: id, course_id, title, language (CPP | PYTHON | JAVA), starter_code (text, nullable), thresholds (jsonb, nullable override)
- **Batch**: id, assignment_id, upload_path, status (QUEUED | EXTRACTING | PARSING | FINGERPRINTING | EMBEDDING | COMPARING | CLUSTERING | DONE | FAILED), progress (0–100), stage_message, error, created_at, finished_at
- **Submission**: id, batch_id, student_key (from folder/file name), file_count, loc, parse_ok (bool), parse_errors (text), content_hash
- **SubmissionFile**: id, submission_id, path, content (text), lang
- **Fingerprint**: hash (bigint), submission_id, file_id, start_line, end_line — index on (batch_id, hash)
- **SubmissionEmbedding**: submission_id, vector vector(768) — HNSW index
- **AstProfile**: submission_id, subtree_hashes (jsonb multiset)
- **PairResult**: id, batch_id, sub_a, sub_b (a<b), winnow_score, ast_score, embed_score, final_score, flagged (bool), matched_regions (jsonb: list of {file_a, lines_a, file_b, lines_b, detector}), explanation (text), review_status (UNREVIEWED | CONFIRMED | CLEARED), review_note, reviewed_by
- **Cluster**: id, batch_id, member_ids (array), max_score

## 7. Detection pipeline (per batch, Celery, progress updated per stage)
1. **Extract**: safe unzip (reject path traversal, symlinks, zip bombs via size/file-count limits), detect one submission per top-level folder or per file, keep only source files for the assignment language, record skipped files.
2. **Parse & normalize** (tree-sitter): produce token stream with identifiers → `ID`, literals → `LIT`/`STR`, comments and whitespace removed; keep line numbers for each token. Record parse errors but continue.
3. **Starter-code exclusion**: fingerprint the starter code the same way; drop matching fingerprints from every submission.
4. **Winnowing**: k-grams over normalized tokens (k from config, e.g. 12), rolling hash, window w (e.g. 8), keep minimum per window with positions → Fingerprint rows.
5. **AST profile**: for each subtree above a minimum size, compute a structural hash (node types only, identifiers/literals abstracted); store the multiset.
6. **Embedding**: chunk normalized code (functions or fixed windows), embed with UniXcoder on CPU, mean-pool to one vector per submission (+ per-function vectors optional).
7. **Candidate generation** (avoid n²):
   - inverted index: pairs sharing ≥ M fingerprints (SQL group-by on hash)
   - pgvector: top-K nearest neighbours per submission
   - candidates = union; report how many pairs were skipped vs n²
8. **Score each candidate pair**:
   - winnow_score = shared fingerprints / min(fingerprints of A, B)
   - ast_score = weighted Jaccard of subtree-hash multisets
   - embed_score = cosine similarity
   - final_score = calibrated fusion (logistic regression or weighted max, weights from the benchmark, stored in config)
   - flagged if final_score ≥ threshold (assignment override allowed)
9. **Matched regions**: map shared fingerprints back to line ranges, merge adjacent ranges into blocks; for AST matches, map matching subtrees to line ranges.
10. **Explanation**: plain-language summary, e.g. "84% of A's token fingerprints appear in B after renaming; 3 functions share identical structure; overall semantic similarity 0.93."
11. **Clusters**: graph of flagged pairs → connected components (Louvain if large); store clusters.
12. Mark batch DONE; notify the UI.

## 8. Evaluation (benchmark)
- **Synthetic obfuscator** (`eval/obfuscate.py`): from an original solution generate labelled variants by level: L1 whitespace/comments, L2 rename identifiers, L3 reorder functions/statements where safe, L4 insert dead code, L5 swap loop/conditional forms, L6 partial rewrite. Plus unrelated solutions of the same assignment as negatives.
- **Public dataset**: check availability of IR-Plag (Java) / ConPlag style datasets; use if licence allows.
- **Report**: precision, recall, PR-AUC for each detector and for the fusion, broken down by obfuscation level; chosen weights and threshold; runtime per 100 submissions.
- The benchmark result is shown on an Evaluation page in the app.

## 9. API (prefix /api)
- Auth: POST /auth/register, /auth/login, /auth/logout, GET /auth/me
- Courses: GET/POST /courses, GET /courses/{id}
- Assignments: POST /courses/{id}/assignments, GET/PATCH /assignments/{id} (starter code, thresholds)
- Batches: POST /assignments/{id}/batches (multipart zip), GET /batches/{id}, GET /batches/{id}/events (SSE progress), DELETE /batches/{id} (deletes code + results)
- Results: GET /batches/{id}/pairs?flagged=&min_score=&sort=, GET /pairs/{id} (both files + regions + scores + explanation), PATCH /pairs/{id}/review, GET /batches/{id}/clusters, GET /batches/{id}/students/{key}, GET /batches/{id}/export.csv, GET /batches/{id}/stats (score histogram, counts, pairs skipped)
- Eval: GET /eval/latest

## 10. Screens
1. **Login / register**
2. **Courses & assignments**: list, create course, create assignment (language, starter code paste/upload, threshold)
3. **New batch**: drag-and-drop zip, expected folder structure hint, upload progress
4. **Batch progress**: live stage stepper (Extract → Parse → Fingerprint → Embed → Compare → Cluster) with percent and messages (SSE)
5. **Results overview**: summary cards (submissions, pairs checked vs n², flagged pairs, clusters), score histogram, top suspicious pairs table (sortable, filters), cluster graph
6. **Pair compare**: Monaco side-by-side, matched blocks highlighted in yellow with linked scrolling (click a block on the left, jump to its match on the right), per-detector score bars, explanation text, review buttons + note
7. **Student view**: all pairs involving one student
8. **Evaluation**: benchmark charts by obfuscation level
9. **Printable pair report**: clean print layout (course, assignment, students, scores, matched blocks)

## 11. Design direction: "forensic report"
- Light UI: paper white (#FBFAF7), ink text (#1B1F24), muted grey (#6B7280), thin rules (#E5E2DC).
- One signal colour: highlighter yellow (#FFE066 at ~45% opacity) for matched code; deeper amber (#D97706) for flagged scores; green (#15803D) for Cleared; red (#B91C1C) for Confirmed.
- Code view in Monaco with a calm theme; highlighted blocks look like a highlighter pen.
- Fonts: Inter for UI, JetBrains Mono for code and numbers.
- Original logo: two overlapping brackets `{ }` forming a lens. Generic, no third-party marks.
- Never colour-only: scores and statuses always also shown as text.

## 12. Non-functional
- Student code privacy: no external API calls; batches deletable; uploads stored privately; note retention in README.
- Upload limits: max zip size, max files, max file size (config).
- Pipeline is idempotent per batch (re-running replaces results).
- Seed: 1 instructor, 1 course, 2 assignments (C++, Python) with starter code, and the sample zips in `samples/` containing planted plagiarism at several obfuscation levels.
- Tests: normalizer, winnowing, AST hashing, candidate generation, fusion, region merging, zip safety.

## 13. Interview talking points
Why text diff fails; normalisation; winnowing guarantees (any shared substring ≥ w+k−1 tokens is detected); AST subtree hashing vs tree edit distance; embeddings for semantic rewrites; n² → candidate generation with inverted index + ANN; fusion calibrated on a labelled benchmark; starter-code exclusion; false positives on short or textbook solutions; privacy by design.