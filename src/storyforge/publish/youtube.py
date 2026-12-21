"""YouTube upload with ``videos.insert``. Optional extra: ``upload``.

``privacyStatus`` is always sent explicitly (omitted, it defaults to public). The OAuth
refresh token is kept in the OS keyring, never in the run directory. The resumable upload is
retried with backoff on network and 5xx errors.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential

from storyforge.publish.base import PublishResult

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
]
KEYRING_SERVICE = "storyforge-youtube"


def request_body(
    meta: dict[str, Any], *, privacy: str, category_id: str, synthetic: bool, language: str = "en"
) -> dict[str, Any]:
    return {
        "snippet": {
            "title": meta["title"],
            "description": meta["description"],
            "tags": meta["tags"],
            "categoryId": category_id,
            "defaultLanguage": language,
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": False,
            "containsSyntheticMedia": synthetic,
            "embeddable": True,
            "license": "youtube",
        },
    }


def credentials(client_file: Path | None) -> Any:  # pragma: no cover - needs a browser
    try:
        import keyring  # noqa: PLC0415
        from google.auth.transport.requests import Request  # noqa: PLC0415
        from google.oauth2.credentials import Credentials  # noqa: PLC0415
        from google_auth_oauthlib.flow import InstalledAppFlow  # noqa: PLC0415
    except ImportError as e:
        raise RuntimeError("YouTube upload needs the upload extra: uv sync --extra upload") from e
    stored = keyring.get_password(KEYRING_SERVICE, "token")
    creds = Credentials.from_authorized_user_info(json.loads(stored), SCOPES) if stored else None  # type: ignore[no-untyped-call,unused-ignore]
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    if not creds or not creds.valid:
        if client_file is None or not client_file.exists():
            raise RuntimeError("publish.oauth_client_file must point to the OAuth client JSON")
        flow = InstalledAppFlow.from_client_secrets_file(str(client_file), SCOPES)
        creds = flow.run_local_server(port=0)
    keyring.set_password(KEYRING_SERVICE, "token", creds.to_json())
    return creds


def _retryable(e: BaseException) -> bool:
    status = getattr(getattr(e, "resp", None), "status", None)
    return isinstance(e, (ConnectionError, TimeoutError, OSError)) or (
        status is not None and int(status) >= 500
    )


class YouTubePublisher:
    platform = "youtube"

    def __init__(self, *, privacy: str, category_id: str, client_file: Path | None) -> None:
        self.privacy = privacy
        self.category_id = category_id
        self.client_file = client_file

    def prepare(self, video: Path, meta: dict[str, Any], disclosure: dict[str, Any]) -> list[str]:
        problems = []
        if self.privacy != "private":
            problems.append(
                f"privacy is {self.privacy}; the approver reviews in Studio first, "
                "so uploads go up as private"
            )
        if not video.exists():
            problems.append(f"{video} does not exist")
        return problems

    def body(self, meta: dict[str, Any], disclosure: dict[str, Any]) -> dict[str, Any]:
        return request_body(
            meta,
            privacy=self.privacy,
            category_id=self.category_id,
            synthetic=bool(disclosure["contains_synthetic_media"]),
        )

    @retry(
        retry=retry_if_exception(_retryable),
        stop=stop_after_attempt(5),
        wait=wait_exponential(multiplier=2, max=60),
        reraise=True,
    )
    def upload(
        self, video: Path, meta: dict[str, Any], disclosure: dict[str, Any]
    ) -> PublishResult:  # pragma: no cover - live API
        from googleapiclient.discovery import build  # noqa: PLC0415
        from googleapiclient.http import MediaFileUpload  # noqa: PLC0415

        yt = build(
            "youtube", "v3", credentials=credentials(self.client_file), cache_discovery=False
        )
        body = self.body(meta, disclosure)
        media = MediaFileUpload(str(video), mimetype="video/mp4", chunksize=8 << 20, resumable=True)
        req = yt.videos().insert(part="snippet,status", body=body, media_body=media)
        response = None
        while response is None:
            _, response = req.next_chunk()
        vid = response["id"]
        return PublishResult("youtube", "api", vid, f"https://youtube.com/shorts/{vid}", body)

    def status(self, platform_video_id: str) -> dict[str, Any]:  # pragma: no cover - live API
        from googleapiclient.discovery import build  # noqa: PLC0415

        yt = build(
            "youtube", "v3", credentials=credentials(self.client_file), cache_discovery=False
        )
        res = yt.videos().list(part="status,processingDetails", id=platform_video_id).execute()
        items: list[dict[str, Any]] = res.get("items", [])
        return items[0] if items else {}
