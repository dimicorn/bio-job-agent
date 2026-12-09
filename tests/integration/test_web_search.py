import argparse
import json
from datetime import UTC, datetime, timedelta

import httpx

from app.cli import _filters, _select
from app.pipeline.add import add
from app.pipeline.discover import discover
from app.pipeline.web_search import discover_web_jobs
from app.runlog import run
from app.settings import Settings
from app.store import list_jobs


def test_web_discovery_uses_the_reviewed_feed_origin_and_filters(
    monkeypatch, tmp_path, conn, profile, sources
):
    source = sources[0].model_copy(update={"adapter": "lever", "board": "example"})
    ats_url = "https://jobs.lever.co/example"
    linkedin_url = "https://uk.linkedin.com/jobs/view/example-role-1234?trk=alert"
    now = datetime.now(UTC)
    urls = [
        f"{ats_url}/recent",
        f"{ats_url}/recent?source=search",
        f"{ats_url}/stale",
        f"{ats_url}/outside",
        f"{ats_url}/manual",
        "https://jobs.lever.co/unchecked/recent",
        linkedin_url,
    ]
    cfg = Settings()
    cfg.search.web_search = True
    cfg.analyst.backend = "openai"
    cfg.analyst.base_url = "https://api.deepseek.com/v1"
    cfg.analyst.model = "deepseek-v4-pro"
    cfg.analyst.api_key_env = "TEST_SEARCH_API_KEY"
    monkeypatch.setenv("TEST_SEARCH_API_KEY", "test-token")
    calls = []

    def search(url, *, headers, json, timeout):
        assert url == "https://api.deepseek.com/responses"
        assert headers == {"Authorization": "Bearer test-token"}
        assert json["model"] == cfg.analyst.model
        assert json["tools"] == [{"type": "web_search"}]
        assert timeout == cfg.analyst.timeout
        return response

    response = httpx.Response(
        200,
        json={
            "status": "completed",
            "output": [
                {
                    "type": "message",
                    "content": [{"type": "output_text", "text": "I will search for UK vacancies."}],
                },
                {"type": "web_search_call", "status": "completed"},
                {
                    "type": "message",
                    "content": [
                        {
                            "type": "output_text",
                            "text": "Here are the leads.\n```json\n"
                            + json.dumps({"urls": urls})
                            + "\n```\nPlease verify availability.",
                        }
                    ],
                },
            ],
        },
    )

    def posting(token, *, location="London", age=0):
        return {
            "id": token,
            "text": f"Principal Scientist {token}",
            "categories": {"location": location},
            "descriptionPlain": f"Scientific research in drug discovery for {token}.",
            "hostedUrl": f"{ats_url}/{token}",
            "applyUrl": f"{ats_url}/{token}/apply",
            "createdAt": int((now - timedelta(days=age)).timestamp() * 1000),
        }

    postings = {
        "recent": posting("recent"),
        "stale": posting("stale", age=30),
        "outside": posting("outside", location="Boston, Massachusetts"),
        "manual": posting("manual"),
    }

    def ats(request):
        assert request.url.host == "api.lever.co"
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nAllow: /")
        token = request.url.path.rsplit("/", 1)[-1]
        assert request.url.path.startswith("/v0/postings/example")
        calls.append(token)
        if token == "example":
            return httpx.Response(200, json=[postings["recent"]])
        return httpx.Response(200, json=postings[token])

    def no_pause(_):
        pass

    monkeypatch.setattr(httpx, "post", search)
    transport = httpx.MockTransport(ats)
    manual = add(conn, f"{ats_url}/manual", [source], transport=transport, pause=no_pause)
    calls.clear()
    with run("sync", tmp_path) as summary:
        rows = discover_web_jobs(cfg, conn, profile, [source], transport=transport, pause=no_pause)

    assert calls == ["recent", "stale", "outside", "manual"]
    assert rows[0]["accepted"] == 3
    assert summary["sources"][0]["manual_leads"] == ["https://www.linkedin.com/jobs/view/1234/"]
    assert (
        conn.execute("SELECT disposition FROM raw_postings WHERE external_id='outside'").fetchone()[
            0
        ]
        == "geography"
    )

    jobs = {job["external_id"]: job for job in list_jobs(conn, profile, [source], cfg)}
    manual_row = next(job for job in jobs.values() if job["id"] == manual["job_id"])
    assert set(jobs) == {"recent", manual_row["external_id"]}
    assert manual_row["added_by_link"]
    assert {origin["adapter"] for origin in manual_row["origins"]} == {"link", "lever"}
    recent = jobs["recent"]
    assert not recent["added_by_link"]
    assert [origin["source_id"] for origin in recent["origins"]] == [source.id]
    parser = argparse.ArgumentParser()
    _filters(parser, review=True)
    args = parser.parse_args([])
    assert _select([{**recent, "score": 50}], args, review=True, min_score=70) == []
    assert _select([{**recent, "score": 80}], args, review=True, min_score=70)

    discover(conn, profile, [source], transport=transport, pause=no_pause)
    assert [
        (origin["job_id"], origin["source_id"])
        for origin in conn.execute(
            "SELECT job_id,source_id FROM job_sources WHERE external_id='recent'"
        )
    ] == [(recent["id"], source.id)]
