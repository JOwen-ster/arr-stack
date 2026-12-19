"""State persistence and migration diff calculation."""

from __future__ import annotations

import json
from pathlib import Path

from arr_installer.constants import STATE_FILE
from arr_installer.models import StackState, StateDiff


def load_state(path: Path = STATE_FILE) -> StackState | None:
    """Load persisted stack state if it exists."""
    if not path.exists():
        return None
    raw = json.loads(path.read_text(encoding="utf-8"))
    return StackState.from_dict(raw)


def save_state(state: StackState, path: Path = STATE_FILE) -> None:
    """Atomically write stack state JSON to disk."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(".json.tmp")
    tmp_path.write_text(
        json.dumps(state.to_dict(), indent=2, sort_keys=False) + "\n",
        encoding="utf-8",
    )
    tmp_path.replace(path)


def diff_states(old: StackState | None, new: StackState) -> StateDiff:
    """Compute a structured diff between previous and desired stack states."""
    if old is None:
        return StateDiff(
            is_first_install=True,
            added_apps=list(new.apps),
            removed_apps=[],
            storage_changed=False,
            old_media_root=None,
            new_media_root=new.storage.media_root,
            nas_mount_changed=(new.storage.mode == "nas"),
            recyclarr_preset_changed=False,
            vpn_changed=new.vpn.enabled,
        )

    old_set = set(old.apps)
    new_set = set(new.apps)
    added = [app for app in new.apps if app not in old_set]
    removed = [app for app in old.apps if app not in new_set]

    storage_changed = (
        old.storage.mode != new.storage.mode
        or old.storage.media_root != new.storage.media_root
    )
    nas_mount_changed = (
        old.storage.mode != new.storage.mode
        or old.storage.nas != new.storage.nas
    )
    recyclarr_preset_changed = old.recyclarr_preset != new.recyclarr_preset
    vpn_changed = old.vpn != new.vpn

    return StateDiff(
        is_first_install=False,
        added_apps=added,
        removed_apps=removed,
        storage_changed=storage_changed,
        old_media_root=old.storage.media_root,
        new_media_root=new.storage.media_root,
        nas_mount_changed=nas_mount_changed,
        recyclarr_preset_changed=recyclarr_preset_changed,
        vpn_changed=vpn_changed,
    )


def qbittorrent_routing_changed(old: StackState | None, new: StackState) -> bool:
    """True when an installed qBittorrent moves into or out of the Gluetun VPN.

    Radarr/Sonarr must then be re-pointed (qbittorrent:8081 <-> gluetun:8081), which needs the
    admin password because qBittorrent can only be reconfigured after logging in.
    """
    if old is None or "qbittorrent" not in old.apps or "qbittorrent" not in new.apps:
        return False
    return old.vpn.routes_app("qbittorrent") != new.vpn.routes_app("qbittorrent")
