"""Modular registry of supported *arr stack applications."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AppDefinition:
    """Declarative metadata for a containerised app in the *arr stack."""

    id: str
    name: str
    description: str
    image: str
    port: int | None
    default_selected: bool = True
    category: str = "media"
    health_path: str = "/ping"
    internal_url: str = ""


APP_REGISTRY: dict[str, AppDefinition] = {
    "radarr": AppDefinition(
        id="radarr",
        name="Radarr",
        description="Movie collection manager & downloader automation",
        image="lscr.io/linuxserver/radarr:latest",
        port=7878,
        default_selected=True,
        category="arr",
        health_path="/ping",
        internal_url="http://radarr:7878",
    ),
    "sonarr": AppDefinition(
        id="sonarr",
        name="Sonarr",
        description="TV series collection manager & downloader automation",
        image="lscr.io/linuxserver/sonarr:latest",
        port=8989,
        default_selected=True,
        category="arr",
        health_path="/ping",
        internal_url="http://sonarr:8989",
    ),
    "prowlarr": AppDefinition(
        id="prowlarr",
        name="Prowlarr",
        description="Central indexer manager syncing to Radarr & Sonarr",
        image="lscr.io/linuxserver/prowlarr:latest",
        port=9696,
        default_selected=True,
        category="indexer",
        health_path="/ping",
        internal_url="http://prowlarr:9696",
    ),
    "qbittorrent": AppDefinition(
        id="qbittorrent",
        name="qBittorrent",
        description="Torrent download client (port 8081)",
        image="lscr.io/linuxserver/qbittorrent:latest",
        port=8081,
        default_selected=True,
        category="downloader",
        health_path="/",
        internal_url="http://qbittorrent:8081",
    ),
    "jellyfin": AppDefinition(
        id="jellyfin",
        name="Jellyfin",
        description="Open-source media server with hardware transcoding (/dev/dri)",
        image="lscr.io/linuxserver/jellyfin:latest",
        port=8096,
        default_selected=True,
        category="player",
        health_path="/health",
        internal_url="http://jellyfin:8096",
    ),
    "recyclarr": AppDefinition(
        id="recyclarr",
        name="Recyclarr",
        description="Official TRaSH Guides sync tool (Quality Profiles & Custom Formats)",
        image="ghcr.io/recyclarr/recyclarr:8",
        port=None,
        default_selected=True,
        category="utility",
        health_path="",
        internal_url="",
    ),
    "seerr": AppDefinition(
        id="seerr",
        name="Seerr",
        description="Netflix-style media request portal (Jellyseerr successor) for Jellyfin & *arr",
        image="ghcr.io/seerr-team/seerr:latest",
        port=5055,
        default_selected=False,
        category="player",
        health_path="/api/v1/status",
        internal_url="http://seerr:5055",
    ),
    "gluetun": AppDefinition(
        id="gluetun",
        name="Gluetun VPN",
        description="VPN client & firewall kill-switch container (WireGuard / OpenVPN)",
        image="qmcgaw/gluetun:latest",
        port=None,
        default_selected=False,
        category="vpn",
        health_path="",
        internal_url="",
    ),
}

APP_ORDER: list[str] = [k for k, v in APP_REGISTRY.items() if v.category != "vpn"]
