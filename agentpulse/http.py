import json, time, urllib.request, urllib.error

UA = "agentpulse/0.1 (+https://github.com/Emart29/agentpulse)"


def post_json(url, body):
    """POST a JSON body and read the JSON answer, with the same retries as get_json."""
    return get_json(url, body=body)


def get_json(url, timeout=60, retries=4, body=None):
    """GET a JSON document, retrying on rate limits and transient errors."""
    headers = {"user-agent": UA, "accept": "application/json"}
    data = None
    if body is not None:
        data, headers["content-type"] = json.dumps(body).encode(), "application/json"
    delay = 2.0
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, data=data, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or attempt == retries - 1:
                raise
        except (urllib.error.URLError, TimeoutError):
            if attempt == retries - 1:
                raise
        time.sleep(delay)
        delay *= 2
