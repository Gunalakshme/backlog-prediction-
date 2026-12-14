import json
import os
import subprocess
import urllib.request
from pathlib import Path

WORKFLOW_NAMES = [
    "Selenium Tests",
    "Appium Tests",
    "Flutter Tests",
    "Load Test",
    "Security Scan",
]


def api_get(url: str, token: str):
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "backlog-prediction-ci-report",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main():
    repo = os.environ["GITHUB_REPOSITORY"]
    token = os.environ["GITHUB_TOKEN"]
    event_name = os.environ.get("GITHUB_EVENT_NAME", "")
    head_sha = os.environ.get("TARGET_HEAD_SHA", "")
    out_dir = Path(os.environ.get("ARTIFACTS_INPUT_DIR", "artifacts_in"))
    out_dir.mkdir(parents=True, exist_ok=True)

    runs_url = f"https://api.github.com/repos/{repo}/actions/runs?per_page=100"
    if event_name == "workflow_run" and head_sha:
        runs_url += f"&head_sha={head_sha}"

    runs_data = api_get(runs_url, token)
    runs = runs_data.get("workflow_runs", [])

    latest_by_wf = {}
    for run in runs:
        name = run.get("name")
        if name in WORKFLOW_NAMES and name not in latest_by_wf:
            latest_by_wf[name] = run

    if event_name == "workflow_run":
        in_progress = [
            wf for wf in WORKFLOW_NAMES
            if wf in latest_by_wf and latest_by_wf[wf].get("status") != "completed"
        ]
        missing = [wf for wf in WORKFLOW_NAMES if wf not in latest_by_wf]
        if in_progress or missing:
            print(f"Waiting for remaining workflows before building full report. In progress: {in_progress}, missing: {missing}")
            gh_out = os.environ.get("GITHUB_OUTPUT")
            if gh_out:
                with open(gh_out, "a", encoding="utf-8") as f:
                    f.write("skip=true\n")
            return

    gh_out = os.environ.get("GITHUB_OUTPUT")
    if gh_out:
        with open(gh_out, "a", encoding="utf-8") as f:
            f.write("skip=false\n")

    env = os.environ.copy()
    env["GH_TOKEN"] = token

    for wf_name, run in latest_by_wf.items():
        run_id = str(run["id"])
        run_dir = out_dir / run_id
        run_dir.mkdir(parents=True, exist_ok=True)
        print(f"Downloading artifacts from '{wf_name}' (run {run_id}) via gh...")
        proc = subprocess.run(
            ["gh", "run", "download", run_id, "-R", repo, "-D", str(run_dir)],
            env=env,
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            print(f"Warning: gh run download {run_id} exited {proc.returncode}: {proc.stderr}")

    print("Collected run artifact dirs:", [p.name for p in out_dir.iterdir()])


if __name__ == "__main__":
    main()
