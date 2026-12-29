"""Run every example with the real local model and compare it with the expected decision.

    python evaluate.py                  # All use cases
    python evaluate.py expense-audit    # One use case

"first" means the model's first answer passed the review, "second" means it needed one
correction, and "rules" means that both answers were refused and the rules decided.
"""
import asyncio
import sys
import time

from agent_core import llm
from agent_core.graph import run
from backend.registry import USE_CASES

EXPECTED = {
    "expense-audit": {"C-101": "approve", "C-102": "ask_employee", "C-103": "reject",
                      "C-104": "ask_employee", "C-105": "approve", "C-106": "reject",
                      "C-107": "ask_employee", "C-108": "reject"},
    "budget-variance": {"2026-10": "ready", "2026-11": "needs_follow_up"},
    "supply-chain-delay": {"S-501": "wait", "S-502": "air_freight", "S-503": "local_supplier"},
}


async def main(keys):
    print(f"Model: {llm.CHAT_MODEL}")
    correct = total = 0
    for key in keys:
        for item, expected in EXPECTED[key].items():
            start = time.time()
            async for event in run(USE_CASES[key], item):
                last = event
            decision = last["answer"]["decision"]
            how = "rules" if last["by_rules"] else ("first", "second")[last["answers"] - 1]
            total += 1
            correct += decision == expected
            print(f"{'OK   ' if decision == expected else 'WRONG'} {key} {item}: {decision}"
                  f" (expected {expected}), {how}, {time.time() - start:.0f} s", flush=True)
    print(f"{correct} of {total} correct")
    return correct == total


if __name__ == "__main__":
    sys.exit(not asyncio.run(main(sys.argv[1:] or list(EXPECTED))))
