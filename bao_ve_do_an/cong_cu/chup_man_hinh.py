"""Chụp ảnh thật của Website công khai, trang Quản trị và ứng dụng Flutter (bản web) bằng Edge.

Cần: Flask chạy ở http://127.0.0.1:5000, bản web Flutter ở http://127.0.0.1:8080.
Tài khoản quản trị đọc từ biến môi trường DEMO_ADMIN_FILE (file JSON {"user", "password"}).
Chạy: python bao_ve_do_an/cong_cu/chup_man_hinh.py [web|admin|app ...]
"""
import json
import os
import sys
import time

from playwright.sync_api import sync_playwright

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "anh")
os.makedirs(OUT, exist_ok=True)
WEB = "http://127.0.0.1:5000"
APP = "http://127.0.0.1:8080"


def shot(page, name, **kw):
    path = os.path.join(OUT, name)
    page.screenshot(path=path, **kw)
    print("saved", path)


def public_site(browser):
    ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1.5,
                              locale="vi-VN", geolocation={"latitude": 10.9757, "longitude": 106.6817},
                              permissions=["geolocation"])
    page = ctx.new_page()
    page.goto(WEB + "/", wait_until="networkidle")
    time.sleep(6)
    for sel in ("#defer-user-location",):
        if page.locator(sel).is_visible():
            page.click(sel)
    time.sleep(2)
    shot(page, "web_cong_khai_dau.png")
    shot(page, "web_cong_khai_toan_trang.png", full_page=True)
    # Tìm đường tránh nóng/mưa: nhập tọa độ (form cho phép "vĩ độ, kinh độ").
    page.click("#rain-planner summary")
    time.sleep(1)
    page.fill("#route-start", "10.9757, 106.6817")
    page.click("#search-route-start")
    time.sleep(3)
    page.fill("#route-end", "10.9805, 106.6519")
    page.click("#search-route-end")
    time.sleep(3)
    page.click("#find-rain-route")
    page.wait_for_selector("#rain-route-results:not([hidden])", timeout=90000)
    time.sleep(4)
    page.locator("#rain-planner").scroll_into_view_if_needed()
    shot(page, "web_tim_duong.png", full_page=True)
    ctx.close()


def admin_site(browser):
    cred = json.load(open(os.environ["DEMO_ADMIN_FILE"], encoding="utf-8"))
    ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1.5, locale="vi-VN")
    page = ctx.new_page()
    page.goto(WEB + "/admin", wait_until="networkidle")
    shot(page, "admin_dang_nhap.png")
    page.fill("#username", cred["user"])
    page.fill("#password", cred["password"])
    page.click("button[type=submit]")
    page.wait_for_load_state("networkidle")
    time.sleep(6)
    shot(page, "admin_dau.png")
    shot(page, "admin_toan_trang.png", full_page=True)
    page.click("#open-selected-detail")
    time.sleep(3)
    shot(page, "admin_chi_tiet_thiet_bi.png")
    page.keyboard.press("Escape")
    time.sleep(1)
    for tab in ("forecast", "devices", "history"):
        page.click(f"[data-admin-tab={tab}]")
        time.sleep(5)
        shot(page, f"admin_{tab}.png", full_page=True)
    ctx.close()


def flutter_app(browser):
    ctx = browser.new_context(viewport={"width": 412, "height": 892}, device_scale_factor=2.5, locale="vi-VN",
                              geolocation={"latitude": 10.9757, "longitude": 106.6817}, permissions=["geolocation"])
    page = ctx.new_page()
    page.goto(APP + "/", wait_until="load", timeout=90000)
    time.sleep(20)
    shot(page, "app_mo_dau.png")
    # Thanh tab dưới (tọa độ CSS px trên khung 412x892).
    for name, x in (("app_ban_do.png", 154), ("app_canh_bao.png", 257), ("app_cai_dat.png", 360)):
        page.mouse.click(x, 848)
        time.sleep(15 if "ban_do" in name else 6)
        shot(page, name)
    page.mouse.click(51, 848)
    time.sleep(4)
    page.mouse.click(368, 766)  # nút trợ lý giọng nói
    time.sleep(5)
    shot(page, "app_tro_ly.png")
    time.sleep(8)
    page.mouse.click(165, 846)  # nút bàn phím: gõ câu hỏi thay vì nói
    time.sleep(2)
    page.mouse.click(206, 800)
    page.keyboard.type("chỉ số nóng bức ở Thủ Dầu Một thế nào", delay=40)
    page.keyboard.press("Enter")
    time.sleep(12)
    shot(page, "app_tro_ly_tra_loi.png")
    ctx.close()


def main():
    which = set(sys.argv[1:]) or {"web", "admin", "app"}
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True)
        if "web" in which:
            public_site(browser)
        if "admin" in which:
            admin_site(browser)
        if "app" in which:
            flutter_app(browser)
        browser.close()


if __name__ == "__main__":
    main()
