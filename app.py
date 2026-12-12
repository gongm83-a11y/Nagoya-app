from urllib.parse import quote_plus

import pandas as pd
import streamlit as st
from streamlit_gsheets import GSheetsConnection

st.set_page_config(page_title="나고야 3박 4일", layout="centered")

DAYS = ["12/23", "12/24", "12/25", "12/26"]
# time 열은 선택 입력. 기존 시트에 없어도 빈 값으로 채워 동작한다.
SCHEDULE_COLS = ["day", "time", "place", "note", "done", "query"]
EXPENSE_COLS = ["day", "item", "method", "amount_jpy"]
METHODS = ["현금", "트래블체크", "신용카드"]

DEFAULT_SCHEDULE = pd.DataFrame([
    {"day": "12/23", "time": "", "place": "김해공항 출발 (KE2133)", "note": "중부국제공항 도착 예정", "done": False, "query": "Chubu Centrair International Airport"},
    {"day": "12/23", "time": "", "place": "메이테츠 → 나고야역", "note": "클룩 QR 일반석 / uSKY 불가", "done": False, "query": "Meitetsu Nagoya Station"},
    {"day": "12/23", "time": "", "place": "APA 나고야 사카에 기타", "note": "나고야역 사쿠라도리선 → 히사야오도리 2번 출구", "done": False, "query": "3-18-30 Marunouchi, Naka-ku, Nagoya"},
    {"day": "12/23", "time": "", "place": "야키니쿠 본즈 / 편의점", "note": "카드 우선, 막히면 현금", "done": False, "query": "Yakiniku Bonzu Sakae Honten Nagoya"},
    {"day": "12/24", "time": "", "place": "미라이타워 집결", "note": "아이트립 깃발 가이드", "done": False, "query": "Chubu Electric Power MIRAI TOWER"},
    {"day": "12/24", "time": "", "place": "다카야마 · 시라카와고", "note": "간식·점심은 현금 위주", "done": False, "query": "Takayama Old Town"},
    {"day": "12/24", "time": "", "place": "히쓰마부시 빈쵸 라시크점", "note": "트래블 체크 수월", "done": False, "query": "Hitsumabushi Bincho Lachic Nagoya"},
    {"day": "12/25", "time": "", "place": "사카에 → 후지가오카 → 리니모", "note": "리니모는 지하철 패스 제외", "done": False, "query": "Fujigaoka Station Nagoya"},
    {"day": "12/25", "time": "", "place": "지브리파크", "note": "굿즈·매점 트래블 체크", "done": False, "query": "Ghibli Park Nagakute"},
    {"day": "12/25", "time": "", "place": "야바톤 / 테바사키 무츠미", "note": "무츠미는 현금 대비", "done": False, "query": "Yabaton Sakae Centrise Nagoya"},
    {"day": "12/26", "time": "", "place": "체크아웃 · 나고야역 코인락커", "note": "락커용 동전·천엔 확보", "done": False, "query": "Nagoya Station"},
    {"day": "12/26", "time": "", "place": "오스상점가", "note": "오전 이른 시간엔 닫힌 가게 많음", "done": False, "query": "Osu Shopping Street Nagoya"},
    {"day": "12/26", "time": "", "place": "나고야항 수족관", "note": "범고래 공개훈련 일정 확인", "done": False, "query": "Port of Nagoya Public Aquarium"},
    {"day": "12/26", "time": "", "place": "피요린 빌리지 → 공항", "note": "귀국편 KE2134", "done": False, "query": "JR Nagoya Station"},
])

DEFAULT_EXPENSES = pd.DataFrame(columns=EXPENSE_COLS)
conn = st.connection("gsheets", type=GSheetsConnection)


def normalize_time(value):
    """'9:00' -> '09:00'. 잘못된 형식이면 ''(시간 미정)."""
    parts = str(value).strip().split(":")
    if len(parts) != 2:
        return ""
    try:
        hour, minute = int(parts[0]), int(parts[1])
    except ValueError:
        return ""
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        return ""
    return f"{hour:02d}:{minute:02d}"


def load_sheet(name, cols, fallback, seed_if_empty=False):
    try:
        df = conn.read(worksheet=name, ttl=0)
    except Exception:
        df = pd.DataFrame(columns=cols)

    if df is None or df.dropna(how="all").empty:
        if seed_if_empty:
            clean = fallback.reindex(columns=cols, fill_value="").reset_index(drop=True)
            try:
                conn.update(worksheet=name, data=clean)
            except Exception:
                st.error("일정 시트 초기화에 실패했어요. 네트워크를 확인하고 새로고침하세요.")
            return clean
        return pd.DataFrame(columns=cols)

    return df.dropna(how="all").reindex(columns=cols, fill_value="").reset_index(drop=True)


def save_sheet(name, df, cols):
    """저장 성공 시 True. 실패하면 오류를 보여주고 False (화면을 새로고침하지 않음)."""
    clean = df.reindex(columns=cols, fill_value="").reset_index(drop=True)
    try:
        conn.update(worksheet=name, data=clean)
    except Exception:
        st.error("저장에 실패했어요. 입력한 내용은 화면에 남아 있으니, 네트워크 확인 후 다시 시도하세요.")
        return False
    return True


def save_schedule(df):
    return save_sheet("schedule", df, SCHEDULE_COLS)


def save_expenses(df):
    if not save_sheet("expenses", df, EXPENSE_COLS):
        return False
    return save_sheet("summary", build_summary(df), ["구분", "금액(엔)"])


def maps_urls(place, query):
    raw = str(query).strip() if pd.notna(query) and str(query).strip() else f"{place} Nagoya"
    encoded = quote_plus(raw)
    base = "https://www.google.com/maps"
    return (
        f"{base}/search/?api=1&query={encoded}",
        f"{base}/dir/?api=1&destination={encoded}&travelmode=transit",
    )


def build_summary(df):
    if df.empty:
        return pd.DataFrame([{"구분": "총합계", "금액(엔)": 0}])

    rows = []
    for day in DAYS:
        amount = int(df.loc[df["day"] == day, "amount_jpy"].sum())
        if amount:
            rows.append({"구분": day, "금액(엔)": amount})
    for method in METHODS:
        amount = int(df.loc[df["method"] == method, "amount_jpy"].sum())
        if amount:
            rows.append({"구분": method, "금액(엔)": amount})
    rows.append({"구분": "총합계", "금액(엔)": int(df["amount_jpy"].sum())})
    return pd.DataFrame(rows)


def delete_with_confirm(kind, idx, label):
    """삭제 2단계 확인. 확인을 눌렀을 때만 True."""
    key = f"confirm_{kind}_{idx}"
    if st.session_state.get(key):
        st.warning(f"'{label}'을(를) 삭제할까요?")
        yes, no = st.columns(2)
        if yes.button("삭제 확인", key=f"yes_{kind}_{idx}", use_container_width=True):
            st.session_state.pop(key, None)
            return True
        if no.button("취소", key=f"no_{kind}_{idx}", use_container_width=True):
            st.session_state.pop(key, None)
            st.rerun()
        return False
    if st.button("삭제", key=f"del_{kind}_{idx}", use_container_width=True):
        st.session_state[key] = True
        st.rerun()
    return False


schedule = load_sheet("schedule", SCHEDULE_COLS, DEFAULT_SCHEDULE, seed_if_empty=True)
schedule["done"] = schedule["done"].astype(str).str.strip().str.lower().isin(["true", "1", "yes", "1.0"])
schedule["time"] = schedule["time"].apply(normalize_time)

expenses = load_sheet("expenses", EXPENSE_COLS, DEFAULT_EXPENSES, seed_if_empty=False)
if not expenses.empty:
    expenses["amount_jpy"] = pd.to_numeric(expenses["amount_jpy"], errors="coerce").fillna(0).astype(int)

cash_spent = int(expenses.loc[expenses["method"] == "현금", "amount_jpy"].sum()) if not expenses.empty else 0
card_spent = int(expenses.loc[expenses["method"].isin(["트래블체크", "신용카드"]), "amount_jpy"].sum()) if not expenses.empty else 0
total_spent = int(expenses["amount_jpy"].sum()) if not expenses.empty else 0

st.title("나고야 3박 4일")
c1, c2, c3 = st.columns(3)
c1.metric("현금 사용", f"{cash_spent:,}¥")
c2.metric("카드 사용", f"{card_spent:,}¥")
c3.metric("총 지출", f"{total_spent:,}¥")

tab_plan, tab_money = st.tabs(["일정", "1인 지출"])

with tab_plan:
    day = st.radio("날짜", DAYS, horizontal=True)
    day_df = schedule[schedule["day"] == day].copy()
    # 시간 있는 일정 먼저 시간순, 시간 미정은 입력 순서대로 뒤에
    day_df["_sort"] = day_df["time"].apply(lambda t: (t == "", t))
    day_df = day_df.sort_values("_sort", kind="stable").drop(columns="_sort")

    if day_df.empty:
        st.info("등록된 일정이 없습니다.")

    for orig_idx, row in day_df.iterrows():
        label = f"{row['time']} {row['place']}" if row["time"] else str(row["place"])
        left, right = st.columns([5, 1])
        checked = left.checkbox(label, value=bool(row["done"]), key=f"done_{orig_idx}")
        with right:
            if delete_with_confirm("plan", orig_idx, str(row["place"])):
                schedule = schedule.drop(index=orig_idx)
                if save_schedule(schedule):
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
            if save_schedule(schedule):
                st.rerun()

    with st.form("add_schedule", clear_on_submit=True):
        p = st.text_input("장소")
        t = st.text_input("시간 (선택)", placeholder="예: 09:30")
        q = st.text_input("지도 검색어 (선택)", placeholder="영문 상호나 주소")
        n = st.text_input("메모 (선택)")
        if st.form_submit_button("일정 추가"):
            if not p.strip():
                st.warning("장소를 입력하세요.")
            elif t.strip() and not normalize_time(t):
                st.warning("시간은 09:30 형식으로 입력하세요.")
            else:
                new_row = pd.DataFrame([{
                    "day": day,
                    "time": normalize_time(t),
                    "place": p.strip(),
                    "note": n.strip(),
                    "done": False,
                    "query": q.strip(),
                }])
                schedule = pd.concat([schedule, new_row], ignore_index=True)
                if save_schedule(schedule):
                    st.rerun()

with tab_money:
    with st.form("add_expense", clear_on_submit=True):
        e_day = st.selectbox("날짜", DAYS)
        item = st.text_input("내역", placeholder="라멘, 코인락커 등")
        method = st.selectbox("결제수단", METHODS)
        amount = st.number_input("사용 금액 (엔)", min_value=0, step=100)
        if st.form_submit_button("기록 저장"):
            if not item.strip():
                st.warning("내역을 입력하세요.")
            elif amount <= 0:
                st.warning("금액을 입력하세요.")
            else:
                new_exp = pd.DataFrame([{
                    "day": e_day,
                    "item": item.strip(),
                    "method": method,
                    "amount_jpy": int(amount),
                }])
                expenses = pd.concat([expenses, new_exp], ignore_index=True)
                if save_expenses(expenses):
                    st.rerun()

    if expenses.empty:
        st.info("아직 지출 기록이 없습니다.")
    else:
        st.subheader("자동 합계")
        st.dataframe(build_summary(expenses), use_container_width=True, hide_index=True)

        st.subheader("사용 내역")
        for idx in range(len(expenses) - 1, -1, -1):
            row = expenses.iloc[idx]
            left, right = st.columns([5, 1])
            left.write(
                f"**{row['day']}** · {row['item']} ({row['method']}) · **{int(row['amount_jpy']):,}¥**"
            )
            with right:
                if delete_with_confirm("exp", idx, str(row["item"])):
                    expenses = expenses.drop(index=idx).reset_index(drop=True)
                    if save_expenses(expenses):
                        st.rerun()
