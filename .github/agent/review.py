import os
import json
import urllib.request
import subprocess

# The three values passed in from the workflow's env:
TOKEN = os.environ["GITHUB_TOKEN"]
REPO = os.environ["REPO"]
PR = os.environ["PR_NUMBER"]


def call(url, data=None, accept="application/vnd.github+json"):
    """Send a request to GitHub. GET if no data, POST if data."""
    req = urllib.request.Request(url, method="POST" if data else "GET")
    req.add_header("Authorization", f"Bearer {TOKEN}")
    req.add_header("Accept", accept)
    req.add_header("X-GitHub-Api-Version", "2022-11-28")      # ← NEW
    if data:
        req.data = json.dumps(data).encode()
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req) as response:
        print("Status:", response.status, "| Final URL:", response.geturl())   # ← NEW
        return response.read().decode()

# 1. Get the PR's changes (the "diff")
diff = call(
    f"https://api.github.com/repos/{REPO}/pulls/{PR}",
    accept="application/vnd.github.diff",
)
diff = diff[:20000]  


# 2. Ask the AI to review it (using curl, as in GitHub's own docs)
request_body = json.dumps({
    "model": "openai/gpt-4.1-mini",
    "messages": [
        {"role": "system", "content":
            "You are a code reviewer. Point out bugs, security problems "
            "and missing tests in this diff. Be short and specific, "
            "mention file names. If it looks fine, say so."},
        {"role": "user", "content": diff},
    ],
})

result = subprocess.run(
    [
        "curl", "-sS", "-L", "-X", "POST",
        "https://models.github.ai/inference/chat/completions",
        "-H", "Accept: application/vnd.github+json",
        "-H", f"Authorization: Bearer {TOKEN}",
        "-H", "X-GitHub-Api-Version: 2022-11-28",
        "-H", "Content-Type: application/json",
        "-d", request_body,
    ],
    capture_output=True,
    text=True,
)
reply = result.stdout

print("Diff length:", len(diff))
print("AI raw reply:", repr(reply[:500]))
if result.stderr:
    print("curl error:", result.stderr)

review = json.loads(reply)["choices"][0]["message"]["content"]


call(
    f"https://api.github.com/repos/{REPO}/issues/{PR}/comments",
    {"body": "## 🤖 PR Review\n\n" + review},
)
print("Ta Da!")