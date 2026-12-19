"""Shared idempotent REST API client for Radarr and Sonarr."""

from __future__ import annotations

from typing import Any

import httpx


class ArrApiClient:
    """Thin idempotent client for Servarr REST APIs (v3 / v1)."""

    def __init__(
        self,
        base_url: str,
        api_key: str,
        *,
        api_version: str = "v3",
        client: httpx.Client | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_version = api_version
        self._own_client = client is None
        self._client = client or httpx.Client(
            timeout=65.0,
            headers={"X-Api-Key": api_key},
        )
        self._headers = {"X-Api-Key": api_key}

    def close(self) -> None:
        if self._own_client:
            self._client.close()

    def __enter__(self) -> ArrApiClient:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def _url(self, endpoint: str) -> str:
        return f"{self.base_url}/api/{self.api_version}/{endpoint.lstrip('/')}"

    def get(self, endpoint: str) -> Any:
        resp = self._client.get(self._url(endpoint), headers=self._headers)
        resp.raise_for_status()
        return resp.json()

    def post(self, endpoint: str, payload: dict[str, Any]) -> Any:
        resp = self._client.post(
            self._url(endpoint), json=payload, headers=self._headers
        )
        resp.raise_for_status()
        return resp.json() if resp.content else None

    def put(self, endpoint: str, payload: dict[str, Any]) -> Any:
        resp = self._client.put(
            self._url(endpoint), json=payload, headers=self._headers
        )
        resp.raise_for_status()
        return resp.json() if resp.content else None

    def delete(self, endpoint: str) -> None:
        resp = self._client.delete(self._url(endpoint), headers=self._headers)
        resp.raise_for_status()

    def ensure_root_folder(self, path: str) -> None:
        """Create root folder if not already present."""
        existing = self.get("rootfolder")
        normalized = path.rstrip("/")
        for folder in existing:
            if str(folder.get("path", "")).rstrip("/") == normalized:
                return

        self.post("rootfolder", {"path": normalized})

    def update_config_resource(
        self,
        resource: str,
        updates: dict[str, Any],
    ) -> dict[str, Any]:
        """GET -> merge known keys -> PUT for a Servarr config resource."""
        current = self.get(f"config/{resource}")
        merged = dict(current)
        for key, value in updates.items():
            if key in current:
                merged[key] = value
        res_id = merged.get("id", 1)
        return self.put(f"config/{resource}/{res_id}", merged)

    def configure_host_auth(self, username: str, password: str) -> None:
        """Enable Forms authentication with unified admin credentials."""
        if not username or not password:
            return
        self.update_config_resource(
            "host",
            {
                "authenticationMethod": "forms",
                "authenticationRequired": "enabled",
                "username": username,
                "password": password,
                "passwordConfirmation": password,
            },
        )

    def _upsert_download_client(
        self,
        *,
        implementation: str,
        display_name: str,
        priority: int,
        field_overrides: dict[str, Any],
    ) -> None:
        existing_clients = self.get("downloadclient")
        existing = next(
            (c for c in existing_clients if c.get("implementation") == implementation),
            None,
        )

        if existing is not None:
            payload = dict(existing)
        else:
            schemas = self.get("downloadclient/schema")
            schema = next(
                (s for s in schemas if s.get("implementation") == implementation),
                None,
            )
            if schema is None:
                raise RuntimeError(
                    f"Could not locate {implementation} schema in downloadclient/schema"
                )
            payload = dict(schema)

        payload["name"] = display_name
        payload["enable"] = True
        payload["priority"] = priority

        updated_fields = []
        for field_obj in payload.get("fields", []):
            item = dict(field_obj)
            fname = item.get("name")
            if fname in field_overrides:
                item["value"] = field_overrides[fname]
            updated_fields.append(item)
        payload["fields"] = updated_fields

        if existing is not None:
            self.put(f"downloadclient/{existing['id']}", payload)
        else:
            self.post("downloadclient", payload)

    def ensure_qbittorrent_client(
        self,
        *,
        username: str,
        password: str,
        category_field: str,
        category_value: str,
        host: str = "qbittorrent",
        port: int = 8081,
    ) -> None:
        """Create or update qBittorrent as a download client using the app's own schema."""
        self._upsert_download_client(
            implementation="QBittorrent",
            display_name="qBittorrent",
            priority=1,
            field_overrides={
                "host": host,
                "port": port,
                "useSsl": False,
                "urlBase": "",
                "username": username,
                "password": password,
                category_field: category_value,
            },
        )
