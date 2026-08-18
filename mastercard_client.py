"""Mastercard transport boundary.

No endpoint or request payload is guessed here. Copy the exact sandbox URLs and
payload from the Mastercard Processing Core "Order a Virtual Card" use-case into
environment/config after your Mastercard Developers project grants access.
"""

from __future__ import annotations

import json
import os
from typing import Any, Dict
from urllib.parse import quote

import requests

from models import OrderRequest


class MastercardClient:
    def __init__(self, timeout_seconds: float = 15.0):
        self.timeout_seconds = timeout_seconds
        self.order_url = os.getenv("MASTERCARD_ORDER_URL")
        self.status_url_template = os.getenv("MASTERCARD_STATUS_URL_TEMPLATE")
        self.consumer_key = os.getenv("MASTERCARD_CONSUMER_KEY")
        self.p12_path = os.getenv("MASTERCARD_P12_PATH")
        self.p12_password = os.getenv("MASTERCARD_P12_PASSWORD")

    def _auth(self):
        missing = [
            name for name, value in {
                "MASTERCARD_CONSUMER_KEY": self.consumer_key,
                "MASTERCARD_P12_PATH": self.p12_path,
                "MASTERCARD_P12_PASSWORD": self.p12_password,
            }.items() if not value
        ]
        if missing:
            raise RuntimeError("Missing Mastercard credentials: " + ", ".join(missing))
        try:
            from oauth1 import authenticationutils
            from oauth1.oauth_ext import OAuth1RSA
        except ImportError as exc:
            raise RuntimeError(
                "Install requirements: pip install -r requirements.txt"
            ) from exc

        signing_key = authenticationutils.load_signing_key(
            self.p12_path, self.p12_password
        )
        return OAuth1RSA(self.consumer_key, signing_key)

    def order_virtual_card(self, shipment_id: str, request: OrderRequest) -> Dict[str, Any]:
        if not self.order_url:
            raise RuntimeError(
                "MASTERCARD_ORDER_URL is unset. Copy the exact sandbox endpoint "
                "from the Mastercard Processing Core Order a Virtual Card page."
            )

        headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "X-Local-Correlation-Id": shipment_id,
        }
        try:
            response = requests.post(
                self.order_url,
                data=json.dumps(request.payload),
                headers=headers,
                auth=self._auth(),
                timeout=self.timeout_seconds,
            )
        except (requests.Timeout, requests.ConnectionError) as exc:
            return {
                "outcome": "unknown",
                "error_message": f"{type(exc).__name__}: provider outcome is ambiguous",
            }

        body = _safe_json(response)
        if 200 <= response.status_code < 300:
            return {
                "outcome": "success",
                "provider_order_id": _first(body, "providerOrderId", "orderId", "id"),
                "virtual_card_reference": _first(
                    body, "virtualCardReference", "cardReference", "cardId"
                ),
                "masked_pan": _first(body, "maskedPan", "maskedPAN"),
                "raw": body,
            }

        return {
            "outcome": "failed",
            "error_code": str(response.status_code),
            "error_message": _first(body, "message", "errorMessage", "error")
            or response.text[:500],
            "raw": body,
        }

    def get_card_status(self, shipment_id: str) -> Dict[str, Any]:
        if not self.status_url_template:
            raise RuntimeError(
                "MASTERCARD_STATUS_URL_TEMPLATE is unset. Copy the exact provider "
                "lookup/status endpoint from the Mastercard docs."
            )
        url = self.status_url_template.format(shipment_id=quote(shipment_id, safe=""))
        try:
            response = requests.get(
                url,
                headers={"Accept": "application/json"},
                auth=self._auth(),
                timeout=self.timeout_seconds,
            )
        except (requests.Timeout, requests.ConnectionError) as exc:
            return {
                "ok": False,
                "error_code": "STATUS_LOOKUP_UNKNOWN",
                "error_message": str(exc),
            }

        body = _safe_json(response)
        if not (200 <= response.status_code < 300):
            return {"ok": False, "error_code": str(response.status_code), "raw": body}

        return {
            "ok": True,
            "status": _first(body, "status", "cardStatus", "state"),
            "provider_order_id": _first(body, "providerOrderId", "orderId", "id"),
            "virtual_card_reference": _first(
                body, "virtualCardReference", "cardReference", "cardId"
            ),
            "masked_pan": _first(body, "maskedPan", "maskedPAN"),
            "raw": body,
        }


def _safe_json(response):
    try:
        return response.json()
    except ValueError:
        return {}


def _first(body: Any, *keys: str):
    if not isinstance(body, dict):
        return None
    for key in keys:
        if body.get(key) is not None:
            return body[key]
    for value in body.values():
        if isinstance(value, dict):
            found = _first(value, *keys)
            if found is not None:
                return found
    return None
