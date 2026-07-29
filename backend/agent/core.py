"""
core.py — The main agentic loop.

Flow per iteration:
  1. Run tests → collect failures
  2. If no failures → DONE ✅
  3. Send failures + source to Gemini → get fix proposal
  4. Apply patches → iterate

Streams each step as Server-Sent Events (SSE) via a generator.
"""

import time
import json
import sys
import os
from pathlib import Path

from agent.github_reader import clone_repo, read_repo_files, cleanup_repo
from agent.test_runner import run_tests
from agent.fixer import propose_fix, apply_fixes


MAX_ITERATIONS = 5


def _event(event_type: str, data: dict) -> str:
    """Format a single SSE message."""
    payload = json.dumps({"type": event_type, "ts": time.time(), **data})
    return f"data: {payload}\n\n"


def run_agent(
    repo_url: str,
    api_key: str,
    model_name: str = "gemini-2.5-flash",
    max_iterations: int = MAX_ITERATIONS,
):
    """
    Generator that yields SSE strings.
    Each yield is one event in the reasoning trace.
    """

    repo_path = None
    previous_attempts: list[str] = []

    try:
        # ── Step 0: Clone repo ──────────────────────────────────────────────
        yield _event("status", {
            "step": "clone",
            "message": f"Cloning repository: {repo_url}",
        })

        try:
            repo_path = clone_repo(repo_url)
        except Exception as e:
            yield _event("error", {"message": f"Failed to clone repo: {e}"})
            return

        yield _event("status", {
            "step": "clone_done",
            "message": f"Repository cloned successfully.",
            "repo_path": repo_path,
        })

        # ── Step 1: Read files ──────────────────────────────────────────────
        yield _event("status", {"step": "reading", "message": "Reading source files..."})
        file_map = read_repo_files(repo_path)
        file_list = list(file_map.keys())

        yield _event("files_read", {
            "step": "files_read",
            "message": f"Read {len(file_map)} files.",
            "files": file_list[:50],  # cap list for UI
        })

        # ── Agentic loop ────────────────────────────────────────────────────
        for iteration in range(1, max_iterations + 1):

            yield _event("iteration_start", {
                "step": "iteration_start",
                "iteration": iteration,
                "max_iterations": max_iterations,
                "message": f"Iteration {iteration}/{max_iterations} — Running tests...",
            })

            # ── Run tests ──────────────────────────────────────────────────
            python_exe = sys.executable
            test_result = run_tests(repo_path, python_executable=python_exe)

            yield _event("test_result", {
                "step": "test_result",
                "iteration": iteration,
                "framework": test_result["framework"],
                "passed": test_result["passed"],
                "failed": test_result["failed"],
                "errors": test_result["errors"],
                "failures": test_result["failures"],
                "raw_output": test_result["raw_output"],
                "exit_code": test_result["exit_code"],
                "message": (
                    f"Tests: {test_result['passed']} passed, "
                    f"{test_result['failed']} failed, "
                    f"{test_result['errors']} errors."
                ),
            })

            total_issues = test_result["failed"] + test_result["errors"]

            # ── No tests collected (pytest exit code 5) ────────────────────
            # Exit code 5 = pytest found no tests to run. This is not a
            # code failure — treat it as "nothing to fix" and stop.
            if test_result["exit_code"] == 5 or (
                total_issues == 0
                and test_result["passed"] == 0
                and test_result["exit_code"] not in (0, 1)
            ):
                yield _event("no_tests", {
                    "step": "no_tests",
                    "iteration": iteration,
                    "message": (
                        "No test files found in this repository. "
                        "The agent can only fix code when a test suite exists. "
                        "Try a repo that has pytest or unittest tests."
                    ),
                })
                return

            # ── All tests pass ─────────────────────────────────────────────
            if total_issues == 0 and test_result["exit_code"] == 0:
                yield _event("success", {
                    "step": "success",
                    "iteration": iteration,
                    "message": "All tests pass! Agent completed successfully.",
                    "final_file_map": {k: v for k, v in file_map.items()
                                       if k.endswith(".py") and "test" not in k.lower()},
                })
                return

            # ── Ask Gemini for a fix ───────────────────────────────────────
            yield _event("analyzing", {
                "step": "analyzing",
                "iteration": iteration,
                "message": f"Sending {len(test_result['failures'])} failure(s) to Gemini for analysis...",
            })

            try:
                fix_proposal = propose_fix(
                    failures=test_result["failures"],
                    file_map=file_map,
                    iteration=iteration,
                    previous_attempts=previous_attempts,
                    api_key=api_key,
                    model_name=model_name,
                )
            except Exception as e:
                err_str = str(e)
                # Build a helpful message for common API errors
                if "403" in err_str or "PERMISSION_DENIED" in err_str:
                    hint = (
                        "Gemini API key error (403 Permission Denied).\n"
                        "Possible causes:\n"
                        "  1. The model requires billing to be enabled on your Google Cloud project.\n"
                        "     -> Enable billing at console.cloud.google.com\n"
                        "  2. gemini-2.5-flash may not yet be available in your region/tier.\n"
                        "     -> Try switching the model to gemini-2.0-flash in the UI.\n"
                        "  3. Your API key may be restricted to certain APIs.\n"
                        "     -> Check key restrictions at aistudio.google.com/apikey\n"
                        f"Raw error: {err_str[:300]}"
                    )
                elif "429" in err_str or "RESOURCE_EXHAUSTED" in err_str:
                    hint = (
                        "Gemini API rate limit hit (429).\n"
                        "Wait a moment and try again, or use a different API key."
                    )
                elif "400" in err_str or "INVALID_ARGUMENT" in err_str:
                    hint = (
                        f"Bad request to Gemini API (400). The model name may be invalid.\n"
                        f"Try switching to 'gemini-2.0-flash' in the model selector.\n"
                        f"Raw error: {err_str[:300]}"
                    )
                else:
                    hint = f"Gemini API error: {err_str}"

                yield _event("error", {
                    "step": "gemini_error",
                    "iteration": iteration,
                    "message": hint,
                })
                break

            yield _event("analysis_result", {
                "step": "analysis_result",
                "iteration": iteration,
                "analysis": fix_proposal.get("analysis", ""),
                "confidence": fix_proposal.get("confidence", 0),
                "can_fix": fix_proposal.get("can_fix", False),
                "fixes_count": len(fix_proposal.get("fixes", [])),
                "message": fix_proposal.get("analysis", "Analysis complete."),
            })

            # ── Cannot fix ─────────────────────────────────────────────────
            if not fix_proposal.get("can_fix", False):
                yield _event("cannot_fix", {
                    "step": "cannot_fix",
                    "iteration": iteration,
                    "reason": fix_proposal.get("reason_cannot_fix", "Unknown reason"),
                    "message": f"Agent cannot fix: {fix_proposal.get('reason_cannot_fix', 'Unknown')}",
                })
                return

            fixes = fix_proposal.get("fixes", [])
            if not fixes:
                yield _event("no_fixes", {
                    "step": "no_fixes",
                    "iteration": iteration,
                    "message": "Gemini returned no fixes. Stopping.",
                })
                break

            # ── Apply patches ──────────────────────────────────────────────
            yield _event("applying_fixes", {
                "step": "applying_fixes",
                "iteration": iteration,
                "fixes": [
                    {
                        "file": f.get("file"),
                        "explanation": f.get("explanation"),
                        "original": f.get("original", "")[:300],
                        "replacement": f.get("replacement", "")[:300],
                    }
                    for f in fixes
                ],
                "message": f"Applying {len(fixes)} fix(es)...",
            })

            apply_results = apply_fixes(fixes, repo_path, file_map)
            previous_attempts.append(fix_proposal.get("analysis", ""))

            yield _event("fixes_applied", {
                "step": "fixes_applied",
                "iteration": iteration,
                "apply_results": apply_results,
                "message": f"Patches applied. Re-running tests...",
            })

        # ── Max iterations reached ─────────────────────────────────────────
        yield _event("max_iterations", {
            "step": "max_iterations",
            "message": f"Reached max iterations ({max_iterations}). Tests may still be failing.",
        })

    except Exception as e:
        yield _event("error", {"message": f"Unexpected agent error: {e}"})

    finally:
        if repo_path:
            cleanup_repo(repo_path)
            yield _event("cleanup", {"message": "Temporary files cleaned up."})
