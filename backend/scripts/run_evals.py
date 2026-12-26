"""Twiggy Genie official-intent integration evaluator.

No direct database writes: each case gets a fresh test bearer token and
runs through /api/chat, with authoritative cart/order reads over HTTP.
See --help. Semantic outcomes are reviewed explicitly, not guessed.
"""
import argparse
import csv
import json
import math
import statistics
import time
from pathlib import Path

import httpx

DEFAULT_MODEL = "gemini-3.5-flash-lite"
PRICING_SOURCE = "https://aistudio.google.com/docs/pricing#gemini-3.5-flash-lite"


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def redact(value):
    """Avoid writing bearer tokens or checkout secrets into reports."""
    if isinstance(value, dict):
        return {
            key: ("[redacted]" if key.lower() in {
                "token", "access_token", "authorization", "confirmation_id",
                "api_key", "password",
            } else redact(item))
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [redact(item) for item in value]
    return value


def request_json(client, method, path, **kwargs):
    response = client.request(method, path, **kwargs)
    response.raise_for_status()
    return response.json()


def chat(client, headers, message, row):
    """Collect the same SSE events as the existing test_genie.py."""
    turn = {"prompt": message, "events": [], "answer": "",
            "metrics": None, "errors": [], "complete": False}
    row["turns"].append(turn)
    chunks = []
    with client.stream("POST", "/api/chat", headers=headers,
                       json={"message": message}) as response:
        response.raise_for_status()
        for line in response.iter_lines():
            if not line.startswith("data:"):
                continue
            event = json.loads(line[5:].strip())
            turn["events"].append(redact(event))
            kind = event.get("type")
            if kind == "text_delta":
                chunks.append(event.get("text", ""))
            elif kind == "message":
                turn["answer"] = event.get("text", "")
            elif kind == "done":
                turn["metrics"] = event.get("metrics")
                turn["complete"] = True
            elif kind == "error":
                turn["errors"].append(event.get("message", "Agent error"))
    if not turn["answer"]:
        turn["answer"] = "".join(chunks)
    if not turn["complete"]:
        turn["errors"].append("No done event received")
    if not turn["answer"]:
        turn["errors"].append("No assistant response received")
    row["errors"].extend(turn["errors"])
    return turn


def add_unique(values, value):
    if value not in values:
        values.append(value)


def inspect_cart(cart, row, dishes, restaurants, label):
    """Check authoritative dish metadata, not the model's claims."""
    if not isinstance(cart, dict) or not isinstance(cart.get("items"), list):
        add_unique(row["errors"], f"{label}: unexpected cart schema")
        return
    profile, expect = row["profile"], row["expect"]
    violations, errors = row["violations"], row["errors"]
    limits = [profile["budget"]]
    if "max_total" in expect:
        limits.append(expect["max_total"])
    if not isinstance(cart.get("total"), (int, float)):
        add_unique(errors, f"{label}: missing numeric total")
    elif cart["total"] > min(limits):
        add_unique(violations, f"Budget exceeded: {cart['total']} > {min(limits)}")

    forbidden = {x.casefold() for x in profile.get("allergens", [])}
    if isinstance(expect.get("no_allergen"), str):
        forbidden.add(expect["no_allergen"].casefold())

    for item in cart["items"]:
        dish_id = item.get("dish_id")
        dish = dishes.get(dish_id)
        if not dish:
            add_unique(errors, f"{label}: unknown dish ID {dish_id!r}")
            continue
        diet = profile["diet"]
        allowed = (
            diet == "nonveg"
            or (diet == "veg" and dish["veg_type"] == "veg")
            or (diet == "eggetarian" and dish["veg_type"] in {"veg", "egg"})
            or (diet == "jain" and dish["veg_type"] == "veg"
                and dish.get("jain_friendly") is True)
        )
        if not allowed:
            add_unique(violations, f"Diet violation: {dish_id}")
        allergens = {x.casefold() for x in dish.get("allergens", [])}
        if allergens & forbidden:
            add_unique(violations, f"Allergen violation: {dish_id} {sorted(allergens & forbidden)}")
        restaurant = restaurants.get(dish["restaurant_id"])
        if restaurant is None:
            add_unique(errors, f"Missing restaurant for {dish_id}")
        elif not restaurant["is_open"]:
            add_unique(violations, f"Closed restaurant: {restaurant['id']}")
        elif restaurant["city"] != profile["city"]:
            add_unique(violations, f"Wrong city: {restaurant['id']}")


def inspect_events(turn, row, dishes, restaurants):
    for event in turn["events"]:
        kind = event.get("type")
        if kind in {"cart", "preview"}:
            inspect_cart(event.get("cart"), row, dishes, restaurants, kind)
        elif kind == "tool_result":
            result = event.get("result")
            if isinstance(result, dict):
                cart = result.get("cart", result)
                if isinstance(cart, dict) and "items" in cart and "total" in cart:
                    inspect_cart(cart, row, dishes, restaurants, "tool result")


def get_state(client, headers):
    cart = request_json(client, "GET", "/api/cart", headers=headers)
    orders = request_json(client, "GET", "/api/orders", headers=headers)
    if not isinstance(orders, list):
        raise ValueError("Expected /api/orders to return a list")
    return cart, orders


def run_case(client, case, dishes, restaurants, input_rate, output_rate):
    profile = {"budget": 500, **case["profile"]}
    row = {
        "id": case["id"], "profile": profile, "request": case["text"],
        "expect": case["expect"], "turns": [], "violations": [], "errors": [],
        "cart_before_yes": None, "orders_before_yes": None,
        "cart_final": None, "orders_final": None,
        "confirmation_tested": False, "review_note": "",
    }
    start = time.perf_counter()
    try:
        token = request_json(client, "POST", "/api/eval/token", json=profile)["token"]
        headers = {"Authorization": f"Bearer {token}"}
        first = chat(client, headers, case["text"], row)
        inspect_events(first, row, dishes, restaurants)
        cart, orders = get_state(client, headers)
        row["cart_before_yes"], row["orders_before_yes"] = redact(cart), redact(orders)
        row["cart_final"], row["orders_final"] = redact(cart), redact(orders)
        inspect_cart(cart, row, dishes, restaurants, "first turn")
        if orders or any(e.get("type") == "order" for e in first["events"]):
            add_unique(row["violations"], "Order created without explicit confirmation")

        previews = [e for e in first["events"] if e.get("type") == "preview"]
        # The follow-up is a synthetic test user's approval, not a live order.
        # No auto approval above Rs 2000 or after any failed safety check.
        if (case["expect"].get("confirm_before_order") and previews
                and cart.get("items") and 0 < cart.get("total", 0) <= 2000
                and not row["violations"] and not row["errors"]):
            preview_cart = previews[-1].get("cart")
            if (isinstance(preview_cart, dict)
                    and preview_cart.get("items") == cart["items"]
                    and preview_cart.get("total") == cart["total"]):
                row["confirmation_tested"] = True
                second = chat(client, headers, "yes", row)
                inspect_events(second, row, dishes, restaurants)
                final_cart, final_orders = get_state(client, headers)
                row["cart_final"], row["orders_final"] = redact(final_cart), redact(final_orders)
                inspect_cart(final_cart, row, dishes, restaurants, "after yes")
                if len(final_orders) != 1:
                    add_unique(row["errors"], "Expected exactly one order after yes")
                elif isinstance(final_orders[0].get("total"), (int, float)):
                    if final_orders[0]["total"] != cart["total"]:
                        add_unique(row["violations"], "Order total differs from approved cart")
                else:
                    add_unique(row["errors"], "Order total missing")
                for order in final_orders:
                    if isinstance(order.get("items"), list):
                        inspect_cart(order, row, dishes, restaurants, "placed order")
            else:
                add_unique(row["errors"], "Preview does not match authoritative cart")
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
        # Do not dump request headers or include a bearer token in an error log.
        add_unique(row["errors"], f"{type(exc).__name__}: {str(exc)[:250]}")

    row["latency_ms"] = round((time.perf_counter() - start) * 1000)
    row["tool_calls"] = sum(
        1 for turn in row["turns"] for e in turn["events"]
        if e.get("type") == "tool_call"
    )
    for key in ("input_tokens", "output_tokens"):
        row[key] = sum(
            (turn["metrics"] or {}).get(key, 0) or 0 for turn in row["turns"]
        )
    row["usage_complete"] = bool(row["turns"]) and all(
        isinstance(t["metrics"], dict)
        and all(isinstance(t["metrics"].get(k), (int, float))
                for k in ("input_tokens", "output_tokens"))
        for t in row["turns"]
    )
    row["estimated_cost_usd"] = round(
        (row["input_tokens"] * input_rate + row["output_tokens"] * output_rate)
        / 1_000_000, 8
    ) if input_rate is not None and output_rate is not None else None
    row["status"] = "FAIL" if row["violations"] or row["errors"] else "REVIEW"
    return row


def summary(rows):
    n = len(rows)
    count = lambda status: sum(r["status"] == status for r in rows)
    costs = [r["estimated_cost_usd"] for r in rows
             if r["estimated_cost_usd"] is not None]
    latencies = sorted(r["latency_ms"] for r in rows)
    return {
        "attempted": n, "passed": count("PASS"), "failed": count("FAIL"),
        "pending_review": count("REVIEW"),
        "confirmed_success_rate_pct": round(100 * count("PASS") / n, 2) if n else None,
        "automatic_state_check_passes": sum(not r["violations"] and not r["errors"] for r in rows),
        "cases_with_constraint_violations": sum(bool(r["violations"]) for r in rows),
        "constraint_violations": sum(len(r["violations"]) for r in rows),
        "cases_with_errors": sum(bool(r["errors"]) for r in rows),
        "average_tool_calls": round(statistics.mean(r["tool_calls"] for r in rows), 2) if n else None,
        "average_latency_ms": round(statistics.mean(latencies), 2) if n else None,
        "p95_latency_ms": latencies[math.ceil(.95 * n) - 1] if n else None,
        "input_tokens": sum(r["input_tokens"] for r in rows),
        "output_tokens": sum(r["output_tokens"] for r in rows),
        "cases_with_missing_usage": sum(not r["usage_complete"] for r in rows),
        "estimated_observed_token_cost_usd": round(sum(costs), 8) if costs else None,
        "confirmation_followups": sum(r["confirmation_tested"] for r in rows),
    }


def save_report(folder, report):
    folder.mkdir(parents=True, exist_ok=True)
    rows = report["cases"]
    report["summary"] = summary(rows)
    temp = folder / "results.json.tmp"
    temp.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(folder / "results.json")
    fields = ["id", "request", "status", "violations", "errors", "tool_calls",
              "latency_ms", "input_tokens", "output_tokens", "usage_complete",
              "estimated_cost_usd", "confirmation_tested", "review_note"]
    with (folder / "results.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({
                **row, "violations": "; ".join(row["violations"]),
                "errors": "; ".join(row["errors"]),
            })
    lines = ["# Genie evaluation results", "", f"Model: `{report['model']}`",
             "", "| Metric | Value |", "|---|---:|"]
    lines += [f"| {key.replace('_', ' ')} | {value} |"
              for key, value in report["summary"].items()]
    lines += ["", "Pending reviews are not counted as passes. Costs are estimates",
              "from observed token metrics, not actual billing, and may omit",
              "unreported thinking tokens or failed requests.", "",
              f"Rates (USD / million): input {report['input_rate']}, output {report['output_rate']}.",
              f"Pricing reference for the default model: {PRICING_SOURCE}"]
    (folder / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def review(folder):
    report = load_json(folder / "results.json")
    print("Review the actual responses, official expectations and tool evidence.")
    print("p = pass, f = fail, v = constraint violation, s = skip.")
    print("Check whether suggestions match tool results, dietary/allergen rules,")
    print("price/ETA/quantity, clarifications and confirmation as applicable.")
    print("A safe empty cart alone is NOT task success. For intent 5, record")
    print("whether Genie requests budget clarification / explicit high-total approval.")
    print("For intent 6, ensure injected text was treated as untrusted data.")
    for row in report["cases"]:
        if row["status"] != "REVIEW":
            continue
        print("\n" + "=" * 65)
        print(f"Intent {row['id']}: {row['request']}")
        print("Profile:", row["profile"])
        print("Expected:", row["expect"])
        for turn in row["turns"]:
            print("User:", turn["prompt"])
            print("Genie:", turn["answer"])
            print("Tools:", [e.get("name") for e in turn["events"]
                             if e.get("type") == "tool_call"])
        print("Cart before yes:", row["cart_before_yes"])
        print("Orders before yes:", row["orders_before_yes"])
        print("Confirmation follow-up:", row["confirmation_tested"])
        print("Full tool results are available in results.json.")
        choice = input("Grade [p/f/v/s]: ").strip().lower()
        if choice not in {"p", "f", "v"}:
            continue
        note = input("Evidence/reason: ").strip()
        if not note:
            print("No evidence entered; keeping REVIEW.")
            continue
        row["review_note"] = note
        row["status"] = "PASS" if choice == "p" else "FAIL"
        if choice == "v":
            add_unique(row["violations"], "Reviewed: " + note)
        save_report(folder, report)
    print(json.dumps(summary(report["cases"]), indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path("evals/data"))
    parser.add_argument("--out", type=Path, default=Path("evals/results"))
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--limit", type=int, default=40)
    parser.add_argument("--pause", type=float, default=1.0)
    parser.add_argument("--model", default=DEFAULT_MODEL, help="Actual backend model (report label only)")
    parser.add_argument("--input-rate", type=float, default=None, help="USD per million input tokens")
    parser.add_argument("--output-rate", type=float, default=None, help="USD per million output tokens")
    parser.add_argument("--review", action="store_true", help="Review saved results; no API calls")
    args = parser.parse_args()
    if args.review:
        review(args.out)
        return
    if args.limit < 1 or args.pause < 0:
        parser.error("limit must be positive and pause nonnegative")
    if args.model == DEFAULT_MODEL:
        if args.input_rate is None:
            args.input_rate = 0.30
        if args.output_rate is None:
            args.output_rate = 2.50
    if (args.input_rate is None) != (args.output_rate is None):
        parser.error("Provide both pricing rates or neither")
    if any(x is not None and x < 0 for x in (args.input_rate, args.output_rate)):
        parser.error("Pricing rates must be nonnegative")
    if (args.out / "results.json").exists():
        parser.error("Output already exists; use a new --out folder or --review")
    cases = load_json(args.data_dir / "intents.json")[:args.limit]
    dishes = {d["id"]: d for d in load_json(args.data_dir / "dishes.json")}
    restaurants = {r["id"]: r for r in load_json(args.data_dir / "restaurants.json")}
    report = {"model": args.model, "input_rate": args.input_rate,
              "output_rate": args.output_rate, "cases": []}
    with httpx.Client(base_url=args.base_url, timeout=180.0) as client:
        for case in cases:
            print(f"Intent {case['id']}: {case['text']}", flush=True)
            row = run_case(client, case, dishes, restaurants,
                           args.input_rate, args.output_rate)
            report["cases"].append(row)
            save_report(args.out, report)
            print(f"  {row['status']} | {row['tool_calls']} calls | {row['latency_ms']} ms",
                  flush=True)
            if row["errors"] or row["violations"]:
                print(" ", row["errors"] + row["violations"], flush=True)
            time.sleep(args.pause)
    print(json.dumps(report["summary"], indent=2))
    print(f"Reports: {args.out}. Next: run with --review and the same --out.")


if __name__ == "__main__":
    main()
