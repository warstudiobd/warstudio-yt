"""Prompt preset helper for the Warstudio YT viral pipeline.

Reads the canonical contract from ``prompts/viral_pipeline_commands.json`` at
the repository root and builds the ordered
``/idea → /hook → /script → /storyboard → /caption`` prompt chain so every
story is auto-generated through one consistent format.

This is a reference helper. It does NOT import or modify ``run_daily.py`` or any
``.github/workflows/*`` file. Secrets are never required here; the contract is
public prompt text only.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

# web/scripts/prompt_helper.py -> parents[2] == repository root
CONTRACT_PATH = Path(__file__).resolve().parents[2] / "prompts" / "viral_pipeline_commands.json"
EXPECTED_COMMANDS = ["/idea", "/hook", "/script", "/storyboard", "/caption"]


def load_contract(path: Path | None = None) -> dict[str, Any]:
    """Load and parse the canonical prompt contract JSON."""
    source = path or CONTRACT_PATH
    with open(source, "r", encoding="utf-8") as handle:
        contract = json.load(handle)
    if not isinstance(contract, dict):
        raise ValueError("Prompt contract must be a JSON object.")
    return contract


def validate_order(contract: dict[str, Any]) -> list[str]:
    """Ensure output_contract matches the canonical five-command order."""
    order = contract.get("output_contract")
    if order != EXPECTED_COMMANDS:
        raise ValueError(f"output_contract must be {EXPECTED_COMMANDS}, got {order}")
    commands = contract.get("commands")
    if not isinstance(commands, dict):
        raise ValueError("commands must be a JSON object.")
    for command in EXPECTED_COMMANDS:
        if command not in commands:
            raise ValueError(f"Missing command definition: {command}")
    return order


def build_chain(contract: dict[str, Any], context: str = "") -> str:
    """Build the full ordered prompt chain for auto-generation."""
    order = validate_order(contract)
    commands = contract["commands"]
    language = contract.get("language", "bn")
    mode = contract.get("mode", "auto_ai_generation")
    lines = [
        f"You are the Warstudio YT viral pipeline generator (mode: {mode}, language: {language}).",
        "Produce the following five deliverables IN ORDER. Do not skip any step.",
        "",
    ]
    for command in order:
        label = command.lstrip("/").capitalize()
        lines.append(f"{command} — {label}")
        lines.append(commands[command])
        lines.append("")
    trimmed = context.strip()
    if trimmed:
        lines.append("Context from previous episode (keep continuity, avoid duplicates):")
        lines.append(trimmed)
        lines.append("")
    lines.append("Return the five sections clearly separated by their command headers.")
    return "\n".join(lines)


def build_command_prompt(contract: dict[str, Any], command: str, context: str = "") -> str:
    """Build a single-command prompt, optionally with continuity context."""
    validate_order(contract)
    if command not in EXPECTED_COMMANDS:
        raise ValueError(f"Unknown prompt command: {command}")
    language = contract.get("language", "bn")
    mode = contract.get("mode", "auto_ai_generation")
    label = command.lstrip("/").capitalize()
    lines = [
        f"You are the Warstudio YT viral pipeline generator (mode: {mode}, language: {language}).",
        f"Run the {command} step ({label}).",
        contract["commands"][command],
    ]
    trimmed = context.strip()
    if trimmed:
        lines.append("")
        lines.append("Context from previous episode (keep continuity, avoid duplicates):")
        lines.append(trimmed)
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the Warstudio YT prompt chain.")
    parser.add_argument("--command", choices=EXPECTED_COMMANDS, help="Print a single command's prompt.")
    parser.add_argument("--context", default="", help="Optional continuity context.")
    parser.add_argument("--json", action="store_true", help="Print the contract as JSON.")
    args = parser.parse_args(argv)
    try:
        contract = load_contract()
        if args.json:
            print(json.dumps(contract, ensure_ascii=False, indent=2))
            return 0
        if args.command:
            print(build_command_prompt(contract, args.command, args.context))
            return 0
        print(build_chain(contract, args.context))
        return 0
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"prompt_helper: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
