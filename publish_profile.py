"""Merge a generated Wrapped report into a profile README and copy its assets."""

import argparse
from pathlib import Path
import shutil


START = "<!-- github-wrapped:start -->"
END = "<!-- github-wrapped:end -->"


def publish(generated_markdown: Path, profile_dir: Path) -> None:
    generated_markdown = generated_markdown.resolve()
    profile_dir = profile_dir.resolve()
    readme_path = profile_dir / "README.md"
    if not readme_path.is_file():
        raise FileNotFoundError(
            f"{readme_path} is missing. Create the public profile repository "
            "with a README.md before enabling publishing."
        )

    content = readme_path.read_text(encoding="utf-8")
    report = generated_markdown.read_text(encoding="utf-8").strip()
    lines = report.splitlines()
    if lines and lines[0].startswith("# "):
        lines[0] = "## " + lines[0][2:]
    report = "\n".join(lines)
    block = f"{START}\n\n{report}\n\n{END}"

    has_start = START in content
    has_end = END in content
    if has_start != has_end:
        raise ValueError("README.md must contain both Wrapped markers or neither.")
    if has_start:
        start_index = content.index(START)
        end_index = content.index(END, start_index) + len(END)
        content = content[:start_index] + block + content[end_index:]
    else:
        content = content.rstrip() + "\n\n" + block + "\n"

    readme_path.write_text(content, encoding="utf-8")
    shutil.copy2(generated_markdown, profile_dir / "github-wrapped.md")
    for svg_path in generated_markdown.parent.glob("github-wrapped-*.svg"):
        shutil.copy2(svg_path, profile_dir / svg_path.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("generated_markdown", type=Path)
    parser.add_argument("profile_directory", type=Path)
    arguments = parser.parse_args()
    publish(arguments.generated_markdown, arguments.profile_directory)
