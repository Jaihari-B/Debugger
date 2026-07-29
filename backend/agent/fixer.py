import os
import re
import json
from google import genai
from google.genai import types as genai_types
from pathlib import Path


def build_fix_prompt(
    failures: list[dict],
    file_map: dict[str, str],
    iteration: int,
    previous_attempts: list[str],
) -> str:
    """Build a structured prompt asking Gemini to fix failing tests."""

    failure_text = ""
    for i, f in enumerate(failures, 1):
        failure_text += f"\n### Failure {i}: {f['name']}\n"
        if f.get("message"):
            failure_text += f"**Message:**\n```\n{f['message'][:2000]}\n```\n"
        if f.get("traceback"):
            failure_text += f"**Traceback:**\n```\n{str(f['traceback'])[:2000]}\n```\n"

    # Include relevant source files (cap total context)
    source_text = ""
    total_chars = 0
    for path, content in file_map.items():
        if total_chars > 60000:
            source_text += "\n... (more files truncated for context limit) ..."
            break
        source_text += f"\n### {path}\n```\n{content}\n```\n"
        total_chars += len(content)

    prev_text = ""
    if previous_attempts:
        prev_text = "\n## Previous Fix Attempts (that didn't work):\n"
        for i, attempt in enumerate(previous_attempts[-2:], 1):
            prev_text += f"\n### Attempt {i}:\n```\n{attempt[:1000]}\n```\n"

    return f"""You are an expert software debugging agent. This is iteration {iteration} of an automated fix loop.

## Failing Tests:
{failure_text}

## Source Files:
{source_text}
{prev_text}

## Your Task:
1. Analyze the failing tests and understand WHY they fail.
2. Propose the MINIMAL code changes needed to make the tests pass.
3. Return your response as a JSON object with this EXACT structure:

{{
  "analysis": "Brief explanation of why the tests are failing",
  "confidence": 0.0-1.0,
  "can_fix": true/false,
  "reason_cannot_fix": "Only if can_fix is false",
  "fixes": [
    {{
      "file": "relative/path/to/file.py",
      "explanation": "What you're changing and why",
      "original": "exact original code to replace (multiline ok)",
      "replacement": "new code to put in its place"
    }}
  ]
}}

IMPORTANT:
- Only output valid JSON, nothing else.
- The "original" field must be an EXACT substring of the file content shown above.
- If you cannot fix the issue (external deps, env issues, etc.), set can_fix to false.
- Be precise — wrong patches will break things further.
"""


def apply_fixes(fixes: list[dict], repo_path: str, file_map: dict[str, str]) -> dict[str, list[str]]:
    """
    Apply the patches returned by Gemini to the actual files in repo_path.
    Returns a dict of {file: [applied/failed messages]}.
    """
    results = {}
    root = Path(repo_path)

    for fix in fixes:
        file_rel = fix.get("file", "").lstrip("/")
        original = fix.get("original", "")
        replacement = fix.get("replacement", "")

        if not file_rel or not original:
            results.setdefault(file_rel, []).append("SKIP: Missing file or original")
            continue

        file_path = root / file_rel
        if not file_path.exists():
            results.setdefault(file_rel, []).append(f"SKIP: File not found: {file_rel}")
            continue

        content = file_path.read_text(encoding="utf-8", errors="replace")

        if original not in content:
            results.setdefault(file_rel, []).append(
                f"FAIL: Could not find original code in {file_rel}"
            )
            continue

        new_content = content.replace(original, replacement, 1)
        file_path.write_text(new_content, encoding="utf-8")
        file_map[file_rel] = new_content
        results.setdefault(file_rel, []).append(f"OK: Applied fix to {file_rel}")

    return results


def propose_fix(
    failures: list[dict],
    file_map: dict[str, str],
    iteration: int,
    previous_attempts: list[str],
    api_key: str,
    model_name: str = "gemini-2.5-flash",
) -> dict:
    """
    Call Gemini to propose code fixes for the failing tests.
    Returns a parsed dict with analysis + fixes.
    """
    client = genai.Client(api_key=api_key)
    prompt = build_fix_prompt(failures, file_map, iteration, previous_attempts)

    response = client.models.generate_content(
        model=model_name,
        contents=prompt,
        config=genai_types.GenerateContentConfig(
            temperature=0.2,
            max_output_tokens=8192,
        ),
    )

    raw_text = response.text.strip()

    # Strip markdown code fences if present
    raw_text = re.sub(r'^```(?:json)?\n?', '', raw_text, flags=re.MULTILINE)
    raw_text = re.sub(r'\n?```$', '', raw_text, flags=re.MULTILINE)
    raw_text = raw_text.strip()

    try:
        return json.loads(raw_text)
    except json.JSONDecodeError as e:
        return {
            "analysis": f"Gemini returned non-JSON response: {e}",
            "confidence": 0.0,
            "can_fix": False,
            "reason_cannot_fix": "Malformed Gemini response",
            "fixes": [],
            "raw_response": raw_text[:2000],
        }
