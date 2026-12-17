import hashlib
import json
import math
import re
import time
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
INDEX_PATH = ROOT / "index" / "knowledge.json"
PAST_PATH = ROOT / "data" / "tickets" / "past_tickets.json"
MODULES_PATH = ROOT / "data" / "modules"
MODULES = ("finance", "inventory", "sales", "procurement", "hr_payroll")
TOKEN_RE = re.compile(r"[a-z0-9]+(?:[-_][a-z0-9]+)*")
CODE_RE = re.compile(
    r"\b(?=[A-Z0-9-]*\d)[A-Z]{2,8}(?:-[A-Z0-9]+){1,4}\b",
    re.IGNORECASE,
)
STOP_WORDS = {
    "a", "about", "after", "again", "all", "also", "an", "and", "any", "are",
    "as", "at", "be", "been", "before", "but", "by", "can", "cannot", "could",
    "day", "do", "does", "during", "for", "from", "get", "got", "has", "have",
    "help", "how", "i", "in", "into", "is", "it", "its", "just", "me", "more",
    "my", "need", "of", "on", "or", "our", "please", "pls", "same", "since",
    "so", "some", "still", "that", "the", "their", "them", "then", "there",
    "this", "to", "too", "up", "us", "was", "we", "were", "what", "when",
    "where", "which", "who", "will", "with", "would", "you", "your",
}

OUT_OF_SCOPE_PATTERNS = (
    r"\b(build|develop|add|create|implement|introduce|customi[sz]e|extend)\b.{0,60}\b(feature|screen|dashboard|coupon|report|functionality|capability|rewards? program(me)?|automation|workflow|integration|enhancement)\b",
    r"\b(train|training|workshop|course|teach)\b",
    r"\b(arrange|schedule|book|request|quote|need|want)\b.{0,45}\b(demo|demonstration|guided (system )?tour|system tour|walk[\s-]?through|orientation|seminar|onboarding session)\b",
    r"\b(quote|price|cost)\b.{0,35}\b(workshop|training|license|licence|renewal)\b",
    r"\b(license|licence|renewal)\b.{0,35}\b(price|cost|quote)\b",
    r"\b(vpn|scanner|keyboard|printer hardware|hardware)\b",
    r"\b(migrate|migration|old system|webshop integration|new connection)\b",
)

TECHNICAL_PATTERNS = (
    r"\b(duplicate|twice|doubled)\b.{0,35}\b(order|draft|record|days|row|entry)\b",
    r"\b(one|single)\s+(click|press|request)\b.{0,50}\b(two|twice|duplicate)\b",
    r"\b(submitt\w*|sav\w*|click\w*|request\w*)\b.{0,60}\b(once|one|single)\b.{0,60}\b(two|second|extra|additional|duplicate\w*)\b.{0,35}\b(order|draft|record|transaction|row|entry)\b",
    r"\b(once|one|single)\b.{0,60}\b(submitt\w*|sav\w*|click\w*|request\w*)\b.{0,60}\b(two|second|extra|additional|duplicate\w*)\b.{0,35}\b(order|draft|record|transaction|row|entry)\b",
)

UNCLEAR_PATTERNS = (
    (r"\bno (sample|example|file|screenshot|document number)\b|\bwithout (a |an )?(sample|example)\b|\b(don't|do not|dont) have (a |an )?(sample|example)\b",
     "a sample record or file and the exact error message"),
    (r"\b(file|spreadsheet|sample|example|screenshot|attachment)\b.{0,50}\b(unavailable|missing|not available|not attached|not provided|cannot attach|can't attach)\b|\b(unavailable|missing|not available|not attached|not provided|cannot attach|can't attach)\b.{0,50}\b(file|spreadsheet|sample|example|screenshot|attachment)\b",
     "the unavailable file or attachment"),
    (r"\b(don't|do not|dont) have (the )?(clock|attendance) file\b",
     "the clock or attendance file"),
    (r"\b(pay|payroll) status\b|\b(don't|do not|dont) have (the )?run statuses\b",
     "the payroll run and approval status"),
    (r"\b(don't|do not|dont) know which (customer )?(list|price list)\b",
     "the customer and agreed price list"),
    (r"\bnot sure\b|\bnot certain\b|\bunsure\b",
     "the affected record and the steps that reproduce the issue"),
    (r"\b(no|missing) (error|message|details)\b",
     "the exact error message and steps to reproduce"),
    (r"\b(still deciding|not decided|haven't decided)\b",
     "the confirmed request details, such as topic and number of participants"),
)

MODULE_CUES = {
    "finance": {"bank", "cash", "statement", "bill", "payment", "ledger", "cashbook", "receipt"},
    "inventory": {"stock", "shelf", "count", "item", "pallet", "batch", "serial", "valuation", "carton", "store", "box", "boxes"},
    "sales": {"order", "customer", "discount", "delivery", "coupon", "salesperson"},
    "procurement": {"supplier", "buyer", "purchase", "catalogue", "procurement", "surplus", "buying", "part", "parts", "product"},
    "hr_payroll": {"attendance", "leave", "payroll", "employee", "payslip", "salary", "timesheet"},
}

QUERY_SYNONYMS = {
    "product": {"item", "part", "catalogue"},
    "products": {"item", "part", "catalogue"},
    "number": {"code", "identifier"},
    "numbers": {"code", "identifier"},
    "file": {"upload", "import"},
    "files": {"upload", "import"},
    "boxes": {"carton", "pack"},
    "box": {"carton", "pack"},
    "slip": {"payslip"},
    "surplus": {"extra", "excess"},
}


def _tokenize(text: str) -> list[str]:
    return [
        token for token in TOKEN_RE.findall(text.lower())
        if len(token) > 1 and token not in STOP_WORDS
    ]


def _hash_sources(tickets_path: Path, modules_path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(tickets_path.read_bytes())
    for path in sorted(modules_path.glob("*.txt")):
        digest.update(path.name.encode("utf-8"))
        digest.update(path.read_bytes())
    return digest.hexdigest()


def _read_sources(tickets_path: Path, modules_path: Path) -> dict[str, Any]:
    tickets = json.loads(tickets_path.read_text(encoding="utf-8"))
    module_docs = []
    for path in sorted(modules_path.glob("*.txt")):
        module = path.stem
        if module not in MODULES:
            continue
        module_docs.append({
            "id": "MOD-" + module.upper(),
            "module": module,
            "text": path.read_text(encoding="utf-8"),
        })
    return {
        "version": 1,
        "source_hash": _hash_sources(tickets_path, modules_path),
        "tickets": tickets,
        "modules": module_docs,
    }


def build_index(tickets_path: Path = PAST_PATH) -> dict[str, Any]:
    return _read_sources(tickets_path, MODULES_PATH)


def load_index() -> dict[str, Any]:
    if INDEX_PATH.exists():
        saved = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
        if (
            saved.get("version") == 1
            and saved.get("source_hash") == _hash_sources(PAST_PATH, MODULES_PATH)
        ):
            return saved
    return build_index()


def _ticket_document(ticket: dict[str, Any]) -> str:
    parts = [
        ticket.get("subject", ""),
        ticket.get("description", ""),
        ticket.get("attachments_text") or "",
        " ".join(ticket.get("error_codes", [])),
        " ".join(ticket.get("config_keys", [])),
    ]
    return " ".join(str(part) for part in parts)


class KnowledgeBase:
    def __init__(self, index: dict[str, Any]):
        self.tickets = index["tickets"]
        self.modules = index["modules"]
        self.known_codes = {
            code.lower()
            for ticket in self.tickets
            for code in CODE_RE.findall(_ticket_document(ticket))
        }
        self.documents = []
        for ticket in self.tickets:
            self.documents.append({
                "kind": "ticket",
                "id": ticket["ticket_id"],
                "module": ticket.get("module"),
                "ticket": ticket,
                "text": _ticket_document(ticket),
            })
        for module in self.modules:
            self.documents.append({
                "kind": "module_note",
                "id": module["id"],
                "module": module["module"],
                "ticket": None,
                "text": module["text"],
            })
        self.tokens = [_tokenize(item["text"]) for item in self.documents]
        self.lengths = [len(tokens) for tokens in self.tokens]
        self.average_length = sum(self.lengths) / max(1, len(self.lengths))
        document_frequency: dict[str, int] = {}
        for tokens in self.tokens:
            for token in set(tokens):
                document_frequency[token] = document_frequency.get(token, 0) + 1
        count = len(self.documents)
        self.idf = {
            token: math.log(1 + (count - frequency + 0.5) / (frequency + 0.5))
            for token, frequency in document_frequency.items()
        }

    def search(self, ticket: dict[str, Any]) -> list[dict[str, Any]]:
        query = " ".join(str(ticket.get(field) or "") for field in (
            "subject", "description", "attachments_text"
        ))
        query_terms = set(_tokenize(query))
        for term in tuple(query_terms):
            query_terms.update(QUERY_SYNONYMS.get(term, ()))
        if not query_terms:
            return []
        query_codes = {code.lower() for code in CODE_RE.findall(query)}
        results = []
        for document, tokens, length in zip(self.documents, self.tokens, self.lengths):
            frequencies: dict[str, int] = {}
            for token in tokens:
                frequencies[token] = frequencies.get(token, 0) + 1
            score = 0.0
            for term in query_terms:
                frequency = frequencies.get(term, 0)
                if not frequency:
                    continue
                norm = frequency + 1.5 * (
                    1 - 0.75 + 0.75 * length / max(1, self.average_length)
                )
                score += self.idf.get(term, 0.0) * frequency * 2.5 / norm
            if query_codes and document["kind"] == "ticket":
                source_codes = {
                    code.lower() for code in CODE_RE.findall(document["text"])
                }
                score += 4.0 * len(query_codes & source_codes)
            if score > 0:
                results.append({**document, "score": score})
        return sorted(results, key=lambda item: (-item["score"], item["id"]))


def _is_out_of_scope(text: str) -> bool:
    return any(re.search(pattern, text, re.IGNORECASE | re.DOTALL) for pattern in OUT_OF_SCOPE_PATTERNS)


def _clarity(ticket: dict[str, Any]) -> dict[str, Any]:
    text = " ".join(str(ticket.get(field) or "") for field in (
        "subject", "description", "attachments_text"
    )).lower()
    missing = []
    for pattern, description in UNCLEAR_PATTERNS:
        if re.search(pattern, text):
            missing.append(description)
    if not missing:
        content_words = _tokenize(text)
        vague = re.search(
            r"\b(not working|not right|please check|pls check|need help|sort it|cant open)\b",
            text,
        )
        if len(content_words) < 5 or vague:
            missing.append("the affected record, exact error message, and steps to reproduce")
    missing = list(dict.fromkeys(missing))
    if not missing:
        return {
            "is_clear": True,
            "missing_information": [],
            "suggested_rewrite": None,
        }
    return {
        "is_clear": False,
        "missing_information": missing,
        "suggested_rewrite": (
            "Please describe the affected record, the steps that lead to the issue, "
            "the exact error message, and provide the missing information: "
            + "; ".join(missing)
            + "."
        ),
    }


def _module_for(
    ticket: dict[str, Any],
    hits: list[dict[str, Any]],
    allow_selected_module: bool = True,
) -> str:
    text = " ".join(str(ticket.get(field) or "") for field in (
        "subject", "description", "attachments_text"
    ))
    if not allow_selected_module and not any(
        set(_tokenize(text)) & cues for cues in MODULE_CUES.values()
    ):
        return "other"
    code_map = {
        "FIN": "finance",
        "INV": "inventory",
        "SAL": "sales",
        "PRC": "procurement",
        "HR": "hr_payroll",
    }
    for code in CODE_RE.findall(text.upper()):
        prefix = code.split("-", 1)[0]
        if prefix in code_map:
            return code_map[prefix]

    scores = {module: 0.0 for module in MODULES}
    for hit in hits[:6]:
        if hit["module"] in scores:
            multiplier = 0.7 if hit["kind"] == "ticket" else 1.0
            scores[hit["module"]] += hit["score"] * multiplier
    query_tokens = set(_tokenize(text))
    for candidate, cues in MODULE_CUES.items():
        scores[candidate] += 4.0 * len(query_tokens & cues)
    if (
        re.search(r"\border\b", text, re.IGNORECASE)
        and re.search(r"\b(browser|click|save|draft)\b", text, re.IGNORECASE)
        and not re.search(r"\b(supplier|buyer|purchase)\b", text, re.IGNORECASE)
    ):
        scores["sales"] += 5.0
    if re.search(r"\b(count|counting)\b", text, re.IGNORECASE) and re.search(
        r"\b(store|box|boxes|carton|shelf)\b", text, re.IGNORECASE
    ):
        scores["inventory"] += 5.0
    selected = ticket.get("module")
    if allow_selected_module and selected in scores:
        scores[selected] += 0.15
    module, score = max(scores.items(), key=lambda item: (item[1], item[0]))
    if score < 0.35:
        return "other"
    return module


def _is_technical(text: str, hits: list[dict[str, Any]]) -> bool:
    query_codes = {code.lower() for code in CODE_RE.findall(text)}
    for hit in hits:
        if (
            hit["kind"] == "ticket"
            and hit["ticket"].get("resolved_by_role") == "developer"
            and query_codes
            and query_codes.intersection(CODE_RE.findall(_ticket_document(hit["ticket"]).lower()))
        ):
            return True
    if any(re.search(pattern, text, re.IGNORECASE | re.DOTALL) for pattern in TECHNICAL_PATTERNS):
        return True
    return bool(re.search(
        r"\b(server|database|service|worker|deadlock|lock|timeout|stack trace)\b",
        text,
        re.IGNORECASE,
    ))


def _citations(hits: list[dict[str, Any]], module: str) -> tuple[list[dict[str, Any]], list[str]]:
    ticket_hits = [hit for hit in hits if hit["kind"] == "ticket"]
    module_hits = [hit for hit in hits if hit["kind"] == "module_note"]
    threshold = max(0.65, (ticket_hits[0]["score"] * 0.24) if ticket_hits else 0.65)
    chosen_tickets = [hit for hit in ticket_hits if hit["score"] >= threshold][:3]
    chosen_modules = [
        hit for hit in module_hits
        if hit["module"] == module and hit["score"] >= 0.25
    ][:1]
    cited = []
    for hit in chosen_tickets + chosen_modules:
        cited.append({
            "source_type": hit["kind"],
            "id": hit["id"],
            "relevance": round(min(1.0, hit["score"] / max(1.0, hits[0]["score"])), 4),
            "quote": None,
        })
    similar_ids = [hit["id"] for hit in chosen_tickets]
    return cited, similar_ids


def _fallback_prediction(ticket_id: str, reason: str) -> dict[str, Any]:
    return {
        "ticket_id": ticket_id,
        "solvable_by_ai": {
            "value": False,
            "confidence": 0.0,
            "reason": "The ticket could not be analysed safely and needs human review.",
        },
        "clarity": {
            "is_clear": False,
            "missing_information": ["ticket details for review"],
            "suggested_rewrite": "Please provide the ticket details and exact error for human review.",
        },
        "classification": {"module": "other"},
        "requires_technical_team": False,
        "visibility": "manual",
        "solution": None,
        "technical_solution": None,
        "citations": [],
        "similar_ticket_ids": [],
        "confidence": 0.0,
        "telemetry": {
            "latency_ms": 0.0,
            "input_tokens": 0,
            "output_tokens": 0,
            "cost_usd": 0.0,
            "model": "local-rules",
        },
        "debug": {"failure": reason[:200]},
    }


def predict_one(ticket: dict[str, Any], knowledge: KnowledgeBase) -> dict[str, Any]:
    started = time.perf_counter()
    ticket_id = str(ticket.get("ticket_id") or "UNKNOWN")
    text = " ".join(str(ticket.get(field) or "") for field in (
        "subject", "description", "attachments_text"
    ))
    hits = knowledge.search(ticket)
    clarity = _clarity(ticket)
    out_of_scope = _is_out_of_scope(text)
    solvable = not out_of_scope
    module = _module_for(ticket, hits, allow_selected_module=solvable)
    technical = solvable and _is_technical(text, hits)
    query_codes = {code.lower() for code in CODE_RE.findall(text)}
    has_unmatched_code = bool(query_codes - knowledge.known_codes)
    citations, similar_ids = (
        _citations(hits, module) if solvable and not has_unmatched_code else ([], [])
    )
    ticket_hits = [hit for hit in hits if hit["kind"] == "ticket"]
    relevant = ticket_hits[0] if ticket_hits and not has_unmatched_code else None
    best_score = relevant["score"] if relevant else 0.0
    confidence = min(0.96, 0.22 + 0.68 * best_score / (best_score + 3.0))
    if not clarity["is_clear"]:
        confidence *= 0.78
    if not citations:
        confidence = min(confidence, 0.42)
    confidence = round(confidence, 4)

    if not solvable:
        reason = "This is a non-support request and should be handled by the appropriate business team."
        solution = None
        technical_solution = None
        visibility = "manual"
        technical = False
    elif technical:
        reason = "This appears to require technical investigation rather than a client-side setting change."
        solution = {
            "summary": "A technical review is required; the technical team will confirm the repair and safe next steps.",
            "steps": ["Please wait for the technical team to confirm when normal processing can resume."],
            "audience": "client",
        }
        source = next((
            hit for hit in ticket_hits
            if hit["ticket"].get("resolved_by_role") == "developer"
        ), None)
        if source:
            source_ticket = source["ticket"]
            root_cause = source_ticket.get("root_cause") or (
                "A technical cause similar to a historical issue needs developer confirmation."
            )
            fix_steps = source_ticket.get("resolution_steps") or [
                source_ticket.get("solution", "Investigate the matching technical issue.")
            ]
            technical_solution = {
                "root_cause_hypothesis": root_cause,
                "fix_steps": list(fix_steps),
                "affected_components": [],
            }
        else:
            technical_solution = {
                "root_cause_hypothesis": "The available evidence suggests a technical fault; confirm the root cause before changing the system.",
                "fix_steps": ["Inspect the relevant logs and system state, then test a repair in a controlled manner."],
                "affected_components": [],
            }
        visibility = "technical_restricted"
    else:
        reason = (
            "This is an ERP support issue that can be triaged using the available knowledge."
        )
        technical_solution = None
        visibility = "direct"
        if relevant and relevant["ticket"].get("resolved_by_role") != "developer":
            source_ticket = relevant["ticket"]
            solution = {
                "summary": source_ticket.get("solution", ""),
                "steps": source_ticket.get("resolution_steps") or [],
                "audience": "client",
            }
        else:
            solution = {
                "summary": "No sufficiently similar documented fix was found; support should confirm the issue before recommending a change.",
                "steps": [
                    "Provide the exact error message and the affected record.",
                    "Ask support to verify the relevant transaction and module workflow.",
                ],
                "audience": "client",
            }

    if not clarity["is_clear"] and solution is not None:
        solution["steps"] = [
            "Please provide: " + "; ".join(clarity["missing_information"]) + "."
        ] + solution["steps"][:1]
    elapsed_ms = (time.perf_counter() - started) * 1000
    return {
        "ticket_id": ticket_id,
        "solvable_by_ai": {
            "value": solvable,
            "confidence": round(min(0.99, confidence + (0.08 if solvable else 0.0)), 4),
            "reason": reason,
        },
        "clarity": clarity,
        "classification": {"module": module},
        "requires_technical_team": technical,
        "visibility": visibility,
        "solution": solution,
        "technical_solution": technical_solution,
        "citations": citations,
        "similar_ticket_ids": similar_ids,
        "confidence": confidence,
        "telemetry": {
            "latency_ms": round(elapsed_ms, 3),
            "input_tokens": 0,
            "output_tokens": 0,
            "cost_usd": 0.0,
            "model": "local-rules-bm25",
        },
    }


def viewer_output(
    prediction: dict[str, Any],
    role: str,
    user: str | None = None,
    assigned_to: str | None = None,
) -> dict[str, Any]:
    allowed = {
        "ticket_id", "solvable_by_ai", "clarity", "classification",
        "requires_technical_team", "visibility", "solution", "citations",
        "similar_ticket_ids", "confidence", "telemetry",
    }
    result = {key: prediction[key] for key in allowed if key in prediction}
    if (
        role == "developer"
        and user
        and assigned_to
        and user == assigned_to
        and prediction.get("requires_technical_team")
        and prediction.get("technical_solution") is not None
    ):
        result["technical_solution"] = prediction["technical_solution"]
    return result


def evaluate(gold_items: list[dict[str, Any]], knowledge: KnowledgeBase) -> dict[str, Any]:
    predictions = [predict_one(item["input"], knowledge) for item in gold_items]
    count = len(gold_items)
    if count == 0:
        raise ValueError("The evaluation dataset contains no tickets.")

    def f1(gold_positive: list[bool], predicted_positive: list[bool]) -> float:
        true_positive = sum(g and p for g, p in zip(gold_positive, predicted_positive))
        false_positive = sum((not g) and p for g, p in zip(gold_positive, predicted_positive))
        false_negative = sum(g and (not p) for g, p in zip(gold_positive, predicted_positive))
        denominator = 2 * true_positive + false_positive + false_negative
        return 1.0 if denominator == 0 else 2 * true_positive / denominator

    solvability = sum(
        prediction["solvable_by_ai"]["value"] == item["gold"]["solvable_by_ai"]
        for item, prediction in zip(gold_items, predictions)
    ) / count
    clarity = f1(
        [not item["gold"]["is_clear"] for item in gold_items],
        [not prediction["clarity"]["is_clear"] for prediction in predictions],
    )
    technical = f1(
        [item["gold"]["requires_technical_team"] for item in gold_items],
        [prediction["requires_technical_team"] for prediction in predictions],
    )
    citation_items = [
        (item, prediction)
        for item, prediction in zip(gold_items, predictions)
        if item["gold"]["relevant_source_ids"]
    ]
    citation_rate = (
        sum(
            bool(
                {citation["id"] for citation in prediction["citations"]}
                & set(item["gold"]["relevant_source_ids"])
            )
            for item, prediction in citation_items
        ) / len(citation_items)
        if citation_items else 0.0
    )
    avg_cost = sum(p["telemetry"]["cost_usd"] for p in predictions) / count
    return {
        "schema_version": "1.0",
        "candidate_name": "candidate",
        "dataset": "practice_tickets.json",
        "n_tickets": count,
        "metrics": {
            "solvability_accuracy": round(solvability, 4),
            "clarity_f1": round(clarity, 4),
            "technical_routing_f1": round(technical, 4),
            "citation_hit_rate": round(citation_rate, 4),
            "avg_cost_usd_per_ticket": round(avg_cost, 4),
        },
    }
