import requests

# 1. توکن خود را اینجا قرار دهید
TOKEN = "1463482268:uP72RxCRu_Ge6avnTMwaPe6n08E4zoKZaEA"
BASE_URL = f"https://tapi.bale.ai/bot{TOKEN}"

def get_me():
    # تست اتصال ربات
    url = f"{BASE_URL}/getMe"
    response = requests.get(url)
    print("اطلاعات ربات:", response.json())

def get_chat_id():
    # دریافت پیام‌های جدید برای پیدا کردن شناسه چت
    # ابتدا در بله به ربات خود یک پیام (مثلاً "سلام") بفرستید
    url = f"{BASE_URL}/getUpdates"
    response = requests.get(url)
    data = response.json()
    
    if data['ok'] and data['result']:
        # برداشتن chat_id از آخرین پیام
        chat_id = data['result'][-1]['message']['chat']['id']
        print(f"شناسه چت (chat_id) شما: {chat_id}")
        return chat_id
    else:
        print("هنوز پیامی برای ربات ارسال نشده یا خطایی رخ داده است.")
        return None

def send_message(chat_id, text):
    # ارسال پیام
    url = f"{BASE_URL}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": text
    }
    response = requests.post(url, json=payload)
    print("نتیجه ارسال:", response.json())

# --- اجرای تست ---
get_me()
chat_id = get_chat_id()

if chat_id:
    send_message(chat_id, "سلام! این یک پیام تست از کد است.")
