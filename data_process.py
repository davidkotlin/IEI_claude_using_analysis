import json
import pandas as pd
from datetime import datetime, timedelta

def generate_full_usage_report(conv_path, users_path, output_excel="威強電_AI使用分析報表.xlsx"):
    # ---------------------------------------------------------
    # 步驟 1：讀取 users.json，建立 UUID 對應字典
    # ---------------------------------------------------------
    user_mapping = {}
    try:
        with open(users_path, 'r', encoding='utf-8') as f:
            users_data = json.load(f)
            for user in users_data:
                user_mapping[user.get('uuid')] = {
                    'name': user.get('full_name', '未知姓名'),
                    'email': user.get('email_address', '未知信箱')
                }
        print(f"✅ 成功載入員工名單，共 {len(user_mapping)} 人")
    except Exception as e:
        print(f"讀取 {users_path} 失敗: {e}")
        return

    # ---------------------------------------------------------
    # 步驟 2：讀取 conversations.json 並萃取所有進階指標
    # ---------------------------------------------------------
    try:
        with open(conv_path, 'r', encoding='utf-8') as f:
            conv_data = json.load(f)
    except Exception as e:
        print(f"讀取 {conv_path} 失敗: {e}")
        return
        
    records = []
    skipped_count = 0
    
    for chat in conv_data:
        messages = chat.get('chat_messages', [])
        human_msg_count = 0
        human_char_length = 0
        file_upload_count = 0
        
        # --- 進階指標變數初始化 ---
        tool_use_total = 0
        has_extended_thinking = 0  # 新增：延伸思考標記
        has_code_execution = 0     # 程式與系統操作
        has_file_analyzed = 0      # 檔案分析
        has_search_or_browser = 0  # 搜尋與瀏覽器操作
        has_ui_rendering = 0       # 介面渲染與互動
        
        for m in messages:
            if m.get('sender') == 'human':
                human_msg_count += 1
                human_char_length += len(m.get('text', ''))
                
            file_upload_count += len(m.get('files', [])) + len(m.get('attachments', []))
            
            # --- 內容區塊分析 (Type 與 Tool Name 判斷) ---
            contents = m.get('content', [])
            if isinstance(contents, list):
                for block in contents:
                    if isinstance(block, dict):
                        block_type = block.get('type')
                        
                        # 1. 抓取延伸思考 (Thinking)
                        if block_type == 'thinking':
                            has_extended_thinking = 1
                            
                        # 2. 抓取工具使用 (Tool Use) 並全面分類
                        elif block_type == 'tool_use':
                            tool_use_total += 1
                            tool_name = block.get('name', '').lower()
                            
                            # 分類 A: 檔案分析類
                            if tool_name in ['view', 'present_files', 'visualize:read_me']:
                                has_file_analyzed = 1
                            
                            # 分類 B: 程式執行與寫檔類
                            elif tool_name in ['bash_tool', 'str_replace', 'create_file']:
                                has_code_execution = 1
                                
                            # 分類 C: 搜尋與瀏覽器操作類 (包含 MCP 註冊表搜尋)
                            elif tool_name in ['search_mcp_registry', 'tool_search', 'claude in chrome:list_connected_browsers']:
                                has_search_or_browser = 1
                                
                            # 分類 D: 介面渲染與互動類 (Artifacts 與表單)
                            elif tool_name in ['visualize:show_widget', 'ask_user_input_v0', 'message_compose_v1']:
                                has_ui_rendering = 1

        # --- 剃除空對話邏輯 ---
        raw_chat_name = chat.get('name', '')
        if not raw_chat_name and human_char_length == 0 and tool_use_total == 0:
            skipped_count += 1
            continue

        # --- 剃除未知/已刪除帳號 ---
        account_uuid = chat.get('account', {}).get('uuid', 'Unknown')
        if account_uuid not in user_mapping:
            skipped_count += 1
            continue

        chat_name = raw_chat_name if raw_chat_name else "未命名對話"
        employee_info = user_mapping[account_uuid]
        
        # 時間處理（統一轉為台灣時間 UTC+8）
        created_at_str = chat.get('created_at', '')
        updated_at_str = chat.get('updated_at', '')
        start_time = None
        duration_sec = 0
        if created_at_str and updated_at_str:
            start_time = datetime.fromisoformat(created_at_str.replace('Z', '+00:00')) + timedelta(hours=8)
            end_time = datetime.fromisoformat(updated_at_str.replace('Z', '+00:00')) + timedelta(hours=8)
            duration_sec = (end_time - start_time).total_seconds()

        # 存入整理好的資料
        records.append({
            "員工姓名": employee_info['name'],
            "員工信箱": employee_info['email'],
            "對話標題": chat_name,
            "開始時間": start_time.strftime("%Y-%m-%d %H:%M:%S") if start_time else None,
            "使用時長(秒)": round(duration_sec, 1),
            "總對話來回數": len(messages),
            "使用者提問次數": human_msg_count,
            "輸入字元量": human_char_length,
            "上傳檔案數": file_upload_count,
            "啟用延伸思考": has_extended_thinking,      # 新增！
            "總調用工具次數": tool_use_total,
            "有分析檔案": has_file_analyzed,
            "有執行程式或寫檔": has_code_execution,
            "有網頁搜尋與操作": has_search_or_browser,  # 新增！
            "有介面渲染與互動": has_ui_rendering        # 新增！
        })
        
    # ---------------------------------------------------------
    # 步驟 3：匯出成 Excel
    # ---------------------------------------------------------
    df = pd.DataFrame(records)
    df = df.sort_values(by=['員工姓名', '開始時間'], ascending=[True, False])
    df.to_excel(output_excel, index=False)
    print(f"🗑️ 已剃除 {skipped_count} 筆無效空對話。")
    print(f"🎉 分析完成！成功處理 {len(records)} 筆有效對話。")
    print(f"📊 最終完整報表已匯出至：{output_excel}")

if __name__ == "__main__":
    # 若有路徑問題，可改為 r'data\conversations.json'
    generate_full_usage_report('data/conversations.json', 'data/users.json')