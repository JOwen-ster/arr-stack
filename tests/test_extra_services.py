"""Tests for Seerr compose output and Prowlarr indexer 400 handling."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx
import yaml
from rich.console import Console

from arr_installer.configurators.prowlarr import configure_prowlarr
from arr_installer.docker.compose import render_compose_yaml
from arr_installer.models import IndexerSpec, StackState


def test_compose_includes_seerr() -> None:
    state = StackState(apps=["radarr", "sonarr", "prowlarr", "jellyfin", "seerr"])
    services = yaml.safe_load(render_compose_yaml(state))["services"]

    assert "5055:5055" in services["seerr"]["ports"]
    assert services["seerr"]["init"] is True
    assert "${CONFIG_DIR}/seerr:/app/config" in services["seerr"]["volumes"]


def test_prowlarr_skips_indexer_that_fails_with_400(tmp_path: Path) -> None:
    p_dir = tmp_path / "prowlarr"
    p_dir.mkdir(parents=True)
    (p_dir / "config.xml").write_text("<Config><ApiKey>p_key</ApiKey></Config>", encoding="utf-8")

    indexer_posts: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        body = json.loads(request.content.decode()) if request.content else None
        if (path.endswith("/applications") or path.endswith("/indexer")) and request.method == "GET":
            return httpx.Response(200, json=[])
        if path.endswith("/appprofile"):
            return httpx.Response(200, json=[{"id": 1, "name": "Standard"}])
        if path.endswith("/indexer/schema"):
            return httpx.Response(
                200,
                json=[
                    {
                        "name": name,
                        "implementation": "Cardigann",
                        "indexerUrls": [url],
                        "tags": [],
                        "fields": [{"name": "baseUrl", "value": None}],
                    }
                    for name, url in (("EZTV", "https://eztvx.to/"), ("BlockedSite", "https://blocked.example/"))
                ],
            )
        if path.endswith("/indexer") and request.method == "POST":
            indexer_posts.append(body)
            if body["name"] == "BlockedSite":
                return httpx.Response(
                    400,
                    json=[{"errorMessage": "Unable to access site, blocked by CloudFlare Protection."}],
                )
            return httpx.Response(201, json=body)
        return httpx.Response(200, json=body or {"id": 1})

    configure_prowlarr(
        arr_api_keys={},
        indexers=[
            IndexerSpec(schema_name="EZTV", display_name="EZTV", protocol="torrent"),
            IndexerSpec(schema_name="BlockedSite", display_name="BlockedSite", protocol="torrent"),
        ],
        console=Console(quiet=True),
        config_dir=tmp_path,
        client=httpx.Client(transport=httpx.MockTransport(handler)),
        skip_wait=True,
    )

    eztv = next(b for b in indexer_posts if b["name"] == "EZTV")
    assert any(f["name"] == "baseUrl" and f["value"] == "https://eztvx.to/" for f in eztv["fields"])
    # BlockedSite was tried, retried with forceSave, and skipped without raising
    assert sum(1 for b in indexer_posts if b["name"] == "BlockedSite") == 2
