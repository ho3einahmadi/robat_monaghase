import os
import time
from datetime import datetime
from playwright.sync_api import sync_playwright, TimeoutError
import logging

class SiteLogger:
    def __init__(self, headless=False):
        self.headless = headless
        self.browser = None
        self.page = None
        self.playwright = None
        
        # تنظیم لاگر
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
        """راه‌اندازی مرورگر"""
        self.playwright = sync_playwright().start()
        self.browser = self.playwright.chromium.launch(
            headless=self.headless,
            args=['--no-sandbox', '--disable-dev-shm-usage']
        )
        context = self.browser.new_context(
            viewport={'width': 1920, 'height': 1080},
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        )
        self.page = context.new_page()
        
        # تنظیم شنودگرها
        self.page.on("load", lambda: self.logger.info(f"صفحه بارگذاری شد: {self.page.url}"))
        self.page.on("pageerror", lambda err: self.logger.error(f"خطای صفحه: {err}"))
        self.page.on("console", lambda msg: self.logger.debug(f"Console: {msg.text}"))

    def run_automation(self):
        """اجرای سناریوی اتوماسیون"""
        try:
            self.logger.info("=" * 60)
            self.logger.info("شروع سناریوی اتوماسیون")
            self.logger.info("=" * 60)
            
            # ورود به سایت
            self.logger.info("ورود به صفحه لاگین")
            self.page.goto("https://sso2.setadiran.ir/portal/login", wait_until="networkidle")
            time.sleep(2)
            
            # ورود اطلاعات کاربری
            self.logger.info("وارد کردن شناسه کاربری")
            self.page.get_by_role("textbox", name="شناسه کاربری").click()
            self.page.get_by_role("textbox", name="شناسه کاربری").fill(os.environ["SETAD_USERNAME"])
            time.sleep(1)
            
            self.logger.info("وارد کردن کلمه عبور")
            self.page.get_by_role("textbox", name="کلمه عبور").click()
            self.page.get_by_role("textbox", name="کلمه عبور").fill(os.environ["SETAD_PASSWORD"])
            time.sleep(1)
            
            # انتظار برای ورود دستی کد امنیتی
            self.logger.info("منتظر ورود دستی کاربر...")
            print("\n" + "=" * 60)
            print("⏳ لطفاً کد امنیتی را وارد کنید و دکمه ورود را بزنید")
            print("⏳ اسکریپت خودکار منتظر می‌ماند...")
            print("=" * 60 + "\n")
            
            # انتظار تا URL تغییر کند
            try:
                self.page.wait_for_url("**/role-selection**", timeout=180000)
                self.logger.info("✅ ورود موفقیت‌آمیز بود")
                time.sleep(2)
            except TimeoutError:
                self.logger.error("❌ زمان انتظار برای ورود تمام شد")
                raise
            
            # انتخاب نقش خرید
            self.logger.info("انتخاب نقش خرید")
            self.page.get_by_text("خرید").click()
            time.sleep(2)
            
            # کلیک روی دکمه شروع
            self.logger.info("کلیک روی دکمه شروع")
            self.page.get_by_role("button", name="شروع").click()
            time.sleep(3)
            
            # کلیک در iframe
            try:
                self.logger.info("کلیک در iframe")
                frame = self.page.locator("#annoncement").content_frame
                frame.locator("div").nth(2).click()
                time.sleep(2)
            except Exception as e:
                self.logger.warning(f"iframe پیدا نشد یا کلیک نشد: {e}")
            
            # لیست کلمات جستجو
            search_terms = [
                "مانتو",
                "مانتو شلوار",
                "تیشرت",
                "کاپشن",
                "کاپشن شلوار",
                "دوبنده",
                "کت و شلوار",
                "پیراهن",
                "ژیله",
                "جلیقه",
                "زیرپوش",
                "جوراب"
            ]
            
            for term in search_terms:
                try:
                    self.logger.info(f"جستجوی '{term}'")
                    
                    # پر کردن فیلد جستجو
                    search_input = self.page.locator('input[name="purchaseNeedDto.description"]')
                    search_input.click()
                    time.sleep(0.5)
                    search_input.fill("")
                    time.sleep(0.5)
                    search_input.fill(term)
                    time.sleep(1)
                    
                    # کلیک روی دکمه جستجو
                    self.page.get_by_role("button", name="جستجو", exact=True).click()
                    time.sleep(3)
                    
                    # دانلود PDF با مدیریت خطا
                    try:
                        self.logger.info(f"تلاش برای دانلود PDF برای '{term}'")
                        
                        with self.page.expect_popup(timeout=5000) as page1_info:
                            self.page.get_by_role("button", name="pdf").click()
                        
                        page1 = page1_info.value
                        time.sleep(2)
                        
                        # اسکرین‌شات از صفحه PDF
                        screenshot_path = f"pdf_{term.replace(' ', '_')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
                        page1.screenshot(path=screenshot_path)
                        self.logger.info(f"✅ اسکرین‌شات PDF ذخیره شد: {screenshot_path}")
                        
                        page1.close()
                        self.logger.info(f"✅ PDF برای '{term}' پردازش شد")
                        
                    except TimeoutError:
                        self.logger.warning(f"⚠️  پاپ‌آپ PDF برای '{term}' باز نشد - ادامه جستجو")
                    except Exception as e:
                        self.logger.warning(f"⚠️  خطا در پردازش PDF برای '{term}': {e} - ادامه جستجو")
                    
                    self.logger.info(f"✅ جستجوی '{term}' تکمیل شد")
                    time.sleep(2)
                    
                except Exception as e:
                    self.logger.error(f"❌ خطا در جستجوی '{term}': {e}")
                    self.page.screenshot(path=f"error_{term.replace(' ', '_')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png")
                    continue
            
            self.logger.info("=" * 60)
            self.logger.info("✅ سناریو با موفقیت تکمیل شد")
            self.logger.info("=" * 60)
            
        except Exception as e:
            self.logger.error(f"❌ خطای کلی: {e}")
            self.page.screenshot(path=f"error_final_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png")
            raise

    def close(self):
        """بستن مرورگر"""
        try:
            if self.page:
                self.page.close()
            if self.browser:
                self.browser.close()
            if self.playwright:
                self.playwright.stop()
            self.logger.info("مرورگر بسته شد")
        except Exception as e:
            self.logger.error(f"خطا در بستن مرورگر: {e}")

def main():
    logger = SiteLogger(headless=False)  # headless=True برای اجرای پشت صحنه
    
    try:
        logger.setup_browser()
        logger.run_automation()
    except KeyboardInterrupt:
        print("\n⚠️  اجرا توسط کاربر متوقف شد")
    except Exception as e:
        print(f"❌ خطا: {e}")
    finally:
        logger.close()

if __name__ == "__main__":
    main()



