"""Standard-library client for the local detector service."""

import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from urllib.parse import quote


class ServiceClient:
    def __init__(self, base_url: str, token: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.token = token

    def detect(self, passage: str) -> tuple[int, dict]:
        body = json.dumps({"passage": passage}, ensure_ascii=False).encode("utf-8")
        request = Request(
            self.base_url + "/v1/detect",
            data=body,
            headers={
                "Authorization": f"Bearer {self.token}",
                "Content-Type": "application/json",
                "Content-Length": str(len(body)),
            },
            method="POST",
        )
        return self._request(request)

    def audit(self, limit: int = 100, account_id: str | None = None) -> tuple[int, dict]:
        query = f"?limit={limit}"
        if account_id:
            query += f"&account_id={quote(account_id)}"
        request = Request(
            self.base_url + "/v1/audit/requests" + query,
            headers={"Authorization": f"Bearer {self.token}"},
            method="GET",
        )
        return self._request(request)

    def health(self) -> tuple[int, dict]:
        request = Request(self.base_url + "/v1/health", method="GET")
        return self._request(request)

    @staticmethod
    def _request(request: Request) -> tuple[int, dict]:
        try:
            with urlopen(request, timeout=30) as response:
                status = response.status
                payload = json.loads(response.read().decode("utf-8"))
                return status, payload
        except HTTPError as error:
            payload = json.loads(error.read().decode("utf-8"))
            return error.code, payload
        except URLError as error:
            return 503, {"error": str(error.reason)}
