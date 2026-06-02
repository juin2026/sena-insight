import os
import requests
import pandas as pd
from datetime import datetime

try:
    import streamlit as st
    _HAS_STREAMLIT = True
except ImportError:
    _HAS_STREAMLIT = False

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


def _get_secret(key: str) -> str:
    if _HAS_STREAMLIT:
        try:
            return st.secrets[key]
        except Exception:
            pass
    return os.getenv(key, "")


ACCESS_TOKEN = _get_secret("ACCESS_TOKEN")
INSTAGRAM_USER_ID = _get_secret("INSTAGRAM_USER_ID")
BASE_URL = "https://graph.instagram.com/v21.0"

MEDIA_TYPE_KO = {
    "REELS": "릴스",
    "VIDEO": "영상",
    "IMAGE": "이미지",
    "CAROUSEL_ALBUM": "캐러셀",
}

COMMON_FIELDS = ["reach", "likes", "comments", "saved", "shares"]
VIDEO_VIEW_FIELDS = ["views", "plays", "video_views"]


def _get(url: str, params: dict) -> dict:
    resp = requests.get(url, params=params, timeout=30)
    resp.raise_for_status()
    return resp.json()


def _fetch_media_ids(token: str, user_id: str) -> list[dict]:
    ids = []
    url = f"{BASE_URL}/{user_id}/media"
    params = {
        "fields": "id,media_type,timestamp,caption,permalink",
        "access_token": token,
        "limit": 100,
    }
    while True:
        data = _get(url, params)
        ids.extend(data.get("data", []))
        cursor = data.get("paging", {}).get("cursors", {}).get("after")
        if not cursor or not data.get("paging", {}).get("next"):
            break
        params["after"] = cursor
    return ids


def _fetch_insights(media_id: str, media_type: str, token: str) -> dict:
    result = {}
    url = f"{BASE_URL}/{media_id}/insights"

    # common metrics
    for metric in COMMON_FIELDS:
        try:
            data = _get(url, {"metric": metric, "access_token": token})
            items = data.get("data", [])
            result[metric] = items[0]["values"][0]["value"] if items else 0
        except Exception:
            result[metric] = 0

    # video/reels views
    if media_type in ("REELS", "VIDEO"):
        result["views"] = 0
        for field in VIDEO_VIEW_FIELDS:
            try:
                data = _get(url, {"metric": field, "access_token": token})
                items = data.get("data", [])
                val = items[0]["values"][0]["value"] if items else 0
                if val:
                    result["views"] = val
                    break
            except Exception:
                continue
    else:
        result["views"] = None

    return result


def _extract_hashtags(caption: str) -> list[str]:
    if not caption:
        return []
    return [w.lstrip("#") for w in caption.split() if w.startswith("#")]


def fetch_all_insights(token: str = "", user_id: str = "") -> pd.DataFrame:
    token = token or ACCESS_TOKEN
    user_id = user_id or INSTAGRAM_USER_ID
    if not token or not user_id:
        raise ValueError("ACCESS_TOKEN과 INSTAGRAM_USER_ID가 필요합니다.")

    media_list = _fetch_media_ids(token, user_id)
    rows = []
    for media in media_list:
        mid = media["id"]
        mtype = media.get("media_type", "IMAGE")
        ts = media.get("timestamp", "")
        caption = media.get("caption", "")
        permalink = media.get("permalink", "")

        insights = _fetch_insights(mid, mtype, token)

        reach = insights.get("reach") or 0
        likes = insights.get("likes") or 0
        comments = insights.get("comments") or 0
        saved = insights.get("saved") or 0
        shares = insights.get("shares") or 0
        views = insights.get("views")

        engagement_rate = (
            (likes + comments + saved + shares) / reach * 100 if reach else 0
        )
        share_rate = shares / reach * 100 if reach else 0
        replay_rate = views / reach * 100 if (reach and views) else None

        dt = pd.to_datetime(ts, utc=True).tz_convert("Asia/Seoul") if ts else None

        rows.append(
            {
                "media_id": mid,
                "media_type_raw": mtype,
                "media_type": MEDIA_TYPE_KO.get(mtype, mtype),
                "timestamp": dt,
                "date": dt.date() if dt else None,
                "weekday": dt.strftime("%A") if dt else None,
                "hour": dt.hour if dt else None,
                "caption": caption,
                "hashtags": _extract_hashtags(caption),
                "permalink": permalink,
                "reach": reach,
                "likes": likes,
                "comments": comments,
                "saved": saved,
                "shares": shares,
                "views": views,
                "engagement_rate": round(engagement_rate, 2),
                "share_rate": round(share_rate, 2),
                "replay_rate": round(replay_rate, 2) if replay_rate is not None else None,
            }
        )

    df = pd.DataFrame(rows)
    if not df.empty:
        df.sort_values("timestamp", ascending=False, inplace=True)
        df.reset_index(drop=True, inplace=True)
    return df


if __name__ == "__main__":
    df = fetch_all_insights()
    print(df.head())
    print(f"총 {len(df)}개 미디어 수집 완료")
