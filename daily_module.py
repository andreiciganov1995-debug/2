import time
import random
import cv2
import numpy as np
import mss
from core import get_window_monitor_info, human_click_abs, human_click_rel
from vision import find_template_verified, has_diamond_in_area

def find_all_red_dot_tabs(hwnd):
    mon_left, mon_top, mon_w, mon_h = get_window_monitor_info(hwnd)
    crop_left, crop_top = int(mon_left + 0.82 * mon_w), int(mon_top + 0.14 * mon_h)
    crop_w, crop_h = int(0.18 * mon_w), int(0.76 * mon_h)

    with mss.MSS() as sct:
        screenshot = np.array(sct.grab({"left": crop_left, "top": crop_top, "width": crop_w, "height": crop_h}))
        hsv = cv2.cvtColor(cv2.cvtColor(screenshot, cv2.COLOR_BGRA2BGR), cv2.COLOR_BGR2HSV)

    mask = cv2.bitwise_or(
        cv2.inRange(hsv, np.array((0, 150, 150), dtype=np.uint8), np.array((10, 255, 255), dtype=np.uint8)),
        cv2.inRange(hsv, np.array((170, 150, 150), dtype=np.uint8), np.array((180, 255, 255), dtype=np.uint8))
    )
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    tabs = []
    for cnt in contours:
        if 20 <= cv2.contourArea(cnt) <= 500:
            x, y, w, h = cv2.boundingRect(cnt)
            tabs.append((crop_left + x - int(0.05 * mon_w), crop_top + y + h // 2))

    tabs.sort(key=lambda pt: pt)
    return tabs

def claim_safe_bonus(hwnd):
    if find_template_verified(hwnd, "img/daily/buy_diamond.png", search_zone=(0.55, 0.35, 0.88, 0.60), min_conf=0.55):
        return False

    pos = find_template_verified(hwnd, "img/daily/claim_bonus.png", search_zone=(0.55, 0.35, 0.88, 0.60), min_conf=0.45)
    if pos:
        cx, cy = pos
        if has_diamond_in_area(cx - 140, cy - 35, 280, 70):
            print("[СТОП Бонусы] Обнаружен алмаз на кнопке — клик заблокирован!")
            return False

        human_click_abs(cx, cy, offset=6)
        time.sleep(random.uniform(1.0, 1.4))

        ok_pos = find_template_verified(hwnd, "img/daily/ok_btn.png", search_zone=(0.45, 0.50, 0.75, 0.80), min_conf=0.55)
        if ok_pos:
            ox, oy = ok_pos
            human_click_abs(ox, oy, offset=6)
            time.sleep(random.uniform(1.0, 1.4))

        return True
    return False

def collect_daily_bonus(hwnd):
    human_click_rel(hwnd, 0.966, 0.074, offset=4)
    time.sleep(random.uniform(1.2, 1.7))

    pos_icon = find_template_verified(
        hwnd, "img/daily/bonus_icon.png", search_zone=(0.70, 0.35, 1.0, 0.70), expected_text="Бонусы", min_conf=0.40
    )
    if pos_icon:
        ix, iy = pos_icon
        human_click_abs(ix, iy, offset=4)
        time.sleep(random.uniform(1.5, 2.0))

        claim_safe_bonus(hwnd)

        tabs = find_all_red_dot_tabs(hwnd)
        for tx, ty in tabs:
            human_click_abs(tx, ty, offset=5)
            time.sleep(random.uniform(1.0, 1.4))
            claim_safe_bonus(hwnd)

        human_click_rel(hwnd, 0.966, 0.074, offset=4)
        time.sleep(random.uniform(0.9, 1.3))
    else:
        human_click_rel(hwnd, 0.966, 0.074, offset=4)
        time.sleep(random.uniform(0.8, 1.1))
