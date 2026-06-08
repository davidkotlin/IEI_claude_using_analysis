import streamlit as st
import pandas as pd
import plotly.express as px
from db_process import db_exists, init_db, import_from_bytes, load_all_data

# --- 1. 網頁基本設定 ---
st.set_page_config(page_title="Claude Using Analysis", layout="wide")

st.markdown("""
<style>
[data-testid="stSidebar"] [data-baseweb="select"] > div {
    max-height: 400px;
    overflow-y: auto;
}
</style>
""", unsafe_allow_html=True)

# --- 2. 側邊欄：檔案上傳區 ---
st.sidebar.image("https://www.ieiworld.com/images/logo.png", width=150)
st.sidebar.title("📁 1. 資料上傳")

# --- 3. 資料載入 ---
@st.cache_data
def load_df_from_db():
    users, conversations = load_all_data()
    total_user_count = len(users)
    all_user_names = sorted([u["full_name"] for u in users if u.get("full_name")])
    records = []
    for c in conversations:
        records.append({
            "chat_uuid": c["uuid"],
            "員工姓名": c["full_name"],
            "發生日期": pd.to_datetime(c["date"]).date(),
            "發生小時": c["hour"],
            "使用時長_分鐘": c["duration_min"],
            "總對話來回數": c["total_messages"],
            "總調用工具數": c["tool_use_count"],
        })
    return pd.DataFrame(records), total_user_count, all_user_names

# 判斷 db 是否存在
if not db_exists():
    st.info("👈 尚未建立資料庫，請先於左側上傳 JSON 檔案來初始化。")

# 側邊欄：手動補傳（初始化或補資料皆可用）
st.sidebar.markdown("請上傳 JSON 檔案來新增或初始化資料：")
manual_users = st.sidebar.file_uploader("上傳 users.json", type=["json"], key="manual_users")
manual_conv = st.sidebar.file_uploader("上傳 conversations.json", type=["json"], key="manual_conv")
if manual_users and manual_conv:
    if st.sidebar.button("匯入資料"):
        with st.spinner("匯入中..."):
            init_db()
            result = import_from_bytes(manual_users.getvalue(), manual_conv.getvalue())
            st.cache_data.clear()
        st.sidebar.success(
            f"完成！新增對話 {result['conv_inserted']} 筆，"
            f"略過重複 {result['conv_skipped_dup']} 筆、"
            f"週末 {result['conv_skipped_weekend']} 筆、"
            f"空對話 {result['conv_skipped_empty']} 筆。"
        )
        st.rerun()

if not db_exists():
    st.stop()

df, total_user_count, all_user_names = load_df_from_db()

if df.empty:
    st.warning("資料庫中找不到符合條件的對話紀錄。")
    st.stop()

# --- 4. 側邊欄：互動式篩選器 ---
st.sidebar.markdown("---")
st.sidebar.title("🔍 2. 條件篩選")

min_date = df['發生日期'].min()
max_date = df['發生日期'].max()

date_range = st.sidebar.date_input(
    "📅 選擇日期範圍",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date
)

if isinstance(date_range, tuple):
    if len(date_range) == 2:
        start_date, end_date = date_range
    else:
        start_date = end_date = date_range[0]
else:
    start_date = end_date = date_range

selected_users = st.sidebar.multiselect("👥 選擇特定用戶", all_user_names, default=all_user_names, max_selections=None)

filtered_df = df[
    (df['發生日期'] >= start_date) &
    (df['發生日期'] <= end_date) &
    (df['員工姓名'].isin(selected_users))
]

# --- 5. 主畫面：儀表板 UI ---
col_title, col_refresh = st.columns([6, 1])
with col_title:
    st.title("📊 Claude Using Analysis")
with col_refresh:
    st.markdown("<br>", unsafe_allow_html=True)
    if st.button("🔄 重新整理"):
        st.cache_data.clear()
        st.rerun()
if start_date == end_date:
    st.subheader(f"資料區間：{start_date}")
else:
    st.subheader(f"資料區間：{start_date} ~ {end_date}")

if filtered_df.empty:
    st.info("⚠️ 在您選擇的日期與用戶條件下，沒有紀錄。")
    st.stop()

# 需求 2：活躍人數 / users.json 總人數
active_users_count = filtered_df['員工姓名'].nunique()
active_pct = round(active_users_count / total_user_count * 100, 1) if total_user_count > 0 else 0

# 需求 3：以人為單位的對話來回數統計
user_round_totals = filtered_df.groupby('員工姓名')['總對話來回數'].sum()
stat_mean = round(user_round_totals.mean(), 1)
stat_median = round(user_round_totals.median(), 1)
stat_mode = int(user_round_totals.mode().max())

# 需求 4：每次對話時長中位數
median_duration = round(filtered_df['使用時長_分鐘'].median(), 1)

st.markdown("### 🏆 區間總結指標")

stat_option = st.selectbox(
    "💬 對話來回數統計方式",
    ["平均數", "中位數", "眾數"],
    key="stat_selector"
)
stat_value = {"平均數": stat_mean, "中位數": stat_median, "眾數": stat_mode}[stat_option]
stat_label = {"平均數": "每人對話來回平均數", "中位數": "每人對話來回中位數", "眾數": "最常見的對話來回數"}[stat_option]

col1, col2, col3 = st.columns(3)
col1.metric("👥 活躍使用人數", f"{active_users_count} / {total_user_count} 人", f"{active_pct}%")
col2.metric(f"💬 {stat_label}", f"{stat_value} 次")
col3.metric("⏱️ 每次對話時長中位數", f"{median_duration} 分鐘")
st.caption("⏱️ 中位數：排除少數超長對話的干擾，反映大多數對話的實際使用時長。")

st.markdown("---")

st.markdown("### 📊 用戶詳細數據排名")

metric_mapping = {
    "💬 訊息總數": ("總對話來回數", "#636EFA"),
    "⏱️ 使用時長 (分鐘)": ("使用時長_分鐘", "#EF553B"),
    "🛠️ 調用工具總數": ("總調用工具數", "#00CC96")
}

col_sel, col_tog = st.columns([4, 1])
with col_tog:
    show_inactive = st.toggle("顯示未使用者", value=False)

if show_inactive:
    active_names = set(filtered_df['員工姓名'].unique())
    inactive_names = sorted(set(selected_users) - active_names)
    # 補上完全沒有對話記錄的人（不在 df 裡）
    never_used = sorted(set(all_user_names) - set(df['員工姓名'].unique()))
    # 只加入有被 selected_users 選到的
    inactive_names = sorted(set(inactive_names) | (set(never_used) & set(selected_users)))

    st.markdown(f"#### 未使用者名單（共 {len(inactive_names)} 人）")
    if inactive_names:
        search_inactive = st.text_input("🔍 搜尋姓名", placeholder="輸入關鍵字...", key="search_inactive")
        filtered_inactive = [n for n in inactive_names if search_inactive.lower() in n.lower()] if search_inactive else inactive_names
        cols = st.columns(4)
        for i, name in enumerate(filtered_inactive):
            cols[i % 4].markdown(f"- {name}")
        if search_inactive and not filtered_inactive:
            st.info("找不到符合的姓名。")
    else:
        st.success("此區間內所有人都有使用記錄。")
else:
    with col_sel:
        selected_metric = st.selectbox("請選擇要查看的排名指標：", list(metric_mapping.keys()))

    y_col, color_hex = metric_mapping[selected_metric]

    if y_col == '使用時長_分鐘':
        user_stats = filtered_df.groupby('員工姓名')[y_col].median().reset_index()
        chart_title = selected_metric + "（中位數）"
        y_label = "分鐘（中位數）"
    else:
        user_stats = filtered_df.groupby('員工姓名').agg({y_col: 'sum'}).reset_index()
        chart_title = selected_metric
        y_label = "數值"
    user_stats = user_stats.sort_values(by=y_col, ascending=False)

    fig1 = px.bar(user_stats, x='員工姓名', y=y_col, title=chart_title, text_auto=True, color_discrete_sequence=[color_hex])
    fig1.update_layout(xaxis_title="", yaxis_title=y_label)
    st.plotly_chart(fig1, use_container_width=True)

st.markdown("---")
st.markdown("### 📈 時段分析 (00:00 - 23:00)")

target_hours = list(range(0, 24))
active_users_in_range = filtered_df['員工姓名'].unique().tolist()
template_df = pd.MultiIndex.from_product([active_users_in_range, target_hours], names=['員工姓名', '發生小時']).to_frame(index=False)

hourly_stats = filtered_df.groupby(['員工姓名', '發生小時'])['chat_uuid'].count().reset_index(name='觸發次數')
merged_hourly = pd.merge(template_df, hourly_stats, on=['員工姓名', '發生小時'], how='left').fillna(0)

fig4 = px.line(merged_hourly, x='發生小時', y='觸發次數', color='員工姓名', markers=True)
fig4.update_xaxes(range=[-0.5, 23.5], tickmode='linear', dtick=1)
fig4.update_layout(xaxis_title="時間 (24小時制)", yaxis_title="對話觸發次數", hovermode="x unified")
st.plotly_chart(fig4, use_container_width=True)
