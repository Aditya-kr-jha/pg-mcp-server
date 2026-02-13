"""
CLI script to generate a bootstrap JWT token.

Usage:
    python -m scripts.generate_token
    python -m scripts.generate_token --subject my-client --hours 48

This is the only way to create the first token when no existing
token is available for the POST /admin/token endpoint.
"""

import argparse
import sys

# Ensure project root is importable
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.auth.jwt import create_token  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate a JWT token for pg-mcp-server authentication",
    )
    parser.add_argument(
        "--subject",
        default="mcp-client",
        help="Token subject identifier (default: mcp-client)",
    )
    parser.add_argument(
        "--hours",
        type=int,
        default=24,
        help="Token lifetime in hours (default: 24)",
    )
    args = parser.parse_args()

    token = create_token(subject=args.subject, hours=args.hours)

    print(f"\n{'─' * 60}")
    print(f"  Subject : {args.subject}")
    print(f"  Expires : {args.hours} hours")
    print(f"{'─' * 60}")
    print(f"\n{token}\n")


if __name__ == "__main__":
    main()
