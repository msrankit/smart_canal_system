"""Push alerts to an external system (existing water-management / SCADA / SMS gateway).
Set ALERT_WEBHOOK_URL; each alert is POSTed as JSON in a background thread."""
import os
import threading

import requests


def notify(alert):
    url = os.getenv("ALERT_WEBHOOK_URL")
    if not url:
        return

    def _send():
        try:
            requests.post(url, json=alert, timeout=5)
        except requests.RequestException as e:
            print("webhook failed:", e)

    threading.Thread(target=_send, daemon=True).start()
