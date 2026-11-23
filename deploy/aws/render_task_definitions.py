"""Render ECS task definitions from environment variables without exposing secrets."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from string import Template


TEMPLATES = (
    "api-task-definition.json.template",
    "worker-task-definition.json.template",
    "migration-task-definition.json.template",
)


def render(output_directory: Path) -> list[Path]:
    source_directory = Path(__file__).resolve().parent
    output_directory.mkdir(parents=True, exist_ok=True)
    rendered_paths: list[Path] = []

    for name in TEMPLATES:
        source = source_directory / name
        try:
            rendered = Template(source.read_text(encoding="utf-8")).substitute(os.environ)
        except KeyError as exc:
            raise SystemExit(f"Missing required environment variable: {exc.args[0]}") from exc

        json.loads(rendered)
        destination = output_directory / name.removesuffix(".template")
        destination.write_text(rendered, encoding="utf-8")
        rendered_paths.append(destination)

    return rendered_paths


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-directory",
        type=Path,
        default=Path("/tmp/restaurant-release"),
    )
    args = parser.parse_args()
    for path in render(args.output_directory):
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
