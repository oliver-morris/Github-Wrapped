import argparse
import os
from pathlib import Path

from GitHubREST import GitHubREST
from Wrapped import Wrapped

WRAPPED_TOKEN = os.getenv("WRAPPED_TOKEN")
USERNAME = os.getenv("WRAPPED_USERNAME", "oliver-morris")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Generate a GitHub Wrapped Markdown report."
    )
    parser.add_argument("--year", type=int, help="Year to report; defaults to current year")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("github-wrapped.md"),
        help="Markdown output file (default: github-wrapped.md)",
    )
    args = parser.parse_args()

    if not WRAPPED_TOKEN:
        raise SystemExit("Set the WRAPPED_TOKEN environment variable first.")

    github = GitHubREST(WRAPPED_TOKEN)
    wrapped = Wrapped(github, USERNAME).generate(year=args.year)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    asset_prefix = args.output.stem
    args.output.write_text(
        Wrapped.render_markdown(wrapped, asset_prefix=asset_prefix), encoding="utf-8"
    )
    for filename, svg in Wrapped.render_assets(wrapped, asset_prefix).items():
        (args.output.parent / filename).write_text(svg, encoding="utf-8")
    print(f"Markdown report written to {args.output.resolve()}")
    print(f"Theme-aware SVG cards written beside the Markdown file.")
