import time
import random
import cv2
import numpy as np
import mss
from core import get_window_monitor_info, human_click_abs, human_click_rel
from vision import get_ocr, find_template_verified, click_text

def _find_cancel_button(hwnd):
    pos_cancel = find_template_verified(
        hwnd, "img/shop/cancel_buy.png", search_zone=(0.25, 0.75, 0.55, 0.95), min_conf=0.45
    )
    if pos_cancel:
        return pos_cancel

    mon_left, mon_top, mon_w, mon_h = get_window_monitor_info(hwnd)
    zx1, zy1, zx2, zy2 = 0.25, 0.75, 0.55, 0.95
    crop_left, crop_top = int(mon_left + zx1 * mon_w), int(mon_top + zy1 * mon_h)
    crop_w, crop_h = int((zx2 - zx1) * mon_w), int((zy2 - zy1) * mon_h)

    with mss.MSS() as sct:
        screenshot = np.array(sct.grab({"left": crop_left, "top": crop_top, "width": crop_w, "height": crop_h}))
        bgr = cv2.cvtColor(screenshot, cv2.COLOR_BGRA2BGR)

    for box, text, _ in get_ocr().readtext(bgr, detail=1, paragraph=False):
        if "отмена" in text.lower():
            p1, _, p3, _ = box
            cx = int(crop_left + (p1[0] + p3[0]) / 2)
            cy = int(crop_top + (p1[1] + p3[1]) / 2)
            return (cx, cy)
    return None

def _click_cancel_buy(hwnd):
    time.sleep(random.uniform(0.4, 0.8))
    pos_cancel = _find_cancel_button(hwnd)
    if pos_cancel:
        cx, cy = pos_cancel
        human_click_abs(cx, cy, offset=5)
        time.sleep(random.uniform(1.0, 1.5))
        return True
    return False

def buy_current_section(hwnd):
    time.sleep(random.uniform(0.5, 1.0))
    if click_text(hwnd, "Купить все", search_zone=(0.75, 0.80, 0.99, 0.98)):
        time.sleep(random.uniform(1.4, 2.0))

        # Если окно не открылось (нет доступных товаров) — сразу выходим
        if not _find_cancel_button(hwnd):
            return

        # Если "Цена 0" (всё уже куплено) — жмём "Отмена"
        if find_template_verified(hwnd, "img/shop/zero_price.png", search_zone=(0.35, 0.68, 0.65, 0.84), min_conf=0.50):
            _click_cancel_buy(hwnd)
            return

        # Иначе жмём "Купить" и просто ждём завершения покупки (без лишних проверок "Отмены")
        if click_text(hwnd, "Купить", search_zone=(0.45, 0.75, 0.75, 0.95)):
            time.sleep(random.uniform(6.5, 7.8))

def process_shop(hwnd):
    time.sleep(random.uniform(0.4, 0.9))
    if not click_text(hwnd, "Магазин", search_zone=(0.70, 0.02, 1.0, 0.90), offset_y=-15):
        human_click_rel(hwnd, 0.966, 0.074, offset=4)
        time.sleep(random.uniform(1.1, 1.6))
        if not click_text(hwnd, "Магазин", search_zone=(0.70, 0.05, 1.0, 0.90), offset_y=-15):
            return

    time.sleep(random.uniform(4.5, 5.5))

    if click_text(hwnd, "не показывать", search_zone=(0.10, 0.65, 0.55, 0.90)):
        time.sleep(random.uniform(1.1, 1.6))

    if click_text(hwnd, "Адены", search_zone=(0.30, 0.10, 0.60, 0.22)):
        time.sleep(random.uniform(1.3, 1.9))

        if click_text(hwnd, "Пандоры", search_zone=(0.80, 0.18, 0.99, 0.50)):
            time.sleep(random.uniform(1.1, 1.6))
            buy_current_section(hwnd)

        if click_text(hwnd, "Леи", search_zone=(0.80, 0.22, 0.99, 0.65)):
            time.sleep(random.uniform(1.1, 1.6))
            buy_current_section(hwnd)

    time.sleep(random.uniform(0.6, 1.1))
    pos_exit = find_template_verified(
        hwnd, "img/shop/exit_shop.png", search_zone=(0.90, 0.02, 1.0, 0.14), min_conf=0.45
    )
    if pos_exit:
        ex, ey = pos_exit
        human_click_abs(ex, ey, offset=4)
        time.sleep(random.uniform(1.2, 1.8))
