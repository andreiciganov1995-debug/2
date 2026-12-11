import os
import time
import random
import threading
import warnings
warnings.filterwarnings("ignore")

import cv2
import numpy as np
import mss
import pydirectinput
from core import BASE_W, BASE_H, get_window_monitor_info, human_move, human_click_abs, human_click_rel

_READER = None
_OCR_LOCK = threading.Lock()

def get_ocr():
    global _READER
    with _OCR_LOCK:
        if _READER is None:
            import torch
            torch.set_num_threads(2)
            import easyocr
            _READER = easyocr.Reader(['ru'], gpu=False, verbose=False)
    return _READER

threading.Thread(target=get_ocr, daemon=True).start()

def has_diamond_in_area(left, top, width, height):
    with mss.MSS() as sct:
        screenshot = np.array(sct.grab({
            "left": max(0, int(left)),
            "top": max(0, int(top)),
            "width": max(10, int(width)),
            "height": max(10, int(height))
        }))
        bgr = cv2.cvtColor(screenshot, cv2.COLOR_BGRA2BGR)

    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    blue_mask = cv2.inRange(hsv, np.array((90, 65, 110), dtype=np.uint8), np.array((135, 255, 255), dtype=np.uint8))
    if cv2.countNonZero(blue_mask) > 18:
        return True

    tmpl_path = "img/alliance/diamond_icon.png"
    if os.path.exists(tmpl_path):
        tmpl = cv2.imread(tmpl_path, cv2.IMREAD_COLOR)
        if tmpl is not None:
            th, tw = tmpl.shape[:2]
            sh, sw = bgr.shape[:2]
            for scale in (1.0, 0.85, 1.15, 0.75, 1.25):
                nw, nh = int(tw * scale), int(th * scale)
                if nw < 6 or nh < 6 or nw >= sw or nh >= sh:
                    continue
                t_scaled = tmpl if scale == 1.0 else cv2.resize(tmpl, (nw, nh), interpolation=cv2.INTER_AREA)
                res = cv2.matchTemplate(bgr, t_scaled, cv2.TM_CCOEFF_NORMED)
                _, max_val, _, _ = cv2.minMaxLoc(res)
                if max_val >= 0.58:
                    return True

    return False

def read_text_around(cx, cy, pad_x=110, pad_y=65):
    with mss.MSS() as sct:
        left = max(0, int(cx - pad_x))
        top = max(0, int(cy - pad_y))
        screenshot = np.array(sct.grab({"left": left, "top": top, "width": pad_x * 2, "height": pad_y * 2}))
        bgr = cv2.cvtColor(screenshot, cv2.COLOR_BGRA2BGR)

    results = get_ocr().readtext(bgr, detail=0)
    return " ".join(results).lower()

def find_template_verified(hwnd, template_path, search_zone, expected_text=None, min_conf=0.45, pad_x=110, pad_y=65, use_edges=False):
    if not os.path.exists(template_path):
        print(f"[Шаблон] Файл не найден: {template_path}")
        return None
    template = cv2.imread(template_path, cv2.IMREAD_COLOR)
    if template is None:
        return None

    mon_left, mon_top, mon_w, mon_h = get_window_monitor_info(hwnd)
    zx1, zy1, zx2, zy2 = search_zone
    crop_left, crop_top = int(mon_left + zx1 * mon_w), int(mon_top + zy1 * mon_h)
    crop_w, crop_h = int((zx2 - zx1) * mon_w), int((zy2 - zy1) * mon_h)

    with mss.MSS() as sct:
        screenshot = np.array(sct.grab({"left": crop_left, "top": crop_top, "width": crop_w, "height": crop_h}))
        screen_bgr = cv2.cvtColor(screenshot, cv2.COLOR_BGRA2BGR)

    if use_edges:
        screen_proc = cv2.Canny(cv2.cvtColor(screen_bgr, cv2.COLOR_BGR2GRAY), 50, 150)
        tmpl_base = cv2.Canny(cv2.cvtColor(template, cv2.COLOR_BGR2GRAY), 50, 150)
    else:
        screen_proc, tmpl_base = screen_bgr, template

    th, tw = tmpl_base.shape[:2]
    sh, sw = screen_proc.shape[:2]
    best_val = -1.0
    best_loc = None
    best_size = (tw, th)

    for scale in (1.0, 0.85, 1.15, 0.75, 1.25, 1.35, 0.92, 1.08):
        nw = int(tw * scale)
        nh = int(th * scale)
        if nw < 8 or nh < 8 or nw >= sw or nh >= sh:
            continue
        tmpl_scaled = tmpl_base if scale == 1.0 else cv2.resize(tmpl_base, (nw, nh), interpolation=cv2.INTER_AREA)
        res = cv2.matchTemplate(screen_proc, tmpl_scaled, cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(res)
        if max_val > best_val:
            best_val = max_val
            best_loc = max_loc
            best_size = (nw, nh)
        if best_val >= 0.80:
            break

    print(f"[Шаблон] {os.path.basename(template_path)} -> {best_val:.2f}")
    if best_val < min_conf or best_loc is None:
        return None

    loc_x, loc_y = best_loc
    w, h = best_size
    cx, cy = crop_left + loc_x + w // 2, crop_top + loc_y + h // 2

    if expected_text:
        found_text = read_text_around(cx, cy, pad_x=pad_x, pad_y=pad_y)
        if expected_text.lower() not in found_text:
            return None

    return (cx, cy)

def click_text(hwnd, target_word, search_zone, offset_y=0):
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
            x1, y1 = p1
            x3, y3 = p3
            cx = int(crop_left + (x1 + x3) / 2)
            cy = int(crop_top + (y1 + y3) / 2 + offset_y)
            print(f"[OCR Клик] '{text}' -> ({cx}, {cy})")
            human_click_abs(cx, cy, offset=4)
            return (cx, cy)

    print(f"[OCR] Не нашел слово '{target_word}'")
    return None

def unlock_eco_mode(hwnd):
    time.sleep(random.uniform(0.3, 0.7))
    pos = find_template_verified(
        hwnd, "img/system/lock.png", search_zone=(0.40, 0.35, 0.60, 0.65), min_conf=0.55, use_edges=False
    )
    if pos:
        x, y = pos
        _, _, mon_w, _ = get_window_monitor_info(hwnd)
        start_x, start_y = x + random.randint(-20, 20), y + random.randint(-20, 20)
        human_move(start_x, start_y)
        time.sleep(random.uniform(0.15, 0.35))
        pydirectinput.mouseDown()
        time.sleep(random.uniform(0.10, 0.22))

        dist = int(random.randint(290, 420) * (mon_w / BASE_W))
        end_x = start_x + random.choice([-1, 1]) * dist
        end_y = start_y + random.randint(-60, 60)

        human_move(end_x, end_y)
        time.sleep(random.uniform(0.08, 0.20))
        pydirectinput.mouseUp()
        time.sleep(random.uniform(1.8, 2.5))

def lock_eco_mode(hwnd):
    time.sleep(random.uniform(1.4, 2.1))
    zone = (0.0, 0.20, 0.14, 0.80)
    pos = find_template_verified(hwnd, "img/system/eco_menu.png", search_zone=zone, min_conf=0.40, use_edges=False)
    if not pos:
        pos = find_template_verified(hwnd, "img/system/eco_menu.png", search_zone=zone, min_conf=0.28, use_edges=True)

    if pos:
        x, y = pos
        human_click_abs(x, y, offset=2)
        time.sleep(random.uniform(1.1, 1.6))

        pos_confirm = find_template_verified(
            hwnd, "img/system/eco_confirm.png", search_zone=(0.25, 0.20, 0.75, 0.80), min_conf=0.45
        )
        if pos_confirm:
            cx, cy = pos_confirm
            human_click_abs(cx, cy, offset=8)
            time.sleep(random.uniform(1.2, 1.7))
        else:
            click_text(hwnd, "экономии энергии", search_zone=(0.25, 0.20, 0.75, 0.80))
            time.sleep(random.uniform(1.2, 1.7))
