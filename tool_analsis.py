import json

def analyze_content_types(file_path):
    # 使用 set (集合) 來確保我們只記錄「不重複」的組合
    unique_combinations = set()
    
    try:
        # 使用正斜線避免 Windows 路徑跳脫字元錯誤
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except Exception as e:
        print(f"讀取檔案失敗: {e}")
        return

    # 遍歷所有對話
    for chat in data:
        messages = chat.get('chat_messages', [])
        
        # 遍歷對話中的所有訊息
        for msg in messages:
            contents = msg.get('content', [])
            if not isinstance(contents, list):
                continue
            
            # 遍歷訊息中的所有內容區塊
            for block in contents:
                if isinstance(block, dict):
                    b_type = block.get('type', '沒有 type 欄位')
                    # 如果不是工具，通常不會有 name，所以給個預設值
                    b_name = block.get('name', 'N/A (非工具，無名稱)') 
                    
                    # 將組合加入集合中
                    unique_combinations.add((b_type, b_name))
    
    # 輸出結果
    print("📊 掃描完成！以下是您的歷史紀錄中出現過的所有 Type 與 Name 組合：\n")
    print(f"{'Type (類型)':<25} | {'Name (名稱 / 工具名)'}")
    print("-" * 55)
    
    # 將結果排序後印出，讓畫面更乾淨
    for b_type, b_name in sorted(unique_combinations):
        print(f"{b_type:<25} | {b_name}")

if __name__ == "__main__":
    # 指向你本地端的檔案路徑
    analyze_content_types('data/conversations.json')