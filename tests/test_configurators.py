"""Mocked API tests for Radarr, Sonarr, Prowlarr, qBittorrent, Jellyfin & hardlinks."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx
from rich.console import Console

from arr_installer.configurators.jellyfin import configure_jellyfin
from arr_installer.configurators.prowlarr import configure_prowlarr
from arr_installer.configurators.qbittorrent import (
    configure_qbittorrent,
    update_qbittorrent_conf_credentials,
)
from arr_installer.configurators.radarr import configure_radarr
from arr_installer.configurators.sonarr import configure_sonarr
from arr_installer.models import IndexerSpec, RuntimeSecrets, StackState
from arr_installer.verify import check_hardlink_and_atomic_move


def _write_arr_xml(config_dir: Path, app: str, key: str) -> None:
    d = config_dir / app
    d.mkdir(parents=True, exist_ok=True)
    (d / "config.xml").write_text(
        f"<Config><ApiKey>{key}</ApiKey></Config>\n", encoding="utf-8"
    )


def test_radarr_sonarr_and_prowlarr_configurators(tmp_path: Path) -> None:
    _write_arr_xml(tmp_path, "radarr", "radarr_key")
    _write_arr_xml(tmp_path, "sonarr", "sonarr_key")
    _write_arr_xml(tmp_path, "prowlarr", "prowlarr_key")

    recorded: list[tuple[str, str, Any]] = []

    def arr_handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        method = request.method
        body = json.loads(request.content.decode()) if request.content else None
        recorded.append((method, path, body))

        if path.endswith("/rootfolder") and method == "GET":
            return httpx.Response(200, json=[])
        if path.endswith("/qualityprofile") and method == "GET":
            return httpx.Response(200, json=[{"id": 1, "name": "Standard"}])
        if path.endswith("/metadataprofile") and method == "GET":
            return httpx.Response(200, json=[{"id": 1, "name": "Standard"}])
        if path.endswith("/config/host") and method == "GET":
            return httpx.Response(
                200,
                json={
                    "id": 1,
                    "authenticationMethod": "none",
                    "authenticationRequired": "enabled",
                    "username": "",
                    "password": "",
                    "passwordConfirmation": "",
                },
            )
        if path.endswith("/config/mediamanagement") and method == "GET":
            return httpx.Response(
                200,
                json={
                    "id": 1,
                    "copyUsingHardlinks": False,
                    "downloadPropersAndRepacks": "preferAndUpgrade",
                    "enableMediaInfo": False,
                    "createEmptyMovieFolders": True,
                    "createEmptySeriesFolders": True,
                    "createEmptyArtistFolders": True,
                    "deleteEmptyFolders": False,
                },
            )
        if path.endswith("/config/naming") and method == "GET":
            return httpx.Response(
                200,
                json={
                    "id": 1,
                    "renameMovies": False,
                    "renameEpisodes": False,
                    "renameTracks": False,
                    "replaceIllegalCharacters": False,
                    "colonReplacementFormat": "delete",
                    "multiEpisodeStyle": 0,
                    "standardMovieFormat": "",
                    "movieFolderFormat": "",
                    "standardEpisodeFormat": "",
                    "dailyEpisodeFormat": "",
                    "animeEpisodeFormat": "",
                    "seriesFolderFormat": "",
                    "seasonFolderFormat": "",
                    "specialsFolderFormat": "",
                    "standardTrackFormat": "",
                    "multiDiscTrackFormat": "",
                    "artistFolderFormat": "",
                },
            )
        if path.endswith("/downloadclient") and method == "GET":
            return httpx.Response(200, json=[])
        if path.endswith("/downloadclient/schema") and method == "GET":
            return httpx.Response(
                200,
                json=[
                    {
                        "implementation": "QBittorrent",
                        "name": "",
                        "fields": [
                            {"name": "host", "value": "localhost"},
                            {"name": "port", "value": 8080},
                            {"name": "useSsl", "value": False},
                            {"name": "username", "value": ""},
                            {"name": "password", "value": ""},
                            {"name": "movieCategory", "value": ""},
                            {"name": "tvCategory", "value": ""},
                            {"name": "musicCategory", "value": ""},
                        ],
                    },
                ],
            )
        if path.endswith("/appprofile") and method == "GET":
            return httpx.Response(200, json=[{"id": 1, "name": "Standard"}])
        if path.endswith("/indexer") and method == "GET":
            return httpx.Response(200, json=[])
        if path.endswith("/indexer/schema") and method == "GET":
            return httpx.Response(
                200,
                json=[
                    {
                        "name": "Generic Torznab",
                        "implementation": "Torznab",
                        "protocol": "torrent",
                        "appProfileId": 0,
                        "indexerUrls": [""],
                        "fields": [
                            {"name": "baseUrl", "value": None},
                            {"name": "apiPath", "value": "/api"},
                            {"name": "apiKey", "value": None},
                        ],
                    },
                    {
                        "name": "YTS",
                        "implementation": "Cardigann",
                        "protocol": "torrent",
                        "appProfileId": 0,
                        "indexerUrls": ["https://yts.pw/"],
                        "fields": [
                            {"name": "baseUrl", "value": None},
                        ],
                    },
                ],
            )
        if path.endswith("/applications") and method == "GET":
            return httpx.Response(
                200,
                json=[{"id": 99, "implementation": "Sonarr", "name": "Sonarr"}],
            )
        if path.endswith("/applications/schema") and method == "GET":
            return httpx.Response(
                200,
                json=[
                    {
                        "implementation": impl,
                        "name": impl,
                        "fields": [
                            {"name": "prowlarrUrl", "value": ""},
                            {"name": "baseUrl", "value": ""},
                            {"name": "apiKey", "value": ""},
                        ],
                    }
                    for impl in ("Radarr", "Sonarr")
                ],
            )
        return httpx.Response(200, json=body or {"id": 1})

    client = httpx.Client(transport=httpx.MockTransport(arr_handler))
    console = Console(quiet=True)

    r_key = configure_radarr(
        qbittorrent_creds=("testuser", "SuperPassword123"),
        admin_creds=("testuser", "SuperPassword123"),
        console=console,
        config_dir=tmp_path,
        client=client,
        skip_wait=True,
    )
    s_key = configure_sonarr(
        qbittorrent_creds=("testuser", "SuperPassword123"),
        admin_creds=("testuser", "SuperPassword123"),
        console=console,
        config_dir=tmp_path,
        client=client,
        skip_wait=True,
    )
    assert (r_key, s_key) == ("radarr_key", "sonarr_key")

    configure_prowlarr(
        arr_api_keys={"radarr": r_key},
        removed_apps=["sonarr"],
        admin_creds=("testuser", "SuperPassword123"),
        indexers=[
            IndexerSpec(
                schema_name="Generic Torznab",
                display_name="MyTracker",
                protocol="torrent",
                api_key="tracker_api_key_xyz",
                base_url="https://tracker.example",
            ),
            IndexerSpec(
                schema_name="YTS",
                display_name="YTS",
                protocol="torrent",
            ),
        ],
        console=console,
        config_dir=tmp_path,
        client=client,
        skip_wait=True,
    )

    # Verify indexers were registered with appProfileId=1, API key, default URL & sync triggered
    idx_posts = [b for m, p, b in recorded if m == "POST" and p.endswith("/indexer")]
    assert len(idx_posts) == 2
    tracker_post = next(b for b in idx_posts if b["name"] == "MyTracker")
    assert tracker_post["appProfileId"] == 1
    assert any(f["name"] == "apiKey" and f["value"] == "tracker_api_key_xyz" for f in tracker_post["fields"])
    assert any(f["name"] == "baseUrl" and f["value"] == "https://tracker.example" for f in tracker_post["fields"])
    yts_post = next(b for b in idx_posts if b["name"] == "YTS")
    assert any(f["name"] == "baseUrl" and f["value"] == "https://yts.pw/" for f in yts_post["fields"])
    assert any(
        m == "POST" and p.endswith("/command") and b.get("name") == "ApplicationIndexerSync"
        for m, p, b in recorded
    )

    # Verify host forms auth was enabled across all 3 Servarr apps
    host_puts = [b for m, p, b in recorded if m == "PUT" and "/config/host/" in p]
    assert len(host_puts) == 3
    assert all(
        h["authenticationMethod"] == "forms" and h["username"] == "testuser"
        for h in host_puts
    )

    # Verify qBittorrent is the only download client registered
    dc_posts = [b for m, p, b in recorded if m == "POST" and p.endswith("/downloadclient")]
    assert [d["implementation"] for d in dc_posts] == ["QBittorrent", "QBittorrent"]

    # Verify root folders and that Prowlarr deleted the unticked Sonarr sync entry
    root_posts = [b for m, p, b in recorded if m == "POST" and p.endswith("/rootfolder")]
    assert any(b["path"] == "/data/media/movies" for b in root_posts)
    assert any(b["path"] == "/data/media/tv" for b in root_posts)
    assert any(m == "DELETE" and p.endswith("/applications/99") for m, p, _ in recorded)


def test_qbittorrent_configurator() -> None:
    prefs_written: dict[str, Any] = {}
    cats_created: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        body = request.content.decode()
        if path == "/api/v2/auth/login":
            if "password=TempBootPass" in body:
                return httpx.Response(200, text="Ok.")
            return httpx.Response(200, text="Fails.")
        if path == "/api/v2/app/setPreferences":
            from urllib.parse import parse_qs

            parsed = parse_qs(body)
            prefs_written.update(json.loads(parsed["json"][0]))
            return httpx.Response(200)
        if path == "/api/v2/torrents/categories":
            return httpx.Response(200, json={})
        if path == "/api/v2/torrents/createCategory":
            from urllib.parse import parse_qs

            parsed = parse_qs(body)
            cats_created[parsed["category"][0]] = parsed["savePath"][0]
            return httpx.Response(200)
        return httpx.Response(200)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    user, pwd = configure_qbittorrent(
        RuntimeSecrets(admin_username="testuser", admin_password="SuperPassword123"),
        console=Console(quiet=True),
        client=client,
        skip_wait=True,
        temp_password_override="TempBootPass",
    )
    assert (user, pwd) == ("testuser", "SuperPassword123")
    assert prefs_written["save_path"] == "/data/torrents/complete"
    assert prefs_written["temp_path"] == "/data/torrents/incomplete"
    assert prefs_written["auto_tmm_enabled"] is True
    assert prefs_written["web_ui_username"] == "testuser"
    assert prefs_written["web_ui_password"] == "SuperPassword123"
    assert cats_created == {
        "movies": "/data/torrents/complete/movies",
        "tv": "/data/torrents/complete/tv",
    }


def test_jellyfin_wizard_and_libraries(tmp_path: Path) -> None:
    created_libs: list[str] = []
    keys_items: list[dict[str, str]] = []
    pw_updates: list[dict[str, Any]] = []
    wizard_done = False

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal wizard_done
        path = request.url.path
        if path == "/System/Info/Public":
            return httpx.Response(200, json={"StartupWizardCompleted": wizard_done})
        if path == "/Startup/Complete":
            wizard_done = True
            return httpx.Response(204)
        if path == "/Users/AuthenticateByName":
            return httpx.Response(200, json={"AccessToken": "tok123"})
        if path == "/Auth/Keys" and request.method == "POST":
            keys_items.append({"AppName": "arr-installer", "AccessToken": "jf_api_key_abc"})
            return httpx.Response(204)
        if path == "/Auth/Keys" and request.method == "GET":
            return httpx.Response(200, json={"Items": keys_items})
        if path == "/Users" and request.method == "GET":
            return httpx.Response(
                200,
                json=[{"Id": "u1", "Name": "admin", "Policy": {"IsAdministrator": True}}],
            )
        if path == "/Users/Password" and request.method == "POST":
            pw_updates.append(json.loads(request.content.decode()))
            return httpx.Response(204)
        if path == "/Library/VirtualFolders" and request.method == "GET":
            return httpx.Response(200, json=[])
        if path == "/Library/VirtualFolders" and request.method == "POST":
            created_libs.append(request.url.params["name"])
            return httpx.Response(204)
        return httpx.Response(204)

    api_key_file = tmp_path / ".jellyfin_apikey"
    client = httpx.Client(transport=httpx.MockTransport(handler))
    state = StackState(apps=["radarr", "sonarr", "jellyfin"])

    # 1. First install completes wizard, saves persistent API key, adds libraries
    ok = configure_jellyfin(
        state,
        RuntimeSecrets(admin_username="admin", admin_password="InitialPassword!"),
        console=Console(quiet=True),
        api_key_file=api_key_file,
        client=client,
        skip_wait=True,
    )
    assert ok is True
    assert created_libs == ["Movies", "TV Shows"]
    assert api_key_file.read_text(encoding="utf-8").strip() == "jf_api_key_abc"

    # 2. Re-run with a NEW password updates Jellyfin's password via the saved API key
    ok2 = configure_jellyfin(
        state,
        RuntimeSecrets(admin_username="admin", admin_password="NewPassword999!"),
        console=Console(quiet=True),
        api_key_file=api_key_file,
        client=client,
        skip_wait=True,
    )
    assert ok2 is True
    assert pw_updates == [{"NewPw": "NewPassword999!"}]


def test_qbittorrent_conf_pbkdf2_reset() -> None:
    sample_v5 = (
        "[Preferences]\n"
        "General\\Locale=en\n\n"
        "[WebUI]\n"
        "Address=*\n"
        'Password_PBKDF2="@ByteArray(old:hash)"\n'
        "Port=8081\n"
    )
    updated = update_qbittorrent_conf_credentials(
        sample_v5, "testuser", "NewPass123!", salt=b"0123456789abcdef"
    )
    assert "Username=testuser\n" in updated
    assert 'Password_PBKDF2="@ByteArray(' in updated
    assert "old:hash" not in updated
    assert "Port=8081\n" in updated


def test_hardlink_and_atomic_move_local(tmp_path: Path) -> None:
    hardlink_ok, atomic_ok, note = check_hardlink_and_atomic_move(tmp_path)
    assert hardlink_ok is True
    assert atomic_ok is True
    assert note is None
