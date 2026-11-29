"""Run the completeness check from the command line.

Start the backend first, then (from the project root):

    uv run python -m claims_agent 2        # check claim 2
    uv run python -m claims_agent --open   # check all notified and in_review claims

Drafts are written to outbox/<claim_number>.md.
"""
import argparse

from claims_agent.agent import build_agent


def main() -> None:
    parser = argparse.ArgumentParser(description="Check claims for missing documents.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("claim_id", nargs="?", type=int, help="ID of the claim to check")
    group.add_argument("--open", action="store_true",
                       help="check all claims with status notified or in_review")
    args = parser.parse_args()

    if args.open:
        task = ("Check every claim with status 'notified' or 'in_review' for completeness "
                "and draft an email for each one with missing documents.")
    else:
        task = f"Check claim {args.claim_id} for completeness."

    agent = build_agent()
    result = agent.invoke({"messages": [{"role": "user", "content": task}]})
    print(result["messages"][-1].text)


if __name__ == "__main__":
    main()
