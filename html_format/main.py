import sys
import time
import webbrowser
import logging
from datetime import datetime
from pathlib import Path
import html

from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright, TimeoutError
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QListWidget, QTextEdit,
    QMessageBox, QListWidgetItem
)
from PySide6.QtCore import Qt


HTML_OUTPUT_DIR = Path.cwd()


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
QTextEdit {
    background: white;
    border: 1px solid #cbd5e1;
    border-radius: 10px;
    padding: 10px;
    selection-background-color: #3b82f6;
}
QTextEdit:focus {
    border: 1px solid #3b82f6;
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
QListWidget {
    background: white;
    border: 1px solid #cbd5e1;
    border-radius: 10px;
    padding: 6px;
}
QListWidget::item {
    padding: 8px;
    border-bottom: 1px solid #e2e8f0;
}
QListWidget::item:selected {
    background: #dbeafe;
    color: #1e3a8a;
}
"""


def resource_path(relative_path: str) -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / relative_path
    return Path(__file__).resolve().parent / relative_path


class SiteLogger:
    def __init__(self, headless=False, search_terms=None):
        self.headless = headless
        self.search_terms = search_terms or []
        self.browser = None
        self.page = None
        self.playwright = None
        self.all_tables_data = []
        self.last_html_file = None

        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler('site_actions.log', encoding='utf-8'),
                logging.StreamHandler()
            ]
        )
        self.logger = logging.getLogger(__name__)

    def setup_browser(self):
        self.playwright = sync_playwright().start()
        chrome_path = resource_path(r"browser\chrome-win64\chrome.exe")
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
        :root {{
            --primary-color: #1e3a8a;
            --secondary-color: #3b82f6;
            --accent-color: #10b981;
            --dark-bg: #0f172a;
            --light-bg: #f8fafc;
            --border-color: #e2e8f0;
            --text-primary: #1e293b;
            --shadow-md: 0 4px 6px -1px rgba(0,0,0,.1);
            --shadow-xl: 0 20px 25px -5px rgba(0,0,0,.1);
        }}
        body {{
            font-family: 'Vazirmatn', 'Segoe UI', Tahoma, sans-serif;
            font-size: 14px;
            line-height: 1.8;
            color: var(--text-primary);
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
            box-shadow: var(--shadow-xl);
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
        .meta {{
            display: flex;
            justify-content: center;
            gap: 24px;
            flex-wrap: wrap;
            margin-top: 16px;
        }}
        .section {{
            margin: 32px;
            background: white;
            border-radius: 12px;
            overflow: hidden;
            box-shadow: var(--shadow-md);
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
        .table-title {{
            font-size: 16px;
            font-weight: 600;
            color: var(--primary-color);
            margin-bottom: 16px;
            padding: 12px 20px;
            background: linear-gradient(to left, #eff6ff 0%, #dbeafe 100%);
            border-right: 5px solid var(--secondary-color);
            border-radius: 8px;
        }}
        table {{
            width: 100%;
            border-collapse: separate;
            border-spacing: 0;
            background: white;
            border-radius: 8px;
            overflow: hidden;
        }}
        td, th {{
            padding: 12px 16px;
            border-left: 1px solid var(--border-color);
            border-bottom: 1px solid var(--border-color);
            text-align: right;
            vertical-align: middle;
        }}
        tr:last-child td {{ border-bottom: none; }}
        td:first-child, th:first-child {{ background: #f8fafc; font-weight: 600; color: var(--secondary-color); }}
        .page-footer {{
            background: var(--dark-bg);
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
        <div class="meta">
            <p>تاریخ تهیه: {datetime.now().strftime('%Y/%m/%d - %H:%M:%S')}</p>
            <p>تعداد کل بخش‌ها: {len(self.all_tables_data)}</p>
        </div>
    </div>
"""

        for item in self.all_tables_data:
            html_content += f"""
    <div class="section">
        <div class="section-header">
            <h2>🔍 جستجو: {html.escape(item['search_term'])}</h2>
            <div>زمان استخراج: {html.escape(item['timestamp'])} | تعداد جداول: {len(item['tables'])}</div>
        </div>
"""
            for table_idx, table_data in enumerate(item['tables'], 1):
                html_content += f"""
        <div class="table-wrapper">
            <div class="table-title">جدول {table_idx} - {len(table_data['rows'])} ردیف</div>
            <table><tbody>
"""
                for row in table_data['rows']:
                    html_content += "<tr>" + "".join(f"<td>{html.escape(str(cell))}</td>" for cell in row) + "</tr>\n"
                html_content += """
            </tbody></table>
        </div>
"""
            html_content += "</div>\n"

        html_content += f"""
    <div class="page-footer">
        <p>🤖 تولید شده توسط حسین احمدی (بن بیگی)</p>
        <p>تعداد کل جداول استخراج شده: {sum(len(item['tables']) for item in self.all_tables_data)}</p>
    </div>
</div>
</body>
</html>"""

        with open(filename, 'w', encoding='utf-8') as f:
            f.write(html_content)

        return str(filename)

    def run_automation(self):
        try:
            self.page.goto("https://sso2.setadiran.ir/portal/login", wait_until="networkidle")
            time.sleep(2)

            self.page.get_by_role("textbox", name="شناسه کاربری").click()
            self.page.get_by_role("textbox", name="شناسه کاربری").fill("NL102844")
            time.sleep(1)

            self.page.get_by_role("textbox", name="کلمه عبور").click()
            self.page.get_by_role("textbox", name="کلمه عبور").fill("benbeygi@04")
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
        self.resize(900, 650)
        self.logger = None
        self.html_file = None

        layout = QVBoxLayout(self)
        layout.setSpacing(14)

        self.title = QLabel("سامانه اجرای فرایند")
        self.title.setObjectName("titleLabel")
        self.title.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.title)

        self.section1 = QLabel("کلمات کلیدی سرچ")
        self.section1.setObjectName("sectionLabel")
        layout.addWidget(self.section1)

        self.keyword_input = QTextEdit()
        self.keyword_input.setPlaceholderText("هر خط یک کلمه کلیدی\nمثلاً:\nکاپشن\nپیراهن\nلباس کار")
        self.keyword_input.setMinimumHeight(140)
        layout.addWidget(self.keyword_input)

        self.add_btn = QPushButton("افزودن به لیست")
        self.add_btn.clicked.connect(self.add_keywords)
        layout.addWidget(self.add_btn)

        self.keyword_list = QListWidget()
        layout.addWidget(self.keyword_list)

        btn_row = QHBoxLayout()
        self.remove_btn = QPushButton("حذف انتخاب‌شده")
        self.remove_btn.clicked.connect(self.remove_selected)
        self.run_btn = QPushButton("اجرای فرایند")
        self.run_btn.clicked.connect(self.run_process)
        self.open_html_btn = QPushButton("باز کردن HTML")
        self.open_html_btn.clicked.connect(self.open_html)
        self.open_html_btn.setEnabled(False)

        btn_row.addWidget(self.remove_btn)
        btn_row.addWidget(self.run_btn)
        btn_row.addWidget(self.open_html_btn)
        layout.addLayout(btn_row)

        self.status = QLabel("آماده")
        self.status.setAlignment(Qt.AlignRight)
        layout.addWidget(self.status)

    def add_keywords(self):
        text = self.keyword_input.toPlainText().strip()
        if not text:
            return
        items = [line.strip() for line in text.splitlines() if line.strip()]
        existing = {self.keyword_list.item(i).text() for i in range(self.keyword_list.count())}
        for item in items:
            if item not in existing:
                self.keyword_list.addItem(QListWidgetItem(item))
        self.keyword_input.clear()
        self.status.setText(f"{self.keyword_list.count()} کلمه کلیدی در لیست است.")

    def remove_selected(self):
        for item in self.keyword_list.selectedItems():
            self.keyword_list.takeItem(self.keyword_list.row(item))
        self.status.setText(f"{self.keyword_list.count()} کلمه کلیدی باقی ماند.")

    def get_terms(self):
        return [self.keyword_list.item(i).text() for i in range(self.keyword_list.count())]

    def run_process(self):
        terms = self.get_terms()
        if not terms:
            QMessageBox.warning(self, "هشدار", "حداقل یک کلمه کلیدی وارد کنید.")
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