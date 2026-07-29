import os
import tempfile
import shutil
from pathlib import Path

# Max file size to read (100 KB)
MAX_FILE_BYTES = 100_000

# Extensions to include
INCLUDE_EXTS = {
    ".py", ".js", ".ts", ".jsx", ".tsx", ".java", ".go",
    ".rb", ".rs", ".cpp", ".c", ".h", ".cs", ".php",
    ".md", ".txt", ".toml", ".yaml", ".yml", ".json",
    ".cfg", ".ini", ".sh", ".bash",
}

# Dirs/files to always skip
SKIP_DIRS = {
    ".git", "__pycache__", "node_modules", ".venv", "venv",
    "dist", "build", ".pytest_cache", ".mypy_cache", "*.egg-info",
}


def clone_repo(repo_url: str, target_dir: str | None = None) -> str:
    """
    Clone a GitHub repository to a temp directory.
    Returns the path to the cloned repo.
    Suppresses Windows credential manager prompts for public repos.
    """
    try:
        import git
    except ImportError:
        raise RuntimeError("gitpython is not installed")

    if target_dir is None:
        target_dir = tempfile.mkdtemp(prefix="dbg_agent_")

    # Env vars that prevent Git from prompting for credentials on Windows.
    # Without these, the Windows Credential Manager blocks the process
    # even when the repo is public.
    no_prompt_env = {
        **os.environ,
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_ASKPASS": "echo",
        "GCM_INTERACTIVE": "never",       # Git Credential Manager
        "GIT_SSH_COMMAND": "ssh -o BatchMode=yes",
    }

    print(f"[github_reader] Cloning {repo_url} -> {target_dir}")
    try:
        git.Repo.clone_from(
            repo_url,
            target_dir,
            depth=1,
            env=no_prompt_env,
        )
    except git.GitCommandError as e:
        err_msg = str(e).lower()
        if "authentication" in err_msg or "access denied" in err_msg or "could not read" in err_msg:
            raise RuntimeError(
                f"Git clone failed — access denied.\n"
                f"This can happen on Windows even for public repos when the Git "
                f"Credential Manager intercepts the request.\n"
                f"Try running: git config --global credential.helper manager\n"
                f"Original error: {e}"
            )
        raise RuntimeError(f"Git clone failed: {e}")
    return target_dir


def read_repo_files(repo_path: str) -> dict[str, str]:
    """
    Walk the repo directory and return a map of
    {relative_path: file_content} for relevant source files.
    """
    file_map: dict[str, str] = {}
    root = Path(repo_path)

    for file_path in root.rglob("*"):
        if not file_path.is_file():
            continue

        # Skip unwanted directories
        parts = set(file_path.relative_to(root).parts)
        if parts & SKIP_DIRS:
            continue

        if file_path.suffix not in INCLUDE_EXTS:
            continue

        # Skip very large files
        if file_path.stat().st_size > MAX_FILE_BYTES:
            continue

        rel = str(file_path.relative_to(root)).replace("\\", "/")
        try:
            content = file_path.read_text(encoding="utf-8", errors="replace")
            file_map[rel] = content
        except Exception as e:
            file_map[rel] = f"[ERROR reading file: {e}]"

    return file_map


def detect_test_files(file_map: dict[str, str]) -> list[str]:
    """Return list of paths that look like test files."""
    return [
        p for p in file_map
        if "test" in p.lower() or "spec" in p.lower()
    ]


def cleanup_repo(repo_path: str) -> None:
    """Remove the cloned temp directory."""
    if os.path.exists(repo_path):
        shutil.rmtree(repo_path, ignore_errors=True)
        print(f"[github_reader] Cleaned up {repo_path}")
