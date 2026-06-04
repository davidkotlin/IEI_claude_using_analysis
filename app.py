import streamlit as st
import pandas as pd
import json
from datetime import datetime, timedelta
import plotly.express as px

# --- 1. 網頁基本設定 ---
st.set_page_config(page_title="威強電 AI 戰情室", layout="wide")

# --- 2. 側邊欄：檔案上傳區 ---
st.sidebar.image("https://www.ieiworld.com/images/logo.png", width=150)
st.sidebar.title("📁 1. 資料上傳")
st.sidebar.markdown("請上傳最新匯出的 JSON 檔案：")
users_file = st.sidebar.file_uploader("上傳 users.json", type=['json'])
conv_file = st.sidebar.file_uploader("上傳 conversations.json", type=['json'])

# --- 3. 資料處理與快取 ---
@st.cache_data
def process_data(users_bytes, conv_bytes):
    user_mapping = {}
    total_user_count = 0
    if users_bytes:
        users_data = json.loads(users_bytes)
        total_user_count = len(users_data)
        for user in users_data:
            user_mapping[user.get('uuid')] = user.get('full_name', '未知姓名')

    if not conv_bytes:
        return pd.DataFrame(), total_user_count

    conv_data = json.loads(conv_bytes)
    records = []
    
    for chat in conv_data:
        # 需求 1：跳過無法對應到 users.json 的帳號
        account_uuid = chat.get('account', {}).get('uuid', 'Unknown')
        if account_uuid not in user_mapping:
            continue

        messages = chat.get('chat_messages', [])
        human_msg_count = 0
        human_char_length = 0
        tool_use_total = 0

        for m in messages:
            if m.get('sender') == 'human':
                human_msg_count += 1
                human_char_length += len(m.get('text', ''))
                
            contents = m.get('content', [])
            if isinstance(contents, list):
                for block in contents:
                    if isinstance(block, dict) and block.get('type') == 'tool_use':
                        tool_use_total += 1

        raw_chat_title = chat.get('name', '')
        if not raw_chat_title and human_char_length == 0 and tool_use_total == 0:
            continue

        if not (chat.get('created_at') and chat.get('updated_at')):
            continue
            
        t_start = datetime.fromisoformat(chat.get('created_at').replace('Z', '+00:00'))
        t_end = datetime.fromisoformat(chat.get('updated_at').replace('Z', '+00:00'))
        t_start_tw = t_start + timedelta(hours=8)
        
        if t_start_tw.weekday() > 4:
            continue
            
        duration_min = round((t_end - t_start).total_seconds() / 60, 1)
        
        records.append({
            "chat_uuid": chat.get('uuid'),
            "員工姓名": user_mapping[account_uuid],
            "發生日期": t_start_tw.date(),
            "發生小時": t_start_tw.hour,
            "使用時長_分鐘": duration_min,
            "總對話來回數": len(messages),
            "總調用工具數": tool_use_total
        })

    return pd.DataFrame(records), total_user_count

if users_file and conv_file:
    df, total_user_count = process_data(users_file.getvalue(), conv_file.getvalue())
else:
    st.info("👈 歡迎使用戰情室系統！請先於左側面板上傳 `users.json` 與 `conversations.json` 來自動產出報表。")
    st.stop()

if df.empty:
    st.warning("解析成功，但在這份資料中找不到符合條件（週一至週五）的對話紀錄。")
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

available_users = sorted(df['員工姓名'].unique())
selected_users = st.sidebar.multiselect("👥 選擇特定用戶", available_users, default=available_users)

filtered_df = df[
    (df['發生日期'] >= start_date) & 
    (df['發生日期'] <= end_date) & 
    (df['員工姓名'].isin(selected_users))
]

# --- 5. 主畫面：儀表板 UI ---
st.title(f"📊 claude analysis")
if start_date == end_date:
    st.subheader(f"資料區間：{start_date}")
else:
    st.subheader(f"資料區間：{start_date} ~ {end_date}")

if filtered_df.empty:
    st.info("⚠️ 在您選擇的日期與用戶條件下，沒有紀錄。")
    st.stop()

# 需求 2：活躍人數 / users.json 總人數，顯示實際值與百分比
active_users_count = filtered_df['員工姓名'].nunique()
active_pct = round(active_users_count / total_user_count * 100, 1) if total_user_count > 0 else 0

# 需求 3：以人為單位的對話來回數統計
# 先算每人的總來回數，再對這些人的總來回數做統計
user_round_totals = filtered_df.groupby('員工姓名')['總對話來回數'].sum()
stat_mean = round(user_round_totals.mean(), 1)
stat_median = round(user_round_totals.median(), 1)
stat_mode = int(user_round_totals.mode().max())

# 需求 4：每次對話時長的中位數
median_duration = round(filtered_df['使用時長_分鐘'].median(), 1)

st.markdown("### 🏆 區間總結指標")

# 下拉選單：選擇對話來回數的統計方式
stat_option = st.selectbox(
    "💬 對話來回數統計方式",
    ["平均數", "中位數", "眾數"],
    key="stat_selector"
)
stat_value = {"平均數": stat_mean, "中位數": stat_median, "眾數": stat_mode}[stat_option]
stat_label = {"平均數": "每次對話平均來回數", "中位數": "每次對話來回數中位數", "眾數": "最常見的對話來回數"}[stat_option]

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

selected_metric = st.selectbox("請選擇要查看的排名指標：", list(metric_mapping.keys()))

y_col, color_hex = metric_mapping[selected_metric]

# 使用時長用中位數，其餘指標用總和
if y_col == '使用時長_分鐘':
    user_stats = filtered_df.groupby('員工姓名')[y_col].median().reset_index()
else:
    user_stats = filtered_df.groupby('員工姓名').agg({y_col: 'sum'}).reset_index()
user_stats = user_stats.sort_values(by=y_col, ascending=False)

chart_title = selected_metric + "（中位數）" if y_col == '使用時長_分鐘' else selected_metric
fig1 = px.bar(user_stats, x='員工姓名', y=y_col, title=chart_title, text_auto=True, color_discrete_sequence=[color_hex])
fig1.update_layout(xaxis_title="", yaxis_title="分鐘（中位數）" if y_col == '使用時長_分鐘' else "數值")
st.plotly_chart(fig1, use_container_width=True)

st.markdown("---")
st.markdown("### 📈 時段分析 (00:00 - 23:00)")

target_hours = list(range(0, 24))
# 只保留在篩選期間有對話紀錄的使用者
active_users_in_range = filtered_df['員工姓名'].unique().tolist()
template_df = pd.MultiIndex.from_product([active_users_in_range, target_hours], names=['員工姓名', '發生小時']).to_frame(index=False)

hourly_stats = filtered_df.groupby(['員工姓名', '發生小時'])['chat_uuid'].count().reset_index(name='觸發次數')
merged_hourly = pd.merge(template_df, hourly_stats, on=['員工姓名', '發生小時'], how='left').fillna(0)

fig4 = px.line(merged_hourly, x='發生小時', y='觸發次數', color='員工姓名', markers=True)
fig4.update_xaxes(range=[-0.5, 23.5], tickmode='linear', dtick=1)
fig4.update_layout(xaxis_title="時間 (24小時制)", yaxis_title="對話觸發次數", hovermode="x unified")
st.plotly_chart(fig4, use_container_width=True)