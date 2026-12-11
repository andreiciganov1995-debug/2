import re
import time
import random
import cv2
import numpy as np
import mss
from core import get_window_monitor_info, human_click_abs, human_click_rel
from vision import get_ocr, find_template_verified, has_diamond_in_area

def find_word_and_click(hwnd, target_word, search_zone, offset_y=-15, do_click=True):
    mon_left, mon_top, mon_w, mon_h = get_window_monitor_info(hwnd)
    zx1, zy1, zx2, zy2 = search_zone
    crop_left, crop_top = int(mon_left + zx1 * mon_w), int(mon_top + zy1 * mon_h)
    crop_w, crop_h = int((zx2 - zx1) * mon_w), int((zy2 - zy1) * mon_h)

    with mss.MSS() as sct:
        screenshot = np.array(sct.grab({"left": crop_left, "top": crop_top, "width": crop_w, "height": crop_h}))
        bgr = cv2.cvtColor(screenshot, cv2.COLOR_BGRA2BGR)

    results = get_ocr().readtext(bgr, detail=1, paragraph=False)
    for box, text, conf in results:
        if target_word.lower() in text.lower():
            p1, _, p3, _ = box
            x1, y1 = p1[0], p1[1]
            x3, y3 = p3[0], p3[1]
            cx = int(crop_left + (x1 + x3) / 2)
            cy = int(crop_top + (y1 + y3) / 2 + offset_y)
            if do_click:
                human_click_abs(cx, cy, offset=4)
            return (cx, cy)
    return None

def _find_best_adena_donate_all(hwnd):
    mon_left, mon_top, mon_w, mon_h = get_window_monitor_info(hwnd)
    zx1, zy1, zx2, zy2 = 0.05, 0.76, 0.95, 0.96
    crop_left, crop_top = int(mon_left + zx1 * mon_w), int(mon_top + zy1 * mon_h)
    crop_w, crop_h = int((zx2 - zx1) * mon_w), int((zy2 - zy1) * mon_h)

    with mss.MSS() as sct:
        screenshot = np.array(sct.grab({"left": crop_left, "top": crop_top, "width": crop_w, "height": crop_h}))
        bgr = cv2.cvtColor(screenshot, cv2.COLOR_BGRA2BGR)

    results = get_ocr().readtext(bgr, detail=1, paragraph=False)

    btn_labels = []
    numbers = []
    for box, text, conf in results:
        p1, _, p3, _ = box
        x1, y1 = crop_left + p1[0], crop_top + p1[1]
        x3, y3 = crop_left + p3[0], crop_top + p3[1]
        cx, cy = int((x1 + x3) / 2), int((y1 + y3) / 2)

        if "внести" in text.lower():
            btn_labels.append((x1, y1, x3, y3, cx, cy, text))

        digits = re.sub(r"\D", "", text)
        if digits:
            numbers.append((cx, cy, int(digits)))

    best_option = None
    btn_span_w = int(0.24 * mon_w)

    for x1, y1, x3, y3, cx, cy, text in btn_labels:
        if has_diamond_in_area(x1, y1 - 4, btn_span_w, (y3 - y1) + 8):
            print(f"[Альянс] Кнопка ({cx}, {cy}) за алмазы — пропускаю")
            continue

        amount = 0
        inline_digits = re.sub(r"\D", "", text)
        if inline_digits:
            amount = int(inline_digits)
        else:
            for ncx, ncy, val in numbers:
                if (x1 - 20) <= ncx <= (x1 + btn_span_w) and abs(ncy - cy) <= 30:
                    if val > amount:
                        amount = val

        print(f"[Альянс] Найдена кнопка за адену: {amount:,} в ({cx}, {cy})")
        if amount > 0 and (best_option is None or amount > best_option[0]):
            best_option = (amount, cx + int(0.04 * mon_w), cy)

    if best_option:
        max_amount, target_x, target_y = best_option
        print(f"[Альянс] Выбираю максимальный взнос за адену: {max_amount:,}")
        return (target_x, target_y)

    return None

def process_alliance(hwnd):
    time.sleep(random.uniform(0.4, 0.9))
    human_click_rel(hwnd, 0.966, 0.074, offset=4)
    time.sleep(random.uniform(1.1, 1.6))

    if not find_word_and_click(hwnd, "Альянс", search_zone=(0.82, 0.30, 1.0, 0.65), offset_y=-15):
        human_click_rel(hwnd, 0.966, 0.074, offset=4)
        time.sleep(random.uniform(0.9, 1.3))
        return

    time.sleep(random.uniform(1.5, 2.1))

    pos_don = find_template_verified(
        hwnd, "img/clan/donate_open.png", search_zone=(0.40, 0.80, 0.68, 1.0), expected_text="взнос", min_conf=0.45
    )
    if pos_don:
        dx, dy = pos_don
        human_click_abs(dx, dy, offset=6)
        time.sleep(random.uniform(1.2, 1.7))

        best_pos = _find_best_adena_donate_all(hwnd)
        if best_pos:
            adx, ady = best_pos
            human_click_abs(adx, ady, offset=5)
            time.sleep(random.uniform(1.2, 1.8))

            ok_pos = find_template_verified(
                hwnd, "img/daily/ok_btn.png", search_zone=(0.45, 0.50, 0.75, 0.80), min_conf=0.55
            )
            if ok_pos:
                ox, oy = ok_pos
                human_click_abs(ox, oy, offset=6)
                time.sleep(random.uniform(1.1, 1.6))

        pos_close = find_template_verified(
            hwnd, "img/clan/close_donate.png", search_zone=(0.75, 0.05, 0.95, 0.25), min_conf=0.45
        )
        if pos_close:
            cx, cy = pos_close
            human_click_abs(cx, cy, offset=3)
            time.sleep(random.uniform(0.9, 1.4))

    human_click_rel(hwnd, 0.966, 0.074, offset=4)
    time.sleep(random.uniform(0.9, 1.4))
