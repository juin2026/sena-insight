import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import re
from datetime import date, timedelta
from collections import Counter
from fetch_insights import fetch_all_insights
from save_to_excel import save_to_excel

st.set_page_config(page_title="짱쎄나 인사이트 대시보드", page_icon="📊", layout="wide")

WEEKDAY_ORDER = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
WEEKDAY_KO = {
    "Monday": "월요일", "Tuesday": "화요일", "Wednesday": "수요일",
    "Thursday": "목요일", "Friday": "금요일", "Saturday": "토요일", "Sunday": "일요일",
}
DAY_ORDER_KO = ["월요일", "화요일", "수요일", "목요일", "금요일", "토요일", "일요일"]


def safe_int(val):
    try:
        if pd.isna(val):
            return 0
        return int(val)
    except Exception:
        return 0


def safe_float(val):
    try:
        if pd.isna(val):
            return 0.0
        return float(val)
    except Exception:
        return 0.0


def fmt_date(d):
    return f"{d.month}/{d.day}"


def pct_diff(this_val, last_val):
    if last_val == 0:
        return None
    return (this_val - last_val) / last_val * 100


def _render_content_card(row, style="best"):
    caption_text = str(row["caption"]) if pd.notna(row.get("caption")) and row.get("caption") else "(캡션 없음)"
    ts = row["timestamp"].strftime("%Y-%m-%d") if pd.notna(row.get("timestamp")) else ""
    permalink = str(row.get("permalink", "")) if pd.notna(row.get("permalink")) else ""
    media_type = row.get("media_type", "")

    border_color = "#10B981" if style == "best" else "#EF4444"
    bg_color = "#F0FDF4" if style == "best" else "#FEF2F2"

    st.markdown(
        f'<div style="border-left:4px solid {border_color};background:{bg_color};'
        f'padding:10px 14px;border-radius:6px;margin-bottom:12px;">'
        f'<small style="color:#555;">📅 게시일자 | {media_type}</small><br/><b>{ts}</b></div>',
        unsafe_allow_html=True,
    )

    st.markdown("**캡션**")
    st.write(caption_text)

    m1, m2, m3, m4 = st.columns(4)
    views_val = row.get("views")
    m1.metric("👁️ 조회수", f"{safe_int(views_val):,}" if (views_val is not None and not pd.isna(views_val)) else "N/A")
    m2.metric("📡 도달", f"{safe_int(row.get('reach', 0)):,}")
    m3.metric("❤️ 좋아요", f"{safe_int(row.get('likes', 0)):,}")
    m4.metric("💬 댓글", f"{safe_int(row.get('comments', 0)):,}")

    m5, m6, m7, m8 = st.columns(4)
    m5.metric("🔖 저장", f"{safe_int(row.get('saved', 0)):,}")
    m6.metric("📤 공유", f"{safe_int(row.get('shares', 0)):,}")
    m7.metric("참여율", f"{safe_float(row.get('engagement_rate', 0)):.2f}%")
    rr = row.get("replay_rate")
    m8.metric("반복시청률", f"{safe_float(rr):.2f}%" if (rr is not None and not pd.isna(rr)) else "N/A")

    if permalink:
        st.link_button("🔗 콘텐츠 보기", permalink)


@st.cache_data(show_spinner="Instagram 데이터 불러오는 중...")
def load_data() -> pd.DataFrame:
    return fetch_all_insights()


# ── 헤더 ──────────────────────────────────────────────────────────────────────
st.title("📊 짱쎄나 인사이트 대시보드")
st.markdown("##### 개인 계정 콘텐츠 분석")
st.caption(f"오늘: {date.today().strftime('%Y년 %m월 %d일')}")

col_refresh, col_export = st.columns([1, 1])
with col_refresh:
    if st.button("🔄 데이터 새로고침"):
        st.cache_data.clear()
        st.rerun()

# ── 데이터 로드 ───────────────────────────────────────────────────────────────
df_raw = load_data()

if df_raw.empty:
    st.warning("수집된 데이터가 없습니다. ACCESS_TOKEN과 INSTAGRAM_USER_ID를 확인하세요.")
    st.stop()

with col_export:
    if st.button("💾 엑셀로 저장"):
        with st.spinner("저장 중..."):
            path = save_to_excel(df_raw)
        st.success(f"저장 완료: {path}")

# ── 주간 날짜 계산 ────────────────────────────────────────────────────────────
today = date.today()
this_week_monday = today - timedelta(days=today.weekday())
last_week_monday = this_week_monday - timedelta(days=7)
last_week_sunday = this_week_monday - timedelta(days=1)
prev_week_monday = last_week_monday - timedelta(days=7)
prev_week_sunday = last_week_monday - timedelta(days=1)

last_week_df = df_raw[
    df_raw["date"].notna() &
    (df_raw["date"] >= last_week_monday) &
    (df_raw["date"] <= last_week_sunday)
].copy()

prev_week_df = df_raw[
    df_raw["date"].notna() &
    (df_raw["date"] >= prev_week_monday) &
    (df_raw["date"] <= prev_week_sunday)
].copy()

# ── 지난주 인사이트 요약 ──────────────────────────────────────────────────────
st.markdown("## 📋 지난주 인사이트 요약")
lw_range_str = f"{fmt_date(last_week_monday)} ~ {fmt_date(last_week_sunday)}"
pw_range_str = f"{fmt_date(prev_week_monday)} ~ {fmt_date(prev_week_sunday)}"
st.caption(f"지난주: **{lw_range_str}**  |  비교(지지난주): {pw_range_str}")

if last_week_df.empty:
    st.info("지난주 게시물이 없어요 🌱")
else:
    lw_posts = len(last_week_df)
    lw_views = safe_int(last_week_df["views"].sum(skipna=True))
    lw_reach = safe_int(last_week_df["reach"].sum())
    lw_eng = safe_float(last_week_df["engagement_rate"].mean())

    pw_posts = len(prev_week_df)
    pw_views = safe_int(prev_week_df["views"].sum(skipna=True)) if not prev_week_df.empty else 0
    pw_reach = safe_int(prev_week_df["reach"].sum()) if not prev_week_df.empty else 0
    pw_eng = safe_float(prev_week_df["engagement_rate"].mean()) if not prev_week_df.empty else 0.0

    delta_posts = lw_posts - pw_posts
    delta_views_pct = pct_diff(lw_views, pw_views)
    delta_reach_pct = pct_diff(lw_reach, pw_reach)
    delta_eng = (lw_eng - pw_eng) if not prev_week_df.empty else None

    with st.container(border=True):
        kc1, kc2, kc3, kc4 = st.columns(4)
        kc1.metric(
            "📌 게시물 수",
            f"{lw_posts}개",
            delta=f"{delta_posts:+d}개" if delta_posts != 0 else "전주 동일",
            delta_color="normal",
        )
        kc2.metric(
            "👁️ 총 조회수(영상)",
            f"{lw_views:,}",
            delta=f"{delta_views_pct:+.1f}%" if delta_views_pct is not None else None,
            delta_color="normal",
        )
        kc3.metric(
            "📡 총 도달",
            f"{lw_reach:,}",
            delta=f"{delta_reach_pct:+.1f}%" if delta_reach_pct is not None else None,
            delta_color="normal",
        )
        kc4.metric(
            "💬 평균 참여율",
            f"{lw_eng:.2f}%",
            delta=f"{delta_eng:+.2f}%p" if delta_eng is not None else None,
            delta_color="normal",
        )

# ── 지난주 베스트 & 워스트 콘텐츠 ───────────────────────────────────────────
st.divider()
st.markdown("## 🎯 지난주 베스트 & 워스트 콘텐츠")

if last_week_df.empty:
    st.info("지난주에 업로드된 콘텐츠가 없어요")
else:
    lw_sorted = last_week_df.sort_values("reach", ascending=False).reset_index(drop=True)
    n_content = len(lw_sorted)

    if n_content == 0:
        st.info("지난주에 업로드된 콘텐츠가 없어요")
    elif n_content == 1:
        col_only, col_gap = st.columns(2)
        with col_only:
            st.markdown("#### 🌟 지난주 베스트 콘텐츠")
            st.caption("지난주 도달 1위")
            _render_content_card(lw_sorted.iloc[0], style="best")
        with col_gap:
            st.info("비교할 다른 콘텐츠가 없어요")
    else:
        col_best, col_worst = st.columns(2)
        with col_best:
            st.markdown("#### 🌟 지난주 베스트 콘텐츠")
            st.caption("지난주 도달 1위")
            _render_content_card(lw_sorted.iloc[0], style="best")
        with col_worst:
            st.markdown("#### 📉 지난주 워스트 콘텐츠")
            st.caption("지난주 도달 최하위")
            _render_content_card(lw_sorted.iloc[-1], style="worst")

# ── 기간 필터 ─────────────────────────────────────────────────────────────────
st.divider()
st.subheader("📅 기간 필터")

valid_dates = df_raw["date"].dropna()
min_date = valid_dates.min()
max_date = valid_dates.max()

col_start, col_end = st.columns(2)
with col_start:
    start_date = st.date_input("시작일", value=min_date, min_value=min_date, max_value=max_date)
with col_end:
    end_date = st.date_input("종료일", value=max_date, min_value=min_date, max_value=max_date)

df_filtered = df_raw[
    df_raw["date"].notna() &
    (df_raw["date"] >= start_date) &
    (df_raw["date"] <= end_date)
].copy()

if df_filtered.empty:
    st.warning("선택한 기간에 데이터가 없습니다.")
    st.stop()

n_video = len(df_filtered[df_filtered["media_type_raw"].isin(["REELS", "VIDEO"])])
n_feed = len(df_filtered[df_filtered["media_type_raw"].isin(["IMAGE", "CAROUSEL_ALBUM"])])
st.caption(f"선택 기간 콘텐츠: {len(df_filtered)}개 (릴스·영상 {n_video}개, 피드 {n_feed}개)")

# ── 콘텐츠 타입 탭 ───────────────────────────────────────────────────────────
tab_all, tab_video, tab_feed = st.tabs(["📋 전체", "🎬 릴스·영상", "🖼️ 피드 이미지·캐러셀"])


def render_analysis(data: pd.DataFrame, tab_key: str, heatmap_metric: str = "reach"):
    if data.empty:
        st.info("해당 기간 / 타입에 데이터가 없습니다.")
        return

    has_views = "views" in data.columns and data["views"].notna().any()

    # ── 전체 합계 KPI ─────────────────────────────────────────────────────────
    st.divider()
    st.subheader("전체 합계")

    if has_views:
        k1, k2, k3, k4, k5, k6, k7 = st.columns(7)
        k1.metric("📌 게시물", f"{len(data):,}개")
        k2.metric("👁️ 총 조회수", f"{safe_int(data['views'].sum(skipna=True)):,}")
        k3.metric("📡 총 도달", f"{safe_int(data['reach'].sum()):,}")
        k4.metric("❤️ 총 좋아요", f"{safe_int(data['likes'].sum()):,}")
        k5.metric("💬 총 댓글", f"{safe_int(data['comments'].sum()):,}")
        k6.metric("🔖 총 저장", f"{safe_int(data['saved'].sum()):,}")
        k7.metric("📤 총 공유", f"{safe_int(data['shares'].sum()):,}")
    else:
        k1, k2, k3, k4, k5, k6 = st.columns(6)
        k1.metric("📌 게시물", f"{len(data):,}개")
        k2.metric("📡 총 도달", f"{safe_int(data['reach'].sum()):,}")
        k3.metric("❤️ 총 좋아요", f"{safe_int(data['likes'].sum()):,}")
        k4.metric("💬 총 댓글", f"{safe_int(data['comments'].sum()):,}")
        k5.metric("🔖 총 저장", f"{safe_int(data['saved'].sum()):,}")
        k6.metric("📤 총 공유", f"{safe_int(data['shares'].sum()):,}")

    # ── 평균 성과율 카드 ──────────────────────────────────────────────────────
    st.markdown("**📈 평균 성과율**")
    p1, p2, p3 = st.columns(3)
    p1.metric("참여율", f"{safe_float(data['engagement_rate'].mean()):.2f}%", help="(좋아요+댓글+저장+공유) / 도달 × 100")
    p2.metric("공유율", f"{safe_float(data['share_rate'].mean()):.2f}%", help="공유 / 도달 × 100")
    rr_series = data["replay_rate"].dropna() if "replay_rate" in data.columns else pd.Series(dtype=float)
    p3.metric("반복시청률", f"{safe_float(rr_series.mean()):.2f}%" if not rr_series.empty else "N/A", help="조회수 / 도달 × 100")

    st.divider()

    # ── 조회수 상위 5개 / 참여율 상위 5개 (좌우 2열 카드) ────────────────────
    col_v, col_e = st.columns(2)

    with col_v:
        if has_views:
            st.subheader("🏆 조회수 상위 5개")
            top5 = data[data["views"].notna()].nlargest(5, "views")
            rank_metric = "views"
            rank_label = "조회수"
        else:
            st.subheader("🏆 도달 상위 5개")
            top5 = data.nlargest(5, "reach")
            rank_metric = "reach"
            rank_label = "도달"

        if top5.empty:
            st.info("데이터 없음")
        else:
            for _, row in top5.iterrows():
                with st.container(border=True):
                    c1, c2, c3 = st.columns([3, 1, 1])
                    cap = str(row.get("caption", "")) or "(캡션 없음)"
                    cap_preview = cap[:25] + "..." if len(cap) > 25 else cap
                    ts = str(row["date"]) if pd.notna(row.get("date")) else ""
                    mtype = row.get("media_type", "")
                    link = str(row.get("permalink", ""))
                    c1.markdown(f"**{cap_preview}**  \n`{ts}` `{mtype}`  \n[링크]({link})")
                    c2.metric(rank_label, f"{safe_int(row[rank_metric]):,}")
                    c3.metric("참여율", f"{safe_float(row.get('engagement_rate', 0)):.2f}%")

    with col_e:
        st.subheader("🔥 참여율 상위 5개")
        top5_eng = data.nlargest(5, "engagement_rate")
        if top5_eng.empty:
            st.info("데이터 없음")
        else:
            for _, row in top5_eng.iterrows():
                with st.container(border=True):
                    c1, c2, c3 = st.columns([3, 1, 1])
                    cap = str(row.get("caption", "")) or "(캡션 없음)"
                    cap_preview = cap[:25] + "..." if len(cap) > 25 else cap
                    ts = str(row["date"]) if pd.notna(row.get("date")) else ""
                    mtype = row.get("media_type", "")
                    link = str(row.get("permalink", ""))
                    c1.markdown(f"**{cap_preview}**  \n`{ts}` `{mtype}`  \n[링크]({link})")
                    c2.metric("참여율", f"{safe_float(row.get('engagement_rate', 0)):.2f}%")
                    c3.metric("도달", f"{safe_int(row.get('reach', 0)):,}")

    st.divider()

    # ── 콘텐츠 타입별 비교 ────────────────────────────────────────────────────
    st.subheader("📊 콘텐츠 타입별 비교")
    type_agg = (
        data.groupby("media_type")[["reach", "likes", "comments", "saved", "shares", "engagement_rate"]]
        .mean()
        .round(1)
        .reset_index()
    )
    if not type_agg.empty:
        fig_type = px.bar(
            type_agg.melt(id_vars="media_type", var_name="지표", value_name="평균값"),
            x="media_type",
            y="평균값",
            color="지표",
            barmode="group",
            labels={"media_type": "콘텐츠 타입"},
        )
        st.plotly_chart(fig_type, use_container_width=True, key=f"bar_type_{tab_key}")

    st.divider()

    # ── 요일 × 시간대 히트맵 (월~일 / 0~23시, 셀 숫자 표시) ─────────────────
    st.subheader("🗓️ 요일 × 시간대 히트맵")
    hm_label = "평균 조회수" if heatmap_metric == "views" else "평균 도달"

    hm_src = data[
        data[heatmap_metric].notna() &
        data["weekday"].notna() &
        data["hour"].notna()
    ].copy()

    if hm_src.empty:
        st.info("히트맵을 그릴 데이터가 없습니다.")
    else:
        hm_pivot_raw = (
            hm_src.groupby(["weekday", "hour"])[heatmap_metric]
            .mean()
            .round(0)
            .reset_index()
        )
        heatmap_full = pd.DataFrame(index=WEEKDAY_ORDER, columns=range(24), dtype=float)
        for _, r in hm_pivot_raw.iterrows():
            heatmap_full.at[r["weekday"], int(r["hour"])] = r[heatmap_metric]
        heatmap_full.index = [WEEKDAY_KO.get(w, w) for w in heatmap_full.index]
        heatmap_full = heatmap_full.reindex(DAY_ORDER_KO)
        heatmap_full.columns = [f"{c}시" for c in heatmap_full.columns]

        text_matrix = [
            [f"{int(v):,}" if pd.notna(v) else "" for v in heatmap_full.iloc[ri]]
            for ri in range(len(heatmap_full))
        ]

        fig_hm = go.Figure(go.Heatmap(
            z=heatmap_full.values,
            x=list(heatmap_full.columns),
            y=list(heatmap_full.index),
            text=text_matrix,
            texttemplate="%{text}",
            textfont=dict(size=9),
            colorscale=[[0.0, "#D6EAF8"], [1.0, "#1A5276"]],
            colorbar=dict(title=hm_label),
            hoverongaps=False,
        ))
        fig_hm.update_layout(
            title=f"요일 × 시간대 {hm_label} 히트맵",
            xaxis_title="시간대",
            yaxis_title="요일",
            plot_bgcolor="#CCCCCC",
            height=320,
        )
        st.plotly_chart(fig_hm, use_container_width=True, key=f"heatmap_{tab_key}")

    st.divider()

    # ── 해시태그 TOP 5 ────────────────────────────────────────────────────────
    st.subheader("🏷️ 조회수 잘 나온 영상의 해시태그 TOP 5")
    st.caption("도달 상위 30% 콘텐츠에서 가장 많이 등장한 해시태그")

    reach_sorted = data.sort_values("reach", ascending=False)
    top30_count = max(1, int(len(reach_sorted) * 0.3))
    top30_df = reach_sorted.head(top30_count)

    all_tags = []
    if "hashtags" in data.columns:
        for tags in top30_df["hashtags"]:
            if isinstance(tags, list):
                all_tags.extend(tags)

    if all_tags:
        tag_count = Counter(all_tags).most_common(5)
        tag_df = pd.DataFrame(tag_count, columns=["해시태그", "등장 횟수"])
        tag_df.index = tag_df.index + 1
        st.table(tag_df)
    else:
        st.info("해시태그 데이터가 없습니다.")

    st.divider()

    # ── 날짜별 추이 라인 차트 ─────────────────────────────────────────────────
    st.subheader("📈 날짜별 추이")
    trend = (
        data.groupby("date")[["reach", "likes", "comments", "saved", "shares"]]
        .sum()
        .reset_index()
    )
    trend["engagement"] = trend["likes"] + trend["comments"] + trend["saved"] + trend["shares"]

    fig_line = go.Figure()
    fig_line.add_trace(go.Scatter(
        x=trend["date"], y=trend["reach"],
        mode="lines+markers", name="도달", line=dict(color="#F97316", width=2),
    ))
    fig_line.add_trace(go.Scatter(
        x=trend["date"], y=trend["engagement"],
        mode="lines+markers", name="참여(합계)", line=dict(color="#10B981", width=2),
    ))

    if has_views:
        view_trend = (
            data[data["views"].notna()]
            .groupby("date")["views"]
            .sum()
            .reset_index()
        )
        if not view_trend.empty:
            fig_line.add_trace(go.Scatter(
                x=view_trend["date"], y=view_trend["views"],
                mode="lines+markers", name="조회수", line=dict(color="#4C9BE8", width=2),
            ))

    fig_line.update_layout(
        xaxis_title="날짜",
        yaxis_title="수치",
        xaxis_tickangle=-45,
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
    )
    st.plotly_chart(fig_line, use_container_width=True, key=f"line_trend_{tab_key}")


# ── 탭 렌더 ──────────────────────────────────────────────────────────────────
with tab_all:
    render_analysis(df_filtered, "all", heatmap_metric="reach")

with tab_video:
    video_df = df_filtered[df_filtered["media_type_raw"].isin(["REELS", "VIDEO"])].copy()
    render_analysis(video_df, "video", heatmap_metric="views")

with tab_feed:
    feed_df = df_filtered[df_filtered["media_type_raw"].isin(["IMAGE", "CAROUSEL_ALBUM"])].copy()
    render_analysis(feed_df, "feed", heatmap_metric="reach")
