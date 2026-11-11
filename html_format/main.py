import os
import sys
import time
import webbrowser
import logging
from datetime import datetime
from pathlib import Path
import html
import requests

from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright, TimeoutError
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QMessageBox,
    QComboBox, QLineEdit
)
from PySide6.QtCore import Qt

HTML_OUTPUT_DIR = Path.cwd() / "screenshots"
HTML_OUTPUT_DIR.mkdir(exist_ok=True)

# =========================
# تنظیمات داخلی بله
# =========================
BALE_BOT_TOKEN = os.environ["BALE_BOT_TOKEN"]
BALE_CHAT_ID = os.environ["BALE_CHAT_ID"]
BALE_API_BASE = f"https://tapi.bale.ai/bot{BALE_BOT_TOKEN}"

APP_STYLE = """
QWidget {
    background: #f3f6fb;
    font-family: Vazirmatn, Segoe UI, Tahoma, sans-serif;
    font-size: 14px;
    color: #1e293b;
}
QLabel#titleLabel {
    font-size: 22px;
    font-weight: 700;
    color: white;
    padding: 16px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #1e3a8a, stop:1 #3b82f6);
    border-radius: 12px;
}
QLabel#sectionLabel {
    font-size: 15px;
    font-weight: 600;
    color: #1e3a8a;
}
QPushButton {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #1e3a8a, stop:1 #3b82f6);
    color: white;
    border: none;
    border-radius: 10px;
    padding: 11px 16px;
    font-weight: 600;
}
QPushButton:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #1d4ed8, stop:1 #2563eb);
}
QPushButton:disabled {
    background: #94a3b8;
    color: #e2e8f0;
}
QComboBox {
    background: white;
    border: 1px solid #cbd5e1;
    border-radius: 10px;
    padding: 8px;
    font-size: 14px;
}
QLineEdit {
    background: white;
    border: 1px solid #cbd5e1;
    border-radius: 10px;
    padding: 8px;
    font-size: 14px;
}
"""

def resource_path(relative_path: str) -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / relative_path
    return Path(__file__).resolve().parent / relative_path


class BaleBotMessenger:
    def __init__(self, token: str, chat_id: str):
        self.token = token.strip()
        self.chat_id = str(chat_id).strip()
        self.base_url = f"https://tapi.bale.ai/bot{self.token}"
        self.session = requests.Session()

    def send_photo(self, image_path: str, caption: str = ""):
        url = f"{self.base_url}/sendPhoto"
        with open(image_path, "rb") as f:
            files = {"photo": (Path(image_path).name, f, "image/png")}
            data = {"chat_id": self.chat_id, "caption": caption}
            r = self.session.post(url, data=data, files=files, timeout=180)
        r.raise_for_status()
        return r.json()

    def send_document(self, file_path: str, caption: str = ""):
        url = f"{self.base_url}/sendDocument"
        with open(file_path, "rb") as f:
            files = {"document": (Path(file_path).name, f)}
            data = {"chat_id": self.chat_id, "caption": caption}
            r = self.session.post(url, data=data, files=files, timeout=180)
        r.raise_for_status()
        return r.json()

    def send_screenshot(self, file_path: str, search_term: str):
        caption = f"اسکرین‌شات نتیجه جستجو برای: {search_term}"
        try:
            return self.send_photo(file_path, caption=caption)
        except Exception:
            return self.send_document(file_path, caption=caption)


class SiteLogger:
    def __init__(self, headless=False, search_terms=None):
        self.headless = headless
        self.search_terms = search_terms or []
        self.browser = None
        self.page = None
        self.playwright = None
        self.all_tables_data = []
        self.last_html_file = None
        self.logger = logging.getLogger(__name__)
        self.bale = BaleBotMessenger(BALE_BOT_TOKEN, BALE_CHAT_ID)

        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler('site_actions.log', encoding='utf-8'),
                logging.StreamHandler()
            ]
        )

    def setup_browser(self):
        self.playwright = sync_playwright().start()
        chrome_path = resource_path(r"browser\\chrome-win64\\chrome.exe")
        if not chrome_path.exists():
            raise FileNotFoundError(f"chrome.exe پیدا نشد: {chrome_path}")

        self.browser = self.playwright.chromium.launch(
            headless=self.headless,
            executable_path=str(chrome_path),
            args=['--no-sandbox', '--disable-dev-shm-usage']
        )

        context = self.browser.new_context(
            viewport={'width': 1920, 'height': 1080},
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        )
        self.page = context.new_page()

    def scrape_table_html(self, page, term):
        try:
            self.logger.info(f"در حال استخراج جدول برای '{term}'...")
            page.wait_for_load_state("networkidle", timeout=600000)
            time.sleep(3)

            html_content = page.content()
            soup = BeautifulSoup(html_content, 'html.parser')

            target_table = None
            tables = soup.find_all('table')

            for table in tables:
                table_text = table.get_text(separator=' ', strip=True)
                if "فهرست نیازهای اعلان عمومی" in table_text or "فهرست نیازهای" in table_text:
                    target_table = table
                    break

            if not target_table:
                self.logger.warning(f"جدول هدف در '{term}' پیدا نشد")
                return None

            rows = target_table.find_all('tr')
            extracted_data = []
            seen_rows = set()
            header_found = False

            for row in rows:
                cells = row.find_all(['td', 'th'])
                row_data = [cell.get_text(strip=True) for cell in cells]

                if not any(row_data):
                    continue

                if not header_found and any(keyword in ' '.join(row_data) for keyword in ['ردیف', 'شماره نیاز', 'شرح']):
                    header_found = True
                    extracted_data.append(row_data)
                    continue

                if header_found:
                    row_key = '|'.join(row_data)
                    if row_key in seen_rows:
                        continue
                    filled_cells = [cell for cell in row_data if cell]
                    if len(filled_cells) >= 2:
                        seen_rows.add(row_key)
                        extracted_data.append(row_data)

            if len(extracted_data) <= 1:
                return None

            return {
                'search_term': term,
                'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'tables': [{
                    'headers': extracted_data[0],
                    'rows': extracted_data[1:]
                }]
            }

        except Exception as e:
            self.logger.error(f"خطا در استخراج جدول '{term}': {e}")
            return None

    def save_html_file(self):
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = HTML_OUTPUT_DIR / f"scraped_tables_{timestamp}.html"
        self.last_html_file = filename

        html_content = f"""<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>گزارش سامانه تدارکات الکترونیکی دولت - {datetime.now().strftime('%Y/%m/%d')}</title>
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Vazirmatn:wght@300;400;500;600;700&display=swap');
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{
            font-family: 'Vazirmatn', 'Segoe UI', Tahoma, sans-serif;
            font-size: 14px;
            line-height: 1.8;
            color: #1e293b;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            padding: 40px 20px;
            min-height: 100vh;
        }}
        .container {{
            max-width: 1600px;
            margin: 0 auto;
            background: #fff;
            border-radius: 16px;
            overflow: hidden;
            box-shadow: 0 20px 25px -5px rgba(0,0,0,.1);
        }}
        .page-header {{
            background: linear-gradient(135deg, #1e3a8a 0%, #3b82f6 100%);
            color: white;
            padding: 50px 40px;
            text-align: center;
        }}
        .page-header h1 {{
            font-size: 36px;
            font-weight: 700;
            margin-bottom: 15px;
        }}
        .section {{
            margin: 32px;
            background: white;
            border-radius: 12px;
            overflow: hidden;
            box-shadow: 0 4px 6px -1px rgba(0,0,0,.1);
        }}
        .section-header {{
            background: linear-gradient(135deg, #1e3a8a 0%, #3b82f6 100%);
            color: white;
            padding: 20px 30px;
            display: flex;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 12px;
        }}
        .table-wrapper {{ padding: 24px; overflow-x: auto; }}
        table {{
            width: 100%;
            border-collapse: collapse;
            background: white;
        }}
        td, th {{
            padding: 12px 16px;
            border: 1px solid #e2e8f0;
            text-align: right;
            vertical-align: middle;
        }}
        .page-footer {{
            background: #0f172a;
            color: white;
            padding: 28px 40px;
            text-align: center;
        }}
    </style>
</head>
<body>
<div class="container">
    <div class="page-header">
        <h1>📊 گزارش سامانه تدارکات الکترونیکی دولت</h1>
        <p>تاریخ تهیه: {datetime.now().strftime('%Y/%m/%d - %H:%M:%S')}</p>
    </div>
"""

        for item in self.all_tables_data:
            html_content += f"""
    <div class="section">
        <div class="section-header">
            <h2>🔍 جستجو: {html.escape(item['search_term'])}</h2>
            <div>زمان استخراج: {html.escape(item['timestamp'])}</div>
        </div>
"""
            for table_data in item['tables']:
                html_content += """
        <div class="table-wrapper">
            <table><tbody>
"""
                for row in table_data['rows']:
                    html_content += "<tr>" + "".join(f"<td>{html.escape(str(cell))}</td>" for cell in row) + "</tr>\n"
                html_content += """
            </tbody></table>
        </div>
"""
            html_content += "</div>\n"

        html_content += """
    <div class="page-footer">
        <p>تولید شده توسط برنامه شما</p>
    </div>
</div>
</body>
</html>"""

        with open(filename, 'w', encoding='utf-8') as f:
            f.write(html_content)

        return str(filename)

    def take_screenshot(self, page, search_term):
        screenshot_dir = Path.cwd() / "screenshots"
        screenshot_dir.mkdir(exist_ok=True)

        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        safe_term = search_term.replace(" ", "_").replace("/", "_").replace("\\", "_")
        screenshot_path = screenshot_dir / f"{safe_term}_{timestamp}.png"

        try:
            page.screenshot(path=str(screenshot_path), full_page=True)
            self.logger.info(f"اسکرین‌شات ذخیره شد: {screenshot_path}")
            return str(screenshot_path)
        except Exception as e:
            self.logger.error(f"خطا در گرفتن اسکرین‌شات: {e}")
            return None

    def send_to_bale(self, screenshot_path, term):
        try:
            return self.bale.send_screenshot(screenshot_path, term)
        except Exception as e:
            self.logger.error(f"خطا در ارسال به بله برای '{term}': {e}")
            return None

    def run_automation(self):
        try:
            self.page.goto("https://sso2.setadiran.ir/portal/login", wait_until="networkidle")
            time.sleep(2)

            self.page.get_by_role("textbox", name="شناسه کاربری").click()
            self.page.get_by_role("textbox", name="شناسه کاربری").fill(os.environ["SETAD_USERNAME"])
            time.sleep(1)

            self.page.get_by_role("textbox", name="کلمه عبور").click()
            self.page.get_by_role("textbox", name="کلمه عبور").fill(os.environ["SETAD_PASSWORD"])
            time.sleep(1)

            print("لطفاً کد امنیتی را وارد کنید و دکمه ورود را بزنید")
            self.page.wait_for_url("**/role-selection**", timeout=180000)
            time.sleep(2)

            self.page.get_by_text("خرید").click()
            time.sleep(2)
            self.page.get_by_role("button", name="شروع").click()
            time.sleep(3)

            try:
                frame = self.page.locator("#annoncement").content_frame
                frame.locator("div").nth(2).click()
                time.sleep(2)
            except Exception:
                pass

            for term in self.search_terms:
                try:
                    search_input = self.page.locator('input[name="purchaseNeedDto.description"]')
                    search_input.click()
                    time.sleep(0.3)
                    search_input.fill("")
                    time.sleep(0.3)
                    search_input.fill(term)
                    time.sleep(1)

                    self.page.get_by_role("button", name="جستجو", exact=True).click()
                    time.sleep(3)

                    with self.page.expect_popup(timeout=10000) as page1_info:
                        self.page.get_by_role("button", name="pdf").click()

                    page1 = page1_info.value

                    screenshot_path = self.take_screenshot(page1, term)
                    if screenshot_path:
                        self.send_to_bale(screenshot_path, term)

                    table_data = self.scrape_table_html(page1, term)
                    if table_data:
                        self.all_tables_data.append(table_data)

                    page1.close()
                    time.sleep(2)

                except Exception as e:
                    self.logger.warning(f"خطا در جستجوی '{term}': {e}")
                    continue

            if self.all_tables_data:
                return self.save_html_file()
            return None

        except Exception as e:
            self.logger.error(f"خطای کلی: {e}")
            raise

    def close(self):
        try:
            if self.page:
                self.page.close()
            if self.browser:
                self.browser.close()
            if self.playwright:
                self.playwright.stop()
        except Exception:
            pass


class App(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("اپلیکیشن اتوماسیون")
        self.resize(980, 520)
        self.logger = None
        self.html_file = None

        self.default_categories = [
            "مانتو",
            "مانتو شلوار",
            "کاپشن",
            "کاپشن شلوار",
            "دو بنده",
            "کت و شلوار",
            "پیراهن",
            "ژیله",
            "جلیقه",
            "زیر پوش",
            "جوراب",
            "کلاه",
            "کفش",
            "تی شرت",
            "کمربند",
            "ژاکت",
            "بتل",
            "البسه",
            "پوشاک",
            "لباس",
            "شورت",
            "بادی‌سوت",
            "یک‌سره خلبانی",
            "پاگون‌دار",
            "همه موارد"
        ]

        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        self.title = QLabel("سامانه اجرای فرایند")
        self.title.setObjectName("titleLabel")
        self.title.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.title)

        sel_label = QLabel("انتخاب دسته برای جستجو")
        sel_label.setObjectName("sectionLabel")
        layout.addWidget(sel_label)

        self.category_combo = QComboBox()
        for cat in self.default_categories:
            self.category_combo.addItem(cat)
        self.category_combo.setMinimumHeight(36)
        layout.addWidget(self.category_combo)

        add_row = QHBoxLayout()
        self.new_category_input = QLineEdit()
        self.new_category_input.setPlaceholderText("گزینه جدید وارد کنید")
        self.new_category_input.setMinimumHeight(36)
        self.add_new_btn = QPushButton("افزودن گزینه جدید")
        self.add_new_btn.clicked.connect(self.add_new_category)
        add_row.addWidget(self.new_category_input)
        add_row.addWidget(self.add_new_btn)
        layout.addLayout(add_row)

        btn_row = QHBoxLayout()
        self.run_btn = QPushButton("اجرای فرایند")
        self.run_btn.clicked.connect(self.run_process)
        self.open_html_btn = QPushButton("باز کردن HTML")
        self.open_html_btn.clicked.connect(self.open_html)
        self.open_html_btn.setEnabled(False)
        btn_row.addWidget(self.run_btn)
        btn_row.addWidget(self.open_html_btn)
        layout.addLayout(btn_row)

        self.status = QLabel("آماده")
        self.status.setAlignment(Qt.AlignRight)
        layout.addWidget(self.status)

    def add_new_category(self):
        new_category = self.new_category_input.text().strip()
        if not new_category:
            QMessageBox.warning(self, "هشدار", "لطفاً نام گزینه جدید را وارد کنید.")
            return
        for i in range(self.category_combo.count()):
            if self.category_combo.itemText(i) == new_category:
                QMessageBox.warning(self, "هشدار", f"گزینه '{new_category}' قبلاً وجود دارد.")
                return
        last_index = self.category_combo.count() - 1
        if self.category_combo.itemText(last_index) == "همه موارد":
            self.category_combo.insertItem(last_index, new_category)
        else:
            self.category_combo.addItem(new_category)
        self.new_category_input.clear()

    def get_selected_terms(self):
        sel = self.category_combo.currentText()
        if sel == "همه موارد":
            return [self.category_combo.itemText(i) for i in range(self.category_combo.count() - 1)]
        return [sel]

    def run_process(self):
        terms = self.get_selected_terms()
        if not terms:
            QMessageBox.warning(self, "هشدار", "هیچ گزینه‌ای برای جستجو وجود ندارد.")
            return

        self.status.setText("در حال اجرا...")
        QApplication.processEvents()

        self.logger = SiteLogger(headless=False, search_terms=terms)

        try:
            self.logger.setup_browser()
            self.html_file = self.logger.run_automation()
            if self.html_file:
                self.status.setText("فرایند با موفقیت انجام شد.")
                self.open_html_btn.setEnabled(True)
            else:
                self.status.setText("فرایند انجام شد اما خروجی HTML ساخته نشد.")
        except Exception as e:
            QMessageBox.critical(self, "خطا", str(e))
            self.status.setText("خطا در اجرا")
        finally:
            if self.logger:
                self.logger.close()

    def open_html(self):
        if self.html_file and Path(self.html_file).exists():
            webbrowser.open(Path(self.html_file).resolve().as_uri())
        else:
            QMessageBox.warning(self, "خطا", "فایل HTML پیدا نشد.")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyleSheet(APP_STYLE)
    win = App()
    win.show()
    sys.exit(app.exec())