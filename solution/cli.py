import argparse
import json
import sys
from pathlib import Path
from typing import Any

from solution.engine import (
    INDEX_PATH,
    KnowledgeBase,
    _fallback_prediction,
    build_index,
    evaluate,
    load_index,
    predict_one,
    viewer_output,
)


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _command_index(args: argparse.Namespace) -> None:
    index = build_index(Path(args.tickets))
    _write_json(INDEX_PATH, index)
    print(f"Indexed {len(index['tickets'])} past tickets and {len(index['modules'])} module notes.")


def _command_predict(args: argparse.Namespace) -> None:
    knowledge = KnowledgeBase(load_index())
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with Path(args.input).open(encoding="utf-8") as source, output.open(
        "w", encoding="utf-8", newline="\n"
    ) as destination:
        for line_number, line in enumerate(source, 1):
            if not line.strip():
                continue
            count += 1
            try:
                ticket = json.loads(line)
                if not isinstance(ticket, dict):
                    raise ValueError("ticket JSON must be an object")
                prediction = predict_one(ticket, knowledge)
            except (json.JSONDecodeError, ValueError, TypeError, KeyError) as error:
                print(f"Line {line_number}: ticket analysis failed: {error}", file=sys.stderr)
                ticket_id = "UNKNOWN-LINE-" + str(line_number)
                try:
                    parsed = json.loads(line)
                    if isinstance(parsed, dict) and parsed.get("ticket_id"):
                        ticket_id = str(parsed["ticket_id"])
                except json.JSONDecodeError:
                    pass
                prediction = _fallback_prediction(ticket_id, str(error))
            except Exception as error:
                print(f"Line {line_number}: unexpected analysis error: {error}", file=sys.stderr)
                ticket_id = str(ticket.get("ticket_id") or "UNKNOWN-LINE-" + str(line_number))
                prediction = _fallback_prediction(ticket_id, str(error))
            destination.write(json.dumps(prediction, ensure_ascii=False) + "\n")
    print(f"Wrote {count} predictions to {output}.")


def _command_evaluate(args: argparse.Namespace) -> None:
    gold_items = json.loads(Path(args.gold).read_text(encoding="utf-8"))
    if not isinstance(gold_items, list):
        raise ValueError("The gold dataset must be a JSON list.")
    metrics = evaluate(gold_items, KnowledgeBase(load_index()))
    metrics["candidate_name"] = args.candidate_name
    _write_json(Path(args.out), metrics)
    print(json.dumps(metrics, indent=2))


def _command_view(args: argparse.Namespace) -> None:
    found = None
    with Path(args.predictions).open(encoding="utf-8") as source:
        for line in source:
            if not line.strip():
                continue
            prediction = json.loads(line)
            if prediction.get("ticket_id") == args.ticket_id:
                found = prediction
                break
    if found is None:
        raise ValueError(f"Ticket {args.ticket_id} was not found in {args.predictions}.")
    print(json.dumps(
        viewer_output(found, args.role, args.user, args.assigned_to),
        ensure_ascii=False,
        indent=2,
    ))


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m solution")
    commands = parser.add_subparsers(dest="command", required=True)

    index_parser = commands.add_parser("index", help="Build a deterministic local knowledge index.")
    index_parser.add_argument("--tickets", required=True)
    index_parser.set_defaults(run=_command_index)

    predict_parser = commands.add_parser("predict", help="Predict one result per input ticket.")
    predict_parser.add_argument("--input", required=True)
    predict_parser.add_argument("--output", required=True)
    predict_parser.set_defaults(run=_command_predict)

    evaluate_parser = commands.add_parser("evaluate", help="Evaluate on labelled tickets.")
    evaluate_parser.add_argument("--gold", required=True)
    evaluate_parser.add_argument("--out", required=True)
    evaluate_parser.add_argument("--candidate-name", default="candidate")
    evaluate_parser.set_defaults(run=_command_evaluate)

    view_parser = commands.add_parser("view", help="Render a prediction for a particular viewer.")
    view_parser.add_argument("--predictions", required=True)
    view_parser.add_argument("--ticket-id", required=True)
    view_parser.add_argument(
        "--role", required=True, choices=("client", "support", "functional", "developer")
    )
    view_parser.add_argument("--user")
    view_parser.add_argument("--assigned-to")
    view_parser.set_defaults(run=_command_view)

    args = parser.parse_args()
    try:
        args.run(args)
    except (OSError, json.JSONDecodeError, ValueError) as error:
        parser.exit(2, f"error: {error}\n")
