import os
import json
import urllib.request
import time

# Values passed in from the workflow
TOKEN = os.environ["GITHUB_TOKEN"]          # GitHub's automatic password
GEMINI_KEY = os.environ["GEMINI_API_KEY"]   # your free Gemini key
MODEL = os.environ["MODEL"]
REPO = os.environ["REPO"]
PR = os.environ["PR_NUMBER"]


def send(url, key, data=None, accept="application/json"):
    """Send a request. GET if no data, POST if data.
    Retries up to 3 times if the server is busy."""
    req = urllib.request.Request(url, method="POST" if data else "GET")
    req.add_header("Authorization", f"Bearer {key}")
    req.add_header("Accept", accept)
    if data:
        req.data = json.dumps(data).encode()
        req.add_header("Content-Type", "application/json")

    for attempt in range(3):
        try:
            with urllib.request.urlopen(req) as response:
                return response.read().decode()
        except urllib.error.HTTPError as e:
            busy = e.code in (429, 500, 503)
            if busy and attempt < 2:
                print(f"Server busy ({e.code}), retrying in 20 seconds...")
                time.sleep(20)
            else:
                print(f"Request to {url} failed with {e.code}:")
                print(e.read().decode())
                raise


# 1. Get the PR's changes from GitHub
diff = send(
    f"https://api.github.com/repos/{REPO}/pulls/{PR}",
    TOKEN,
    accept="application/vnd.github.diff",
)
diff = diff[:20000]

# 2. Ask Gemini to review it
reply = send(
    "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
    GEMINI_KEY,
    {
        "model": "gemini-flash-lite-latest",
        "messages": [
            {"role": "system", "content":
                "You are a code reviewer. Point out bugs, security problems "
                "and missing tests in this diff. Be short and specific, "
                "mention file names. If it looks fine, say so."},
            {"role": "user", "content": diff},
        ],
    },
)
review = json.loads(reply)["choices"][0]["message"]["content"]

# 3. Post the review as a comment on the PR
send(
    f"https://api.github.com/repos/{REPO}/issues/{PR}/comments",
    TOKEN,
    {"body": "## 🤖 PR Review\n\n" + review},
    accept="application/vnd.github+json",
)
print("Ta Da!")