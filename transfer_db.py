import json
import sqlite3
from datetime import datetime

def setup_database(db_name="iei_claude_usage.db"):
    # 建立與 SQLite 資料庫的連線
    conn = sqlite3.connect(db_name)
    cursor = conn.cursor()

    # 建立員工資料表 (users)
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS users (
        user_uuid TEXT PRIMARY KEY,
        name TEXT,
        email TEXT
    )
    ''')

    # 建立對話紀錄表 (conversations)
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS conversations (
        chat_uuid TEXT PRIMARY KEY,
        user_uuid TEXT,
        chat_title TEXT,
        start_time DATETIME,
        duration_seconds REAL,
        total_messages INTEGER,
        human_msg_count INTEGER,
        human_chars INTEGER,
        file_upload_count INTEGER,
        has_extended_thinking INTEGER,
        tool_use_total INTEGER,
        FOREIGN KEY(user_uuid) REFERENCES users(user_uuid)
    )
    ''')
    
    conn.commit()
    return conn

def process_and_insert_data(conv_path, users_path, conn):
    cursor = conn.cursor()

    # ---------------------------------------------------------
    # 步驟 1：讀取並寫入 users 資料
    # ---------------------------------------------------------
    try:
        with open(users_path, 'r', encoding='utf-8') as f:
            users_data = json.load(f)
            for user in users_data:
                # INSERT OR IGNORE 確保重複執行腳本時不會報錯
                cursor.execute('''
                INSERT OR IGNORE INTO users (user_uuid, name, email) 
                VALUES (?, ?, ?)
                ''', (user.get('uuid'), user.get('full_name'), user.get('email_address')))
        print(f"✅ 成功載入並更新員工名單")
    except Exception as e:
        print(f"讀取 {users_path} 失敗: {e}")
        return

    # ---------------------------------------------------------
    # 步驟 2：讀取並寫入 conversations 資料
    # ---------------------------------------------------------
    try:
        with open(conv_path, 'r', encoding='utf-8') as f:
            conv_data = json.load(f)
    except Exception as e:
        print(f"讀取 {conv_path} 失敗: {e}")
        return
        
    insert_count = 0
    skipped_count = 0
    
    for chat in conv_data:
        chat_uuid = chat.get('uuid')
        account_uuid = chat.get('account', {}).get('uuid', 'Unknown')
        
        messages = chat.get('chat_messages', [])
        human_msg_count = 0
        human_char_length = 0
        file_upload_count = 0
        
        tool_use_total = 0
        has_extended_thinking = 0
        
        # 解析訊息內容
        for m in messages:
            if m.get('sender') == 'human':
                human_msg_count += 1
                human_char_length += len(m.get('text', ''))
                
            file_upload_count += len(m.get('files', [])) + len(m.get('attachments', []))
            
            contents = m.get('content', [])
            if isinstance(contents, list):
                for block in contents:
                    if isinstance(block, dict):
                        block_type = block.get('type')
                        if block_type == 'thinking':
                            has_extended_thinking = 1
                        elif block_type == 'tool_use':
                            tool_use_total += 1

        # 剃除空對話邏輯
        raw_chat_name = chat.get('name', '')
        if not raw_chat_name and human_char_length == 0 and tool_use_total == 0:
            skipped_count += 1
            continue
            
        chat_title = raw_chat_name if raw_chat_name else "未命名對話"

        # 時間處理
        created_at_str = chat.get('created_at', '')
        updated_at_str = chat.get('updated_at', '')
        start_time = None
        duration_sec = 0
        
        if created_at_str and updated_at_str:
            t_start = datetime.fromisoformat(created_at_str.replace('Z', '+00:00'))
            t_end = datetime.fromisoformat(updated_at_str.replace('Z', '+00:00'))
            start_time = t_start.strftime("%Y-%m-%d %H:%M:%S")
            duration_sec = round((t_end - t_start).total_seconds(), 1)

        total_messages = len(messages)

        # 寫入資料庫 (INSERT OR REPLACE 可用來更新已存在的紀錄)
        cursor.execute('''
        INSERT OR REPLACE INTO conversations 
        (chat_uuid, user_uuid, chat_title, start_time, duration_seconds, 
         total_messages, human_msg_count, human_chars, file_upload_count, 
         has_extended_thinking, tool_use_total) 
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (chat_uuid, account_uuid, chat_title, start_time, duration_sec,
              total_messages, human_msg_count, human_char_length, file_upload_count, 
              has_extended_thinking, tool_use_total))
        insert_count += 1
        
    conn.commit()
    print(f"🗑️ 已剃除 {skipped_count} 筆無效空對話。")
    print(f"🎉 成功寫入 {insert_count} 筆對話紀錄至資料庫！")

if __name__ == "__main__":
    # 若有 Windows 路徑跳脫字元問題，請確保使用正斜線 / 或是前方加 r
    db_conn = setup_database('iei_claude_usage.db')
    process_and_insert_data('data/conversations.json', 'data/users.json', db_conn)
    db_conn.close()