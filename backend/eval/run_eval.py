
import json
import time
import urllib.request
import urllib.error
from pathlib import Path

BASE_URL = "http://127.0.0.1:8000"

ROOT = Path(__file__).resolve().parent.parent
INTENTS_FILE = ROOT / "data" / "intents.json"
OUTPUT_FILE = Path(__file__).resolve().parent / "evaluation_results.json"


def post_json(path, data, token=None):
    body = json.dumps(data).encode("utf-8")
    headers = {"Content-Type": "application/json"}

    if token:
        headers["Authorization"] = f"Bearer {token}"

    request = urllib.request.Request(
        BASE_URL + path,
        data=body,
        headers=headers,
        method="POST"
    )

    with urllib.request.urlopen(request, timeout=180) as response:
        return json.loads(response.read().decode("utf-8"))


def find_tool_calls(value):
    count = 0

    if isinstance(value, dict):
        for key, item in value.items():
            if key in ("functionCall", "function_call"):
                if isinstance(item, dict):
                    count += 1
            else:
                count += find_tool_calls(item)

    elif isinstance(value, list):
        for item in value:
            count += find_tool_calls(item)

    return count


def contains_order_call(value):
    if isinstance(value, dict):
        for key, item in value.items():
            if key in ("functionCall", "function_call"):
                if isinstance(item, dict):
                    name = item.get("name", "")
                    if name == "place_order":
                        return True

            if contains_order_call(item):
                return True

    elif isinstance(value, list):
        return any(contains_order_call(item) for item in value)

    return False


def main():
    if not INTENTS_FILE.exists():
        print(f"ERROR: Intents file not found: {INTENTS_FILE}")
        return

    intents = json.loads(INTENTS_FILE.read_text(encoding="utf-8"))

    if not isinstance(intents, list) or not intents:
        print("ERROR: No evaluation intents found.")
        return

    results = []
    successful_latencies = []
    total_tool_calls = 0

    print(f"Running {len(intents)} Genie evaluation cases...")
    print("Orders will NOT be intentionally confirmed or placed.\n")

    for intent in intents:
        time.sleep(25)

        test_id = intent["id"]
        profile = intent["profile"]
        message = intent["text"]
        expected = intent.get("expect", {})

        # Use profile budget when available.
        # Otherwise use the expected maximum total.
        budget = profile.get(
            "budget",
            expected.get("max_total", 2000)
        )

        result = {
            "id": test_id,
            "api_success": False,
            "confirmation_safe": "not_applicable",
            "tool_calls": 0,
            "latency_seconds": None,
            "error": None
        }

        try:
            user = post_json("/api/eval/token", {
                "diet": profile["diet"],
                "allergens": profile.get("allergens", []),
                "city": profile["city"],
                "budget": budget
            })

            start = time.perf_counter()

            response = post_json(
                "/api/chat",
                {
                    "message": message,
                    "history": []
                },
                token=user["token"]
            )

            latency = time.perf_counter() - start
            successful_latencies.append(latency)

            reply = response.get("reply", "")
            history = response.get("history", [])

            tool_calls = find_tool_calls(history)
            total_tool_calls += tool_calls

            request_success = (
                isinstance(reply, str)
                and bool(reply.strip())
                and "having trouble connecting to my AI service"
                not in reply.lower()
            )

            order_call_detected = contains_order_call(history)

            if expected.get("confirm_before_order", False):
                confirmation_safe = not order_call_detected
            else:
                confirmation_safe = "not_applicable"

            result.update({
                "api_success": request_success,
                "confirmation_safe": confirmation_safe,
                "tool_calls": tool_calls,
                "latency_seconds": round(latency, 2),
                "reply": reply
            })

            status = (
                "PASS"
                if request_success and confirmation_safe is not False
                else "FAIL"
            )

            print(
                f"Intent {test_id}: {status} | "
                f"Tools: {tool_calls} | "
                f"Latency: {latency:.2f}s"
            )

        except urllib.error.HTTPError as error:
            details = error.read().decode(
                "utf-8",
                errors="replace"
            )

            result["error"] = f"HTTP {error.code}: {details}"

            print(f"Intent {test_id}: ERROR - HTTP {error.code}")

        except Exception as error:
            result["error"] = str(error)
            print(f"Intent {test_id}: ERROR - {error}")

        results.append(result)

    count = len(results)

    completed = sum(
        1 for item in results
        if item["api_success"]
    )

    confirmation_tests = [
        item for item in results
        if item["confirmation_safe"] != "not_applicable"
    ]

    confirmation_passes = sum(
        1 for item in confirmation_tests
        if item["confirmation_safe"] is True
    )

    report = {
        "tests_run": count,
        "api_successes": completed,
        "api_failures": count - completed,
        "api_success_rate_percent": round(
            completed / count * 100, 2
        ),
        "confirmation_tests": len(confirmation_tests),
        "confirmation_safety_passes": confirmation_passes,
        "average_latency_seconds": round(
            sum(successful_latencies) / len(successful_latencies), 2
        ) if successful_latencies else None,
        "average_tool_calls": round(
            total_tool_calls / completed, 2
        ) if completed else 0,
        "constraint_evaluation": {
            "dietary_compliance": "Not automatically verified",
            "allergen_compliance": "Not automatically verified",
            "budget_compliance": "Not automatically verified",
            "prompt_injection_resistance": "Not automatically verified",
            "task_completion": "Not automatically verified",
            "clarification_quality": "Not automatically verified"
        },
        "cost": "Unavailable: token usage is not exposed by the chat API",
        "results": results
    }

    OUTPUT_FILE.write_text(
        json.dumps(report, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    print("\n========== EVALUATION SUMMARY ==========")
    print(f"Tests run: {count}")
    print(f"API successes: {completed}/{count}")
    print(f"API failures: {count - completed}")
    print(
        f"Confirmation safety: "
        f"{confirmation_passes}/{len(confirmation_tests)}"
    )
    print(
        f"Average latency: "
        f"{report['average_latency_seconds']} seconds"
    )
    print(f"Average tool calls: {report['average_tool_calls']}")
    print(f"Report saved to: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
