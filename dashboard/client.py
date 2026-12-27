"""Server-side access to fixed aggregate endpoints."""

import os
from typing import Any

import httpx
from pydantic import TypeAdapter

from medishield.api import (
    ErrorResponse, Filters, Health, Options, Overview, PipelineStage, Policy, ReleasedCount,
)


class ApiError(Exception):
    """Operator-independent message suitable for display."""


class InvalidQuery(ApiError):
    """Only raised for a recognized, sanitized API validation rejection."""


_MODELS = {
    "health": Health,
    "overview": Overview,
    "pipeline/summary": list[PipelineStage],
    "research/options": Options,
    "research/featured": ReleasedCount,
    "research/query": ReleasedCount,
    "privacy/policy": Policy,
}
_CONTRACTS = {route: TypeAdapter(model) for route, model in _MODELS.items()}


class ClinicalAPI:
    def __init__(self, transport: httpx.BaseTransport | None = None) -> None:
        self.base = os.environ.get("MEDISHIELD_API_URL", "http://127.0.0.1:8000").rstrip("/")
        self.transport = transport

    def get(self, route: str) -> Any:
        if route not in _CONTRACTS or route == "research/query":
            raise ApiError("Unsupported API operation.")
        return self._request(route)

    def query(self, filters: dict) -> ReleasedCount:
        return self._request("research/query", filters)

    def _request(self, route: str, filters: dict | None = None) -> Any:
        try:
            with httpx.Client(
                base_url=self.base + "/api/v1/", trust_env=False,
                transport=self.transport, timeout=httpx.Timeout(12, connect=2),
            ) as client:
                response = client.get(route) if filters is None else client.post(route, json=filters)
            if response.status_code == 422:
                error = ErrorResponse.model_validate_json(response.content, strict=True)
                if error.error == "Invalid request.":
                    raise InvalidQuery(error.error)
            if response.status_code == 503:
                raise ApiError("Protected data is unavailable. Ask the operator to check the snapshot.")
            if response.status_code != 200:
                raise ApiError("The API could not complete the request. Please try again.")
            data = _CONTRACTS[route].validate_json(response.content, strict=True, extra="forbid")
            if isinstance(data, ReleasedCount) and data.suppressed != (data.count is None):
                raise ApiError("The API returned an inconsistent release.")
            return data
        except httpx.TimeoutException:
            raise ApiError("The API timed out. Please try again.") from None
        except (httpx.HTTPError, httpx.InvalidURL, ValueError, UnicodeError):
            raise ApiError("Unable to verify the API response. Check the local service.") from None

