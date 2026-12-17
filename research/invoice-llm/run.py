"""Experimental composition of existing validate and llm commands (Python 3.11+)."""

import argparse
import json
from pathlib import Path
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--binary", default="jsonschema")
    parser.add_argument("--url", required=True)
    parser.add_argument("--model", required=True)
    args = parser.parse_args()
    directory = Path(__file__).resolve().parent

    # Read once: the exact text validated below also becomes the prompt input.
    raw = args.input.read_text(encoding="utf-8")
    checked = subprocess.run(
        [args.binary, "validate", str(directory / "input.schema.json"), "-", "--json"],
        input=raw, text=True, encoding="utf-8", capture_output=True, check=False,
    )
    if checked.returncode != 0:
        sys.stderr.write(checked.stderr)
        sys.stderr.write(checked.stdout)
        return checked.returncode

    prompt = (directory / "prompt.txt").read_text(encoding="utf-8")
    generated = subprocess.run(
        [args.binary, "llm", str(directory / "output.schema.json"),
         "--ask", prompt + "\nInput JSON:\n" + raw,
         "--url", args.url, "--model", args.model, "--json"],
        text=True, encoding="utf-8", capture_output=True, check=False,
    )
    sys.stderr.write(generated.stderr)
    if generated.returncode != 0:
        # llm --json puts document diagnostics on stdout. Keep those off the
        # pipeline's success-only stdout, while retaining them for inspection.
        sys.stderr.write(generated.stdout)
        return generated.returncode

    report = json.loads(generated.stdout)
    print(json.dumps(report["document"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, UnicodeError, ValueError, KeyError) as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
