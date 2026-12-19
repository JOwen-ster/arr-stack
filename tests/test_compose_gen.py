"""Tests for Docker Compose & Recyclarr Jinja2 template rendering."""

import yaml

from arr_installer.docker.compose import (
    render_compose_yaml,
    render_env_file,
    render_recyclarr_yaml,
)
from arr_installer.models import StackState, StorageConfig


def test_compose_unified_mounts_and_gpu_passthrough() -> None:
    state = StackState(
        apps=[
            "radarr",
            "sonarr",
            "prowlarr",
            "qbittorrent",
            "jellyfin",
            "recyclarr",
        ],
        storage=StorageConfig(mode="local", local_path="/home/testuser/ARR"),
        puid=1000,
        pgid=1000,
        timezone="Etc/UTC",
        jellyfin_hw_transcoding=True,
        render_gid=991,
        video_gid=44,
    )
    rendered = render_compose_yaml(state)
    doc = yaml.safe_load(rendered)

    services = doc["services"]
    assert set(services.keys()) == {
        "radarr",
        "sonarr",
        "prowlarr",
        "qbittorrent",
        "jellyfin",
        "recyclarr",
    }
    # Unified /data mount enforced on all media/download containers
    for name in ("radarr", "sonarr", "qbittorrent"):
        assert "${MEDIA_ROOT}:/data" in services[name]["volumes"]
    assert "8081:8081" in services["qbittorrent"]["ports"]
    assert "WEBUI_PORT=8081" in services["qbittorrent"]["environment"]
    assert "${MEDIA_ROOT}/media:/data/media" in services["jellyfin"]["volumes"]
    assert "8096:8096" in services["jellyfin"]["ports"]
    assert "/dev/dri:/dev/dri" in services["jellyfin"]["devices"]
    assert "991" in services["jellyfin"]["group_add"]
    assert "44" in services["jellyfin"]["group_add"]

    env_text = render_env_file(state)
    assert "MEDIA_ROOT=/home/testuser/ARR" in env_text


def test_recyclarr_yaml_presets() -> None:
    state = StackState(
        apps=["radarr", "sonarr", "recyclarr"],
        recyclarr_preset="both",
    )
    text = render_recyclarr_yaml(state)
    assert "d1d67249d3890e49bc12e275d989a7e9" in text  # Radarr HD Bluray + WEB
    assert "64fb5f9858489bdac2af690e27c8f42f" in text  # Radarr UHD Bluray + WEB
    assert "72dae194fc92bf828f32cde7744e51a1" in text  # Sonarr WEB-1080p
    assert "d1498e7d189fbe6c7110ceaabb7473e6" in text  # Sonarr WEB-2160p
    assert "!secret radarr_api_key" in text
    assert "!secret sonarr_api_key" in text
