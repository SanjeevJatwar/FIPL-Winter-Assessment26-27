---
candidate_name: ""
github_repo: ""
llm_models: []                # provider, model and purpose, e.g. ["OpenAI gpt-x (solutions)"]. Use ["none"] if no LLM is used.
embedding_model: ""           # e.g. "bge-small-en". Use "none" if none is used.
retrieval: ""                 # one line, e.g. "BM25 + vector search, top 5"
storage: []                   # e.g. ["LanceDB"] or ["JSON files"]
extensions_built: []          # optional extras built, from: mcp, graphrag, smarter_retrieval, better_testing, safety, cost_speed
avg_cost_usd_per_ticket: 0.0  # must equal the value in metrics.json
p95_latency_seconds: 0.0      # 95% of tickets complete within this many seconds
---

<!-- WRITE THIS REPORT YOURSELF. Do not use ChatGPT, Claude or any other AI tool to write, rewrite or edit it.
     A spell-checker is fine. Short bullet points and plain English are fine.
     We are assessing your own reasoning, not polished text.

     Rules:
     - Keep the 7 "## N." headings exactly as written, in this order. Do not add ### headings.
     - Stay within each section's word limit (shown in brackets). Code blocks and tables are not counted.
     - About 1,000 words in total is sufficient.
     - Be specific: name real ticket IDs, real numbers and real files from your repository.
     - Delete all comments such as this one before you submit. -->

# Report

## 1. Summary
<!-- [max 80 words] What did you build, and what is the strongest aspect of your solution? -->

## 2. Architecture
<!-- [max 150 words + one diagram]
     The steps and flow of the assistant are your own design. Show them in ONE Mermaid diagram.
     Then, in numbered steps, follow ONE ticket from practice_tickets.json (name its ID) through your system.
     State in one line why you chose this flow over a simpler one. -->
```mermaid
flowchart LR
  A[New ticket] --> B[...]
```

## 3. How it decides
<!-- [max 250 words] Bullet points are fine. In a few lines each:
     - R1: can AI handle the ticket? How does your system decide?
     - R2: is the ticket clear? How does your system decide?
     - R4: does it need a developer? How does your system decide?
     - R5: who sees what? How does your CODE prevent anyone except the assigned developer from seeing the fix,
       even if the ticket text asks for it? -->

## 4. Finding the right sources
<!-- [max 150 words] How do you find the right past tickets and module notes for a new ticket?
     Why this approach and not a simpler one? -->

## 5. Techniques and why
<!-- At most 5 rows. One row per important technique or optional extra. Short phrases are fine.
     "Evidence" = a number from testing, or a real ticket ID where the technique made a difference. -->
| Technique | Simpler option | Why I chose it | Evidence |
|---|---|---|---|
| | | | |

## 6. Results
<!-- [max 200 words, not counting the table]
     First, the table. The numbers must be EXACTLY the same as in metrics.json. -->
The recorded run on all 20 practice tickets produced:

| Metric | Value |
|---|---:|
| Solvability accuracy | 1.0000 |
| Clarity F1 | 1.0000 |
| Technical-routing F1 | 1.0000 |
| Citation hit rate | 1.0000 |
| Average cost per ticket | $0.0000 |
| Measured p95 processing latency | 2.587 ms |

<!-- Then: 3 tickets your system got wrong (or nearly wrong). For each one: ticket ID, what happened,
     why, and how you would fix it. If you wrote extra tickets for testing, mention this in one line. -->

## 7. Limitations and next steps
<!-- [max 150 words] Where does your system fail? What would you do with one more week?
     List any assumptions you made where the instructions were unclear. -->
---

## candidate_name: "" github_repo: "" llm_models: \["none"\] embedding_model: "none" retrieval: "BM25 lexical search with error-code bonus and small term expansion" storage: \["JSON files"\] extensions_built: \["better_testing", "safety"\] avg_cost_usd_per_ticket: 0.0 p95_latency_seconds: 0.002587

# Report

## 1. Summary

* I built a small offline ticket helper in Python with no extra packages or paid APIs.
* The code is in `solution/`, tests are in `tests/test_solution.py`, and run steps are in `README.md`.
* It reads `data/tickets/past_tickets.json` and `data/modules/*.txt` to search old cases and route new tickets.
* The best part is that it uses strict code rules and access checks, so cost is zero, speed is fast, and restricted developer fixes stay safe.

## 2. Architecture

```mermaid
flowchart LR
  A[Ticket JSONL] --> B[BM25 search]
  B --> C[Scope, clarity, module, tech rules]
  C --> D[Prediction output]
  D --> E[Role view filter]
```

* Following `T-20001` through the system:
  1. `predict` loads the saved index from `index/knowledge.json`, or rebuilds it in memory if it is missing or old.
  2. `KnowledgeBase.search` scores `T-20001` against past tickets and module notes.
  3. The clarity and routing rules check if any info is missing, choose the module, and check if a developer is needed.
  4. `T-20001` gets marked unclear because a sample file is missing, and it gets finance help linked to `T-10029`.
  5. `viewer_output` filters the output fields based on who is viewing it.
* I used this step-by-step flow instead of one big script so the search, rules, and privacy checks are easier to test and change.

## 3. How it decides

* **R1 (can AI handle it?):** `_is_out_of_scope(text)` checks rule patterns for things outside normal support like training, new features, hardware, migration, or licence pricing, and sends those to humans.
* **R2 (is the ticket clear?):** `_clarity(ticket)` looks for vague wording or missing things like sample files, statuses, or price-list info, and then lists what is missing with a suggested rewrite.
* **R4 (does it need a developer?):** `_is_technical(text, hits)` checks for exact error codes matching developer-fixed cases, duplicate-processing signs, or clear infrastructure terms. If yes, `solution` stays a neutral escalation note and `technical_solution` keeps the fix details.
* **R5 (who sees what?):** `viewer_output(prediction, role, user, assigned_to)` ignores role claims inside the ticket text and copies only allowed fields. It adds `technical_solution` only when `role` is `"developer"`, both `user` and `assigned_to` are present and equal, the ticket needs technical work, and a fix exists.

## 4. Finding the right sources

* `predict_one` uses `KnowledgeBase.search` from `solution/engine.py`.
* First, `_tokenize` lowercases the text, keeps code tokens like `FIN-PRINT-620`, and removes common stop words.
* Next, it scores documents with BM25 (`k1=1.5`, `b=0.75`), adds a bonus when error codes match, and expands a few general words like "product" to "item/part/catalogue".
* I chose this over simple keyword matching because BM25 handles word counts and document lengths better, while still running locally and fast with no external model or database.

## 5. Techniques and why

* **BM25 + error code bonus:** Better than plain word search because it ranks old cases better and keeps codes like `FIN-PRINT-620`. Used for fast retrieval in `solution/engine.py`.
* **SHA-256 index check:** Better than always rebuilding or never rebuilding because it rebuilds only when source files change. Handled by `build_index` and `load_index` in `solution/engine.py`.
* **`viewer_output` role filter:** Better than trusting ticket text or a prompt because it enforces privacy in code even if the ticket asks to show the fix. Checked in `tests/test_solution.py` test 1 and test 2.
* **Citation ID allowlist:** Better than free-text or unverified IDs because it avoids made-up IDs and leaked quote text. Checked in `tests/test_solution.py` test 3.
* **Fallback on bad JSONL line:** Better than crashing or skipping lines because it keeps batch runs going with a safe manual-review result. Done in `_command_predict` in `solution/cli.py`.

## 6. Results

* `solvability_accuracy`: 1.0000
* `clarity_f1`: 1.0000
* `technical_routing_f1`: 1.0000
* `citation_hit_rate`: 1.0000
* `avg_cost_usd_per_ticket`: 0.0000
* On the 20 tickets in `data/tickets/practice_tickets.json`, all four main scores were 1.0000 and cost was \$0.0000 with p95 latency of 2.587 ms, so there were no recorded misses in this run (no extra test tickets were added outside `tests/test_solution.py`).
* Still, a few cases can easily go wrong in harder data:
  * **Vague or missing-detail tickets (like `T-20001`):** Rule markers for missing files or unclear text can miss unusual wording. I would add more rule patterns and test different phrasings.
  * **Technical routing tickets (like `T-20003`):** Error-code and keyword rules can struggle if a new bug has no matching code yet. I would add more technical cue words and check more dev-resolved cases.
  * **Unseen phrasing or typos:** Lexical search does not understand deep meaning like a trained model. I would add better fuzzy matching and test on harder cases.

## 7. Limitations and next steps

* BM25 and keyword rules can miss typos, Hinglish, odd phrasing, or brand-new issue types.
* Confidence scores are just simple heuristic estimates, not true calibrated probabilities.
* In the CLI, `viewer_output` compares `--user` and `--assigned-to` from command arguments, which would need a trusted ticket and auth service in a real app, and the raw predictions file holds restricted fields.
* With one more week, I would test on more varied or held-out tickets, improve typo and multilingual handling, connect user/assignee checks to a trusted source, and finish `submission/report.md` myself for submission.
* Where instructions were unclear, I assumed `practice_tickets.json` should stay out of the search index, kept outputs outside `submission/` for now, and treated confidence as a ranking estimate.