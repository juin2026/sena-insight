import pandas as pd
from datetime import date
from fetch_insights import fetch_all_insights


def save_to_excel(df: pd.DataFrame = None, path: str = None) -> str:
    if df is None:
        df = fetch_all_insights()

    if path is None:
        today = date.today().strftime("%Y%m%d")
        path = f"{today}_짱쎄나인사이트.xlsx"

    video_df = df[df["media_type_raw"].isin(["REELS", "VIDEO"])].copy()
    feed_df = df[df["media_type_raw"].isin(["IMAGE", "CAROUSEL_ALBUM"])].copy()

    export_cols = [
        "date", "media_type", "permalink", "caption",
        "reach", "likes", "comments", "saved", "shares", "views",
        "engagement_rate", "share_rate", "replay_rate",
    ]

    def _clean(frame: pd.DataFrame) -> pd.DataFrame:
        cols = [c for c in export_cols if c in frame.columns]
        out = frame[cols].copy()
        out.rename(
            columns={
                "date": "날짜",
                "media_type": "타입",
                "permalink": "링크",
                "caption": "캡션",
                "reach": "도달",
                "likes": "좋아요",
                "comments": "댓글",
                "saved": "저장",
                "shares": "공유",
                "views": "조회수",
                "engagement_rate": "참여율(%)",
                "share_rate": "공유율(%)",
                "replay_rate": "반복시청률(%)",
            },
            inplace=True,
        )
        return out

    summary_rows = []
    for mtype, group in df.groupby("media_type"):
        reach = group["reach"].sum()
        row = {
            "타입": mtype,
            "게시물 수": len(group),
            "총 도달": reach,
            "총 좋아요": group["likes"].sum(),
            "총 댓글": group["comments"].sum(),
            "총 저장": group["saved"].sum(),
            "총 공유": group["shares"].sum(),
            "평균 참여율(%)": round(group["engagement_rate"].mean(), 2),
            "평균 공유율(%)": round(group["share_rate"].mean(), 2),
        }
        if mtype in ("릴스", "영상"):
            row["평균 반복시청률(%)"] = round(group["replay_rate"].dropna().mean(), 2)
            row["총 조회수"] = group["views"].sum()
        summary_rows.append(row)

    summary_df = pd.DataFrame(summary_rows)

    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        _clean(video_df).to_excel(writer, sheet_name="릴스·영상", index=False)
        _clean(feed_df).to_excel(writer, sheet_name="피드 이미지·캐러셀", index=False)
        summary_df.to_excel(writer, sheet_name="전체 요약", index=False)

    print(f"저장 완료: {path}")
    return path


if __name__ == "__main__":
    save_to_excel()
