"""Submit one digest-approved Gemini Decision 2 payload using an explicit Cloud project."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import urllib.request
from .judge import export, encode


def submit(data, project, token):
    if not re.fullmatch(r"[a-z][a-z0-9-]{4,28}[a-z0-9]", project):
        raise ValueError("Cloud project ID required")
    body = json.loads(data)
    q = body["questions"]
    prompts = [q[f"q{i}"]["instructions"] for i in range(len(q))]
    expected = export(prompts)
    if not isinstance(body["input"], str) or len(data) > 200000:
        raise ValueError(
            "Supply text in input and keep the request within 200,000 bytes."
        )
    expected["input"] = body["input"]
    if encode(expected) != data:
        raise ValueError(
            "The request differs from the expected Decision 2 format. Regenerate it before submitting."
        )
    url = f"https://aiplatform.googleapis.com/v1beta1/projects/{project}/locations/global/decisions"
    headers = {
        "Authorization": "Bearer " + token,
        "X-Goog-User-Project": project,
        "Content-Type": "application/json",
    }
    with urllib.request.urlopen(
        urllib.request.Request(url, data, headers), timeout=60
    ) as r:
        response = json.load(r)
    if response["answers"].keys() != q.keys():
        raise ValueError("The answer IDs do not match the questions sent to Vertex.")
    return response


def main():
    p = argparse.ArgumentParser()
    p.add_argument("request", type=Path)
    p.add_argument("--project", required=True)
    p.add_argument("--sha256", required=True)
    a = p.parse_args()
    data = a.request.read_bytes()
    dest = a.request.with_suffix(".answer")
    if (
        dest.exists()
        or hashlib.sha256(data).hexdigest() != a.sha256
        or a.request.name != a.sha256 + ".request"
    ):
        raise ValueError(
            "Check the filename and SHA-256 digest. Choose a fresh directory if an answer already exists."
        )
    import google.auth
    from google.auth.transport.requests import Request

    credentials, _ = google.auth.default(
        scopes=["https://www.googleapis.com/auth/cloud-platform"]
    )
    credentials.refresh(Request())
    response = submit(data, a.project, credentials.token)
    with dest.open("xb") as f:
        f.write(encode(response))
    print(response.get("usage", {}))


if __name__ == "__main__":
    main()
