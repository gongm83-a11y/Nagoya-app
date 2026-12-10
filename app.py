from urllib.parse import quote_plus
import pandas as pd
import streamlit as st
from streamlit_gsheets import GSheetsConnection

st.set_page_config(page_title="나고야 3박 4일", layout="centered")

DAYS = ["12/23", "12/24", "12/25", "12/26"]
SCHEDULE_COLS = ["day", "place", "note", "done", "query"]
EXPENSE_COLS = ["day", "item", "method", "amount_jpy"]

DEFAULT_SCHEDULE = pd.DataFrame([
    {"day": "12/23", "place": "김해공항 출발 (KE2133)", "note": "중부국제공항 도착 예정", "done": False, "query": "Chubu Centrair International Airport"},
    {"day": "12/23", "place": "메이테츠 → 나고야역", "note": "클룩 QR 일반석 / uSKY 불가", "done": False, "query": "Meitetsu Nagoya Station"},
    {"day": "12/23", "place": "APA 나고야 사카에 기타", "note": "나고야역 사쿠라도리선 → 히사야오도리 2번 출구", "done": False, "query": "3-18-30 Marunouchi, Naka-ku, Nagoya"},
    {"day": "12/23", "place": "야키니쿠 본즈 / 편의점", "note": "카드 우선, 막히면 현금", "done": False, "query": "Yakiniku Bonzu Sakae Honten Nagoya"},
    {"day": "12/24", "place": "미라이타워 집결", "note": "아이트립 깃발 가이드", "done": False, "query": "Chubu Electric Power MIRAI TOWER"},
    {"day": "12/24", "place": "다카야마 · 시라카와고", "note": "간식·점심은 현금 위주", "done": False, "query": "Takayama Old Town"},
    {"day": "12/24", "place": "히쓰마부시 빈쵸 라시크점", "note": "트래블 체크 수월", "done": False, "query": "Hitsumabushi Bincho Lachic Nagoya"},
    {"day": "12/25", "place": "사카에 → 후지가오카 → 리니모", "note": "리니모는 지하철 패스 제외", "done": False, "query": "Fujigaoka Station Nagoya"},
    {"day": "12/25", "place": "지브리파크", "note": "굿즈·매점 트래블 체크", "done": False, "query": "Ghibli Park Nagakute"},
    {"day": "12/25", "place": "야바톤 / 테바사키 무츠미", "note": "무츠미는 현금 대비", "done": False, "query": "Yabaton Sakae Centrise Nagoya"},
    {"day": "12/26", "place": "체크아웃 · 나고야역 코인락커", "note": "락커용 동전·천엔 확보", "done": False, "query": "Nagoya Station"},
    {"day": "12/26", "place": "오스상점가", "note": "오전 이른 시간엔 닫힌 가게 많음", "done": False, "query": "Osu Shopping Street Nagoya"},
    {"day": "12/26", "place": "나고야항 수족관", "note": "범고래 공개훈련 일정 확인", "done": False, "query": "Port of Nagoya Public Aquarium"},
    {"day": "12/26", "place": "피요린 빌리지 → 공항", "note": "귀국편 KE2134", "done": False, "query": "JR Nagoya Station"},
])

DEFAULT_EXPENSES = pd.DataFrame(columns=EXPENSE_COLS)
conn = st.connection("gsheets", type=GSheetsConnection)


def load_sheet(name, cols, fallback, seed_if_empty=False):
    try:
        df = conn.read(worksheet=name, ttl=0)
    except Exception:
        df = pd.DataFrame(columns=cols)

    if df is None or df.dropna(how="all").empty:
        if seed_if_empty:
            clean = fallback.reindex(columns=cols, fill_value="").reset_index(drop=True)
            conn.update(worksheet=name, data=clean)
            return clean
        return pd.DataFrame(columns=cols)

    return df.dropna(how="all").reindex(columns=cols, fill_value="").reset_index(drop=True)


def save_schedule(df):
    clean = df.reindex(columns=SCHEDULE_COLS, fill_value="").reset_index(drop=True)
    conn.update(worksheet="schedule", data=clean)
    return clean


def maps_urls(place, query):
    raw = str(query).strip() if pd.notna(query) and str(query).strip() else f"{place} Nagoya"
    encoded = quote_plus(raw)
    base = "https://" + "www.google." + "com" + "/" + "maps"
    return (
        f"{base}/search/?api=1&query={encoded}",
        f"{base}/dir/?api=1&destination={encoded}&travelmode=transit",
    )


def build_summary(df):
    if df.empty:
        return pd.DataFrame([{"구분": "총합계", "금액(엔)": 0}])

    by_day = (
        df.groupby("day", as_index=False)["amount_jpy"]
        .sum()
        .rename(columns={"day": "구분", "amount_jpy": "금액(엔)"})
    )
    by_method = (
        df.groupby("method", as_index=False)["amount_jpy"]
        .sum()
        .rename(columns={"method": "구분", "amount_jpy": "금액(엔)"})
    )
    total_row = pd.DataFrame([{"구분": "총합계", "금액(엔)": int(df["amount_jpy"].sum())}])
    return pd.concat([by_day, by_method, total_row], ignore_index=True)


schedule = load_sheet("schedule", SCHEDULE_COLS, DEFAULT_SCHEDULE, seed_if_empty=True)
schedule["done"] = schedule["done"].astype(str).str.lower().isin(["true", "1", "yes"])

expenses = load_sheet("expenses", EXPENSE_COLS, DEFAULT_EXPENSES, seed_if_empty=False)
if not expenses.empty:
    expenses["amount_jpy"] = pd.to_numeric(expenses["amount_jpy"], errors="coerce").fillna(0).astype(int)

cash_spent = int(expenses.loc[expenses["method"] == "현금", "amount_jpy"].sum()) if not expenses.empty else 0
card_spent = int(expenses.loc[expenses["method"] != "현금", "amount_jpy"].sum()) if not expenses.empty else 0
total_spent = cash_spent + card_spent

st.title("나고야 3박 4일")
c1, c2, c3 = st.columns(3)
c1.metric("현금 사용", f"{cash_spent:,}¥")
c2.metric("카드 사용", f"{card_spent:,}¥")
c3.metric("총 지출", f"{total_spent:,}¥")

tab_plan, tab_money = st.tabs(["일정", "1인 지출"])

with tab_plan:
    day = st.radio("날짜", DAYS, horizontal=True)
    day_df = schedule[schedule["day"] == day].reset_index()

    if day_df.empty:
        st.info("등록된 일정이 없습니다.")

    for _, row in day_df.iterrows():
        orig_idx = int(row["index"])
        left, right = st.columns([5, 1])
        checked = left.checkbox(str(row["place"]), value=bool(row["done"]), key=f"done_{orig_idx}")
        if right.button("삭제", key=f"del_{orig_idx}", use_container_width=True):
            schedule = schedule.drop(index=orig_idx)
            save_schedule(schedule)
            st.rerun()

        note_text = str(row["note"]).strip() if pd.notna(row["note"]) else ""
        if note_text:
            st.caption(note_text)

        search_url, dir_url = maps_urls(row["place"], row.get("query", ""))
        b1, b2 = st.columns(2)
        b1.link_button("지도 보기", search_url, use_container_width=True)
        b2.link_button("길찾기", dir_url, use_container_width=True)

        if checked != bool(row["done"]):
            schedule.at[orig_idx, "done"] = checked
            save_schedule(schedule)
            st.rerun()

    with st.form("add_schedule", clear_on_submit=True):
        p = st.text_input("장소")
        q = st.text_input("지도 검색어 (선택)", placeholder="영문 상호나 주소")
        n = st.text_input("메모 (선택)")
        if st.form_submit_button("일정 추가") and p.strip():
            new_row = pd.DataFrame([{
                "day": day,
                "place": p.strip(),
                "note": n.strip(),
                "done": False,
                "query": q.strip(),
            }])
            schedule = pd.concat([schedule, new_row], ignore_index=True)
            save_schedule(schedule)
            st.rerun()

with tab_money:
    with st.form("add_expense", clear_on_submit=True):
        e_day = st.selectbox("날짜", DAYS)
        item = st.text_input("내역", placeholder="라멘, 코인락커 등")
        method = st.selectbox("결제수단", ["현금", "트래블체크", "신용카드"])
        amount = st.number_input("사용 금액 (엔)", min_value=0, step=100)
        if st.form_submit_button("기록 저장") and item.strip() and amount > 0:
            new_exp = pd.DataFrame([{
                "day": e_day,
                "item": item.strip(),
                "method": method,
                "amount_jpy": int(amount),
            }])
            expenses = pd.concat([expenses, new_exp], ignore_index=True)
            conn.update(worksheet="expenses", data=expenses)
            conn.update(worksheet="summary", data=build_summary(expenses))
            st.rerun()

    if not expenses.empty:
        st.subheader("자동 합계")
        st.dataframe(build_summary(expenses), use_container_width=True, hide_index=True)

        st.subheader("사용 내역")
        for idx in range(len(expenses) - 1, -1, -1):
            row = expenses.iloc[idx]
            left, right = st.columns([5, 1])
            left.write(
                f"**{row['day']}** · {row['item']} ({row['method']}) · **{int(row['amount_jpy']):,}¥**"
            )
            if right.button("삭제", key=f"del_exp_{idx}", use_container_width=True):
                expenses = expenses.drop(index=idx).reindex(columns=EXPENSE_COLS, fill_value="").reset_index(drop=True)
                conn.update(worksheet="expenses", data=expenses)
                conn.update(worksheet="summary", data=build_summary(expenses))
                st.rerun()
