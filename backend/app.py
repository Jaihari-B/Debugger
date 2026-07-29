"""
app.py — Flask API server for the Codebase Debugging Agent.

Endpoints:
  POST /api/analyze      → start agent run, returns run_id
  GET  /api/stream/<id>  → SSE stream of reasoning trace
  GET  /api/status/<id>  → check if run is complete
  GET  /api/runs         → list recent runs
"""

import os
import uuid
import threading
import time
import json
from queue import Queue, Empty
from flask import Flask, request, jsonify, Response, send_from_directory
from flask_cors import CORS
from dotenv import load_dotenv

load_dotenv()

from agent.core import run_agent

app = Flask(__name__, static_folder="../frontend/dist", static_url_path="")
CORS(app, origins="*")

# ── In-memory run store ──────────────────────────────────────────────────────
runs: dict[str, dict] = {}  # run_id → {status, queue, events, config}


# ── API Routes ───────────────────────────────────────────────────────────────

@app.route("/api/analyze", methods=["POST"])
def start_analysis():
    """Start a new agent run."""
    data = request.get_json(force=True)
    repo_url = data.get("repo_url", "").strip()
    api_key = data.get("api_key", "").strip() or os.getenv("GEMINI_API_KEY", "")
    model_name = data.get("model", "gemini-2.0-flash")
    max_iterations = int(data.get("max_iterations", 5))

    if not repo_url:
        return jsonify({"error": "repo_url is required"}), 400
    if not api_key:
        return jsonify({"error": "Gemini API key is required"}), 400

    run_id = str(uuid.uuid4())
    event_queue: Queue = Queue()
    run_events: list[dict] = []

    runs[run_id] = {
        "id": run_id,
        "status": "running",
        "repo_url": repo_url,
        "model": model_name,
        "max_iterations": max_iterations,
        "queue": event_queue,
        "events": run_events,
        "started_at": time.time(),
        "finished_at": None,
    }

    def _agent_thread():
        try:
            for sse_chunk in run_agent(
                repo_url=repo_url,
                api_key=api_key,
                model_name=model_name,
                max_iterations=max_iterations,
            ):
                # Parse event from SSE string
                if sse_chunk.startswith("data: "):
                    raw = sse_chunk[6:].strip()
                    try:
                        event = json.loads(raw)
                        run_events.append(event)
                        event_queue.put(sse_chunk)
                    except json.JSONDecodeError:
                        event_queue.put(sse_chunk)
        except Exception as e:
            err_event = json.dumps({"type": "error", "message": str(e), "ts": time.time()})
            event_queue.put(f"data: {err_event}\n\n")
        finally:
            runs[run_id]["status"] = "complete"
            runs[run_id]["finished_at"] = time.time()
            event_queue.put(None)  # sentinel

    thread = threading.Thread(target=_agent_thread, daemon=True)
    thread.start()

    return jsonify({
        "run_id": run_id,
        "status": "running",
        "stream_url": f"/api/stream/{run_id}",
    })


@app.route("/api/stream/<run_id>", methods=["GET"])
def stream_run(run_id: str):
    """SSE endpoint — stream reasoning trace events for a run."""
    run = runs.get(run_id)
    if not run:
        return jsonify({"error": "Run not found"}), 404

    def generate():
        # First, replay any already-collected events
        for event in list(run["events"]):
            yield f"data: {json.dumps(event)}\n\n"

        # Then stream new ones
        q = run["queue"]
        while True:
            try:
                chunk = q.get(timeout=30)
                if chunk is None:
                    yield "data: {\"type\": \"done\"}\n\n"
                    break
                yield chunk
            except Empty:
                # heartbeat
                yield ": heartbeat\n\n"

    return Response(
        generate(),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


@app.route("/api/status/<run_id>", methods=["GET"])
def get_status(run_id: str):
    """Get current status of a run."""
    run = runs.get(run_id)
    if not run:
        return jsonify({"error": "Run not found"}), 404

    return jsonify({
        "run_id": run_id,
        "status": run["status"],
        "repo_url": run["repo_url"],
        "events_count": len(run["events"]),
        "started_at": run["started_at"],
        "finished_at": run["finished_at"],
    })


@app.route("/api/runs", methods=["GET"])
def list_runs():
    """List all runs (most recent first)."""
    all_runs = [
        {
            "run_id": r["id"],
            "status": r["status"],
            "repo_url": r["repo_url"],
            "events_count": len(r["events"]),
            "started_at": r["started_at"],
            "finished_at": r["finished_at"],
        }
        for r in sorted(runs.values(), key=lambda x: x["started_at"], reverse=True)
    ]
    return jsonify({"runs": all_runs})


@app.route("/api/run/<run_id>/events", methods=["GET"])
def get_events(run_id: str):
    """Get all collected events for a run (for replay)."""
    run = runs.get(run_id)
    if not run:
        return jsonify({"error": "Run not found"}), 404
    return jsonify({"events": run["events"], "status": run["status"]})


# ── Serve React frontend ─────────────────────────────────────────────────────

@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def serve_frontend(path):
    dist = os.path.join(app.root_path, "../frontend/dist")
    if path and os.path.exists(os.path.join(dist, path)):
        return send_from_directory(dist, path)
    return send_from_directory(dist, "index.html")


if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))
    print(f"[DebugAgent] API running on http://localhost:{port}")
    app.run(host="0.0.0.0", port=port, debug=True, threaded=True)
