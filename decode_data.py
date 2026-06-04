import json

def parse_claude_history(file_path):
    # 讀取 JSON 檔案
    with open(file_path, 'r', encoding='utf-8') as f:
        conversations = json.load(f)
    
    # 建立一個文字檔來儲存整理後的結果
    with open('整理後的對話紀錄.txt', 'w', encoding='utf-8') as out_file:
        
        # 遍歷每一個對話群組
        for chat in conversations:
            title = chat.get('name', '未命名對話')
            created_at = chat.get('created_at', '')[:10] # 只取日期部分 YYYY-MM-DD
            
            # 寫入標題
            out_file.write(f"=== 對話主題：{title} ({created_at}) ===\n")
            
            # 遍歷對話中的每一則訊息
            for msg in chat.get('chat_messages', []):
                # 判斷發送者是人類還是 AI
                sender = "你" if msg.get('sender') == 'human' else "Claude"
                text = msg.get('text', '').strip()
                
                # 寫入對話內容
                out_file.write(f"[{sender}]:\n{text}\n\n")
            
            out_file.write("-" * 50 + "\n\n")
            
    print("整理完成！請查看同目錄下的「整理後的對話紀錄.txt」。")

# 執行函式
parse_claude_history('data\conversations.json')