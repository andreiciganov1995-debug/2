import os
import re
import time
import random
import cv2
import numpy as np
import mss
import win32api
import win32con
from core import get_window_monitor_info, human_move, human_click_abs, human_click_rel, human_idle
from vision import get_ocr, find_template_verified, click_text

TEMP_LOT_PATH = "img/auction/temp_lot.png"

def _ocr_zone(hwnd, zone):
    mon_left, mon_top, mon_w, mon_h = get_window_monitor_info(hwnd)
    zx1, zy1, zx2, zy2 = zone
    crop_left = int(mon_left + zx1 * mon_w)
    crop_top = int(mon_top + zy1 * mon_h)
    crop_w = max(10, int((zx2 - zx1) * mon_w))
    crop_h = max(10, int((zy2 - zy1) * mon_h))

    with mss.MSS() as sct:
        screenshot = np.array(sct.grab({"left": crop_left, "top": crop_top, "width": crop_w, "height": crop_h}))
        bgr = cv2.cvtColor(screenshot, cv2.COLOR_BGRA2BGR)

    results = []
    for box, text, conf in get_ocr().readtext(bgr, detail=1, paragraph=False):
        p1, _, p3, _ = box
        x1, y1 = p1
        x3, y3 = p3
        cx = int(crop_left + (x1 + x3) / 2)
        cy = int(crop_top + (y1 + y3) / 2)
        rel_x = (cx - mon_left) / mon_w
        rel_y = (cy - mon_top) / mon_h
        results.append((cx, cy, rel_x, rel_y, text.strip()))
    return results

def _grab_inventory_bgr(hwnd):
    mon_left, mon_top, mon_w, mon_h = get_window_monitor_info(hwnd)
    left = int(mon_left + 0.73 * mon_w)
    top = int(mon_top + 0.25 * mon_h)
    w = max(20, int(0.25 * mon_w))
    h = max(20, int(0.68 * mon_h))
    with mss.MSS() as sct:
        shot = np.array(sct.grab({"left": left, "top": top, "width": w, "height": h}))
        return cv2.cvtColor(shot, cv2.COLOR_BGRA2BGR)

def _save_row_icon_core_temp(hwnd, btn_ry):
    os.makedirs(os.path.dirname(TEMP_LOT_PATH), exist_ok=True)
    mon_left, mon_top, mon_w, mon_h = get_window_monitor_info(hwnd)
    cx = int(mon_left + 0.128 * mon_w)
    cy = int(mon_top + (btn_ry - 0.018) * mon_h)
    half_w = max(10, int(0.011 * mon_w))
    half_h = max(10, int(0.018 * mon_h))

    with mss.MSS() as sct:
        shot = np.array(sct.grab({
            "left": max(0, cx - half_w),
            "top": max(0, cy - half_h),
            "width": half_w * 2,
            "height": half_h * 2
        }))
        core = cv2.cvtColor(shot, cv2.COLOR_BGRA2BGR)
    cv2.imwrite(TEMP_LOT_PATH, core)

def _delete_temp_icon():
    pass

def _is_blocked_or_equipped_slot(hwnd, rx, ry):
    mon_left, mon_top, mon_w, mon_h = get_window_monitor_info(hwnd)
    cx, cy = int(mon_left + rx * mon_w), int(mon_top + ry * mon_h)
    half_w, half_h = int(0.025 * mon_w), int(0.045 * mon_h)

    with mss.MSS() as sct:
        patch = np.array(sct.grab({
            "left": max(0, cx - half_w),
            "top": max(0, cy - half_h),
            "width": half_w * 2,
            "height": half_h * 2
        }))
        bgr = cv2.cvtColor(patch, cv2.COLOR_BGRA2BGR)
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)

    ph, pw = gray.shape
    tl_corner = gray[0:int(ph * 0.28), 0:int(pw * 0.28)]
    if tl_corner.size > 0 and float(np.mean(tl_corner)) > 125.0:
        return True

    b, g, r = cv2.split(bgr)
    red_tint = float(np.mean(r)) - float(np.mean(g))
    if red_tint > 22.0 and float(np.mean(gray)) < 85.0:
        return True

    return False

def _has_white_stack_number(hwnd, rx, ry):
    mon_left, mon_top, mon_w, mon_h = get_window_monitor_info(hwnd)
    cx, cy = int(mon_left + rx * mon_w), int(mon_top + ry * mon_h)
    half_w, half_h = int(0.025 * mon_w), int(0.045 * mon_h)

    with mss.MSS() as sct:
        patch = np.array(sct.grab({
            "left": max(0, cx - half_w),
            "top": max(0, cy - half_h),
            "width": half_w * 2,
            "height": half_h * 2
        }))
        bgr = cv2.cvtColor(patch, cv2.COLOR_BGRA2BGR)

    ph, pw, _ = bgr.shape
    br = bgr[int(ph * 0.65):ph, int(pw * 0.42):pw]
    if br.size == 0:
        return False
    b, g, r = cv2.split(br)
    white_px = np.sum((r > 195) & (g > 195) & (b > 195))
    return int(white_px) >= 16

def _find_changed_inventory_slot(hwnd, inv_before_bgr, inv_after_bgr, expect_stack=False):
    if inv_before_bgr is None or inv_after_bgr is None:
        return None
    if inv_before_bgr.shape != inv_after_bgr.shape:
        return None

    diff = cv2.absdiff(inv_before_bgr, inv_after_bgr)
    diff_gray = cv2.cvtColor(diff, cv2.COLOR_BGR2GRAY)
    _, thresh = cv2.threshold(diff_gray, 35, 255, cv2.THRESH_BINARY)
    th, tw = thresh.shape

    cols = (0.768, 0.828, 0.888, 0.948)
    rows = (0.318, 0.422, 0.526, 0.630, 0.735, 0.840)

    best_slot = None
    best_changed = 0

    for ry in rows:
        for rx in cols:
            if _is_blocked_or_equipped_slot(hwnd, rx, ry):
                continue
            if not expect_stack and _has_white_stack_number(hwnd, rx, ry):
                continue
            if expect_stack and ry >= 0.72 and _has_white_stack_number(hwnd, rx, ry):
                continue
            lx = int(((rx - 0.73) / 0.25) * tw)
            ly = int(((ry - 0.25) / 0.68) * th)
            patch = thresh[max(0, ly - 24):ly + 24, max(0, lx - 24):lx + 24]
            changed_px = cv2.countNonZero(patch)
            if changed_px > best_changed:
                best_changed = changed_px
                best_slot = (rx, ry)

    min_px = 85 if expect_stack else 260
    print(f"[Аукцион][ШАГ 3.2] Разница До/После (expect_stack={expect_stack}): лучший слот={best_slot}, пикселей={best_changed}")
    if best_slot and best_changed >= min_px:
        return best_slot
    return None

def _extract_enchant(text):
    m = re.search(r"\+(\d+)", text)
    return f"+{m.group(1)}" if m else ""

def _normalize_item_words(text):
    clean = re.sub(r"налог.*$", "", text.lower())
    words = re.findall(r"[а-яa-z]{3,}", clean)
    stop = {"снижение", "урона", "защита", "урон", "оружия", "точность", "налог", "замка", "основной"}
    return [w for w in words if w not in stop]

def _click_btn_hybrid(hwnd, tmpl_path, fallback_word, search_zone, min_conf=0.50):
    pos = find_template_verified(hwnd, tmpl_path, search_zone=search_zone, min_conf=min_conf)
    if pos:
        cx, cy = pos
        human_click_abs(cx, cy, offset=6)
        return True
    if fallback_word:
        return bool(click_text(hwnd, fallback_word, search_zone=search_zone))
    return False

def _wait_loading(hwnd, max_wait=16.0):
    start = time.time()
    while time.time() - start < max_wait:
        texts = _ocr_zone(hwnd, (0.35, 0.40, 0.65, 0.60))
        if any("поиск информации" in t.lower() for _, _, _, _, t in texts):
            time.sleep(0.5)
            continue
        break
    time.sleep(random.uniform(0.3, 0.5))

def _open_sell_tab_reliable(hwnd):
    for attempt in range(1, 5):
        click_text(hwnd, "Продажа", search_zone=(0.14, 0.10, 0.30, 0.18))
        time.sleep(random.uniform(1.4, 2.0))
        _wait_loading(hwnd)

        list_texts = _ocr_zone(hwnd, (0.01, 0.25, 0.74, 0.95))
        if any(k in t.lower() for _, _, _, _, t in list_texts for k in ("товары", "отмена", "забрать", "продано", "выбрать")):
            return True

        print(f"[Аукцион][ОШИБКА] Вкладка 'Продажа' пустая/зависла (попытка {attempt}) — перезагружаю через 'Поиск'...")
        click_text(hwnd, "Поиск", search_zone=(0.04, 0.10, 0.16, 0.18))
        time.sleep(random.uniform(1.0, 1.5))
    return False

def _scroll_zone_down(hwnd, rel_x, rel_y, ticks_range=(2, 3)):
    mon_left, mon_top, mon_w, mon_h = get_window_monitor_info(hwnd)
    cur_x, cur_y = win32api.GetCursorPos()
    rel_cx = (cur_x - mon_left) / mon_w
    rel_cy = (cur_y - mon_top) / mon_h

    if abs(rel_cx - rel_x) > 0.15 or abs(rel_cy - rel_y) > 0.20:
        sx = int(mon_left + rel_x * mon_w + random.randint(-30, 30))
        sy = int(mon_top + rel_y * mon_h + random.randint(-30, 30))
        human_move(sx, sy, speed_factor=0.85)
        time.sleep(random.uniform(0.08, 0.15))

    ticks = random.randint(*ticks_range)
    for _ in range(ticks):
        win32api.mouse_event(win32con.MOUSEEVENTF_WHEEL, 0, 0, -180, 0)
        time.sleep(random.uniform(0.03, 0.06))
    time.sleep(random.uniform(0.45, 0.70))

def _type_keypad_number(hwnd, number_value):
    digits_str = str(max(10, int(number_value)))
    human_click_rel(hwnd, 0.435, 0.798, offset=5)
    time.sleep(random.uniform(0.35, 0.55))

    keypad_rel = {
        "7": (0.558, 0.662), "8": (0.603, 0.662), "9": (0.648, 0.662),
        "4": (0.558, 0.730), "5": (0.603, 0.730), "6": (0.648, 0.730),
        "1": (0.558, 0.798), "2": (0.603, 0.798), "3": (0.648, 0.798),
        "0": (0.692, 0.798),
    }
    for ch in digits_str:
        rx, ry = keypad_rel.get(ch, (0.692, 0.798))
        human_click_rel(hwnd, rx, ry, offset=3)
        time.sleep(random.uniform(0.14, 0.25))

def _parse_float(text):
    cleaned = re.sub(r"[^0-9.,]", "", text).replace(",", ".")
    try:
        return float(cleaned)
    except ValueError:
        return 0.0

def _parse_int(text):
    digits = re.sub(r"\D", "", text)
    return int(digits) if digits else 0

def _try_open_and_list_slot(hwnd, rx, ry, item_name, target_enchant, old_total_price, lot_qty=1):
    human_click_rel(hwnd, rx, ry, offset=4)
    time.sleep(random.uniform(0.95, 1.35))
    _wait_loading(hwnd)

    header_texts = _ocr_zone(hwnd, (0.28, 0.115, 0.65, 0.23))
    opened_name = " ".join(t for _, _, _, _, t in header_texts).lower()
    if not opened_name or "налог" not in opened_name:
        print(f"[Аукцион][ШАГ 3.3] Слот ({rx:.3f}, {ry:.3f}) НЕ открыл окно продажи (OCR='{opened_name}')")
        return False, old_total_price

    opened_enchant = _extract_enchant(opened_name)
    target_digits = re.sub(r"\D", "", target_enchant)
    opened_digits = re.sub(r"\D", "", opened_enchant)
    if target_digits and not opened_digits:
        m_num = re.search(r"(?:^|\s)(\d+)(?:\s|$)", opened_name)
        if m_num:
            opened_digits = m_num.group(1)

    target_words = _normalize_item_words(item_name)
    opened_words = _normalize_item_words(opened_name)
    words_match = bool(target_words) and all(w in opened_words for w in target_words[:2])

    if not words_match or target_digits != opened_digits:
        print(f"[Аукцион][ШАГ 3.3] Слот ({rx:.3f}, {ry:.3f}) ЧУЖОЙ ПРЕДМЕТ: нужно {target_words} (+{target_digits}), открыто {opened_words} (+{opened_digits}) -> жму Отмена")
        time.sleep(random.uniform(0.2, 0.4))
        click_text(hwnd, "Отмена", search_zone=(0.30, 0.82, 0.52, 0.94))
        time.sleep(random.uniform(0.5, 0.8))
        return False, old_total_price

    min_price_texts = _ocr_zone(hwnd, (0.67, 0.41, 0.79, 0.48))
    print(f"[Аукцион][ШАГ 4] Предмет '{item_name}' совпал! Зона мин.цены рынка (y=0.41..0.48): {[(round(rx_p, 2), round(ry_p, 2), t) for _, _, rx_p, ry_p, t in min_price_texts]}")
    min_vals = [_parse_float(t) for _, _, _, _, t in min_price_texts if _parse_float(t) >= 10]
    market_unit_min = min(min_vals) if min_vals else 0.0

    qty = max(1, int(lot_qty))
    if qty == 1:
        if market_unit_min >= 10:
            market_int = int(round(market_unit_min))
            if market_int < old_total_price:
                new_total = max(10, market_int - 1)
            else:
                new_total = old_total_price
        else:
            new_total = old_total_price
    else:
        if market_unit_min > 0:
            calc_total = int(qty * market_unit_min)
            if calc_total / qty >= market_unit_min and calc_total > 10:
                calc_total -= 1
            new_total = max(10, calc_total)
        else:
            new_total = max(10, old_total_price)

    print(f"[Аукцион][ШАГ 4] Расчёт цены для '{item_name}' (кол-во={qty}): старая={old_total_price}, рынок={market_unit_min} -> ставлю {new_total}")
    time.sleep(random.uniform(0.35, 0.7))
    if new_total != 10:
        _type_keypad_number(hwnd, new_total)
        time.sleep(random.uniform(0.45, 0.8))

    _click_btn_hybrid(hwnd, "img/auction/ok_btn.png", "OK", search_zone=(0.50, 0.82, 0.75, 0.94), min_conf=0.55)
    time.sleep(random.uniform(1.0, 1.5))

    if not _click_btn_hybrid(hwnd, "img/auction/add_btn.png", "Добавить", search_zone=(0.48, 0.58, 0.72, 0.74), min_conf=0.50):
        human_click_rel(hwnd, 0.590, 0.658, offset=8)
    time.sleep(random.uniform(1.1, 1.6))
    _wait_loading(hwnd)
    return True, new_total

def _find_by_row_icon_template(hwnd):
    if not os.path.exists(TEMP_LOT_PATH):
        return None
    tmpl = cv2.imread(TEMP_LOT_PATH)
    if tmpl is None or tmpl.size == 0:
        return None

    mon_left, mon_top, mon_w, mon_h = get_window_monitor_info(hwnd)
    inv_left = int(mon_left + 0.73 * mon_w)
    inv_top = int(mon_top + 0.25 * mon_h)
    inv_w = max(30, int(0.25 * mon_w))
    inv_h = max(30, int(0.68 * mon_h))

    with mss.MSS() as sct:
        shot = np.array(sct.grab({"left": inv_left, "top": inv_top, "width": inv_w, "height": inv_h}))
        inv_bgr = cv2.cvtColor(shot, cv2.COLOR_BGRA2BGR)

    if inv_bgr.shape[0] <= tmpl.shape[0] or inv_bgr.shape[1] <= tmpl.shape[1]:
        return None

    res = cv2.matchTemplate(inv_bgr, tmpl, cv2.TM_CCOEFF_NORMED)
    _, max_val, _, max_loc = cv2.minMaxLoc(res)
    cx = inv_left + max_loc[0] + tmpl.shape[1] // 2
    cy = inv_top + max_loc[1] + tmpl.shape[0] // 2
    rx = (cx - mon_left) / mon_w
    ry = (cy - mon_top) / mon_h
    print(f"[Аукцион][ШАГ 3.1] Поиск по сердцевине иконки: max_conf={max_val:.2f} в ({rx:.3f}, {ry:.3f})")

    if max_val >= 0.55 and not _is_blocked_or_equipped_slot(hwnd, rx, ry):
        return (rx, ry)
    return None

def _relist_item_from_inventory(hwnd, item_name, old_total_price, inv_before_bgr, inv_after_bgr, lot_qty=1):
    target_enchant = _extract_enchant(item_name)
    expect_stack = lot_qty > 1 or any(k in item_name.lower() for k in ("самоцвет", "руда", "кристалл", "свиток", "зелье", "ключ", "знак", "монет", "камень", "порошок"))

    try:
        tmpl_slot = _find_by_row_icon_template(hwnd)
        if tmpl_slot:
            rx, ry = tmpl_slot
            ok, listed_price = _try_open_and_list_slot(hwnd, rx, ry, item_name, target_enchant, old_total_price, lot_qty=lot_qty)
            if ok:
                return True, listed_price

        changed_slot = _find_changed_inventory_slot(hwnd, inv_before_bgr, inv_after_bgr, expect_stack=expect_stack)
        if changed_slot:
            rx, ry = changed_slot
            ok, listed_price = _try_open_and_list_slot(hwnd, rx, ry, item_name, target_enchant, old_total_price, lot_qty=lot_qty)
            if ok:
                return True, listed_price

        print(f"[Аукцион][ОШИБКА] Снятый предмет '{item_name}' не найден на текущем экране инвентаря")
        return False, old_total_price
    finally:
        _delete_temp_icon()

def _renew_expired_ten_lots(hwnd):
    print("[Аукцион][ШАГ 5] Проверяю массовое перевыставление просроченных лотов по 10 алмазов...")
    time.sleep(random.uniform(0.4, 0.8))
    if not click_text(hwnd, "Выбрать все", search_zone=(0.56, 0.85, 0.73, 0.96)):
        human_click_rel(hwnd, 0.645, 0.910, offset=6)

    time.sleep(random.uniform(0.8, 1.2))
    if not click_text(hwnd, "Регистрировать", search_zone=(0.84, 0.85, 0.98, 0.96)):
        human_click_rel(hwnd, 0.910, 0.910, offset=6)

    time.sleep(random.uniform(0.9, 1.3))
    if _click_btn_hybrid(hwnd, "img/auction/ok_btn.png", "OK", search_zone=(0.40, 0.55, 0.76, 0.85), min_conf=0.45):
        print("[Аукцион][ШАГ 5] Просроченные лоты по 10 алмазов успешно перевыставлены!")
        time.sleep(random.uniform(1.0, 1.5))
        _wait_loading(hwnd)
    else:
        print("[Аукцион][ШАГ 5] Просроченных лотов по 10 нет (окно подтверждения не появилось)")

def process_auction(hwnd):
    _delete_temp_icon()
    print("[Аукцион][ШАГ 1] Открываю меню и ищу 'Аукцион'...")
    time.sleep(random.uniform(0.4, 0.8))
    if not click_text(hwnd, "Аукцион", search_zone=(0.70, 0.02, 1.0, 0.90), offset_y=-15):
        human_click_rel(hwnd, 0.966, 0.074, offset=4)
        time.sleep(random.uniform(1.0, 1.5))
        if not click_text(hwnd, "Аукцион", search_zone=(0.70, 0.05, 1.0, 0.90), offset_y=-15):
            print("[Аукцион][ОШИБКА] Кнопка 'Аукцион' не найдена")
            return

    time.sleep(random.uniform(2.2, 3.0))
    _wait_loading(hwnd)

    if not _open_sell_tab_reliable(hwnd):
        print("[Аукцион][ОШИБКА] Не удалось загрузить вкладку 'Продажа'")
        return

    print("[Аукцион][ШАГ 2] Вкладка 'Продажа' загружена, сканирую лоты...")
    prev_snapshot = None
    already_relisted = set()
    max_scrolls = 15

    for scroll_step in range(max_scrolls):
        time.sleep(0.5)
        all_items = _ocr_zone(hwnd, (0.11, 0.24, 0.74, 0.83))

        if any(len(t) > 18 and 0.25 <= rx <= 0.65 and 0.24 <= ry <= 0.38 for _, _, rx, ry, t in all_items):
            print("[Аукцион][ШАГ 2] Поверх экрана системное объявление — жду 3 сек пока исчезнет...")
            time.sleep(3.0)
            all_items = _ocr_zone(hwnd, (0.11, 0.24, 0.74, 0.83))

        action_buttons = [
            (cx, cy, ry, t.lower())
            for cx, cy, rx, ry, t in all_items
            if 0.61 <= rx <= 0.73 and ("отмена" in t.lower() or "забрать" in t.lower())
        ]
        action_buttons.sort(key=lambda b: b)
        print(f"[Аукцион][ШАГ 2] Страница {scroll_step + 1}: найдено строк лотов = {len(action_buttons)}")

        current_snapshot = []
        action_taken = False
        relist_failed = False

        for btn_x, btn_y, btn_ry, btn_text in action_buttons:
            name_texts = [t for _, _, rx, ry, t in all_items if 0.11 <= rx <= 0.43 and (btn_ry - 0.065) <= ry <= (btn_ry + 0.035)]
            price_texts = [t for _, _, rx, ry, t in all_items if 0.515 <= rx <= 0.585 and (btn_ry - 0.065) <= ry <= (btn_ry + 0.035)]
            status_texts = [t.lower() for _, _, rx, ry, t in all_items if 0.60 <= rx <= 0.74 and (btn_ry - 0.065) <= ry <= (btn_ry + 0.035)]

            if not name_texts or not price_texts:
                continue

            item_name = " ".join(name_texts)
            price_vals = tuple(_parse_int(t) for t in price_texts if _parse_int(t) > 0)
            price_val = max(price_vals) if price_vals else 0
            status_str = " ".join(status_texts)

            if price_val <= 0:
                continue

            is_expired = "забрать" in btn_text
            item_base = (tuple(_normalize_item_words(item_name)[:2]), _extract_enchant(item_name))
            norm_key = (item_base[0], item_base[1], price_val)
            timer_sig = re.sub(r"отмена|забрать|\s+", "", status_str)
            current_snapshot.append((norm_key, is_expired, timer_sig))

            if norm_key in already_relisted:
                print(f"[Аукцион] Пропуск '{item_name}' ({price_val}): цена не изменилась, остальные дубли не трогаем")
                continue

            if ("прода" in status_str and not any(u in status_str for u in ("д.", "ч.", "мин", "сек"))):
                print(f"[Аукцион] Пропуск '{item_name}' ({price_val}): статус 'Продается'")
                continue

            if price_val <= 10:
                print(f"[Аукцион] Пропуск '{item_name}': цена {price_val} <= 10")
                continue

            print(f"[Аукцион][ШАГ 3] Снимаю лот '{item_name}' за {price_val} (кнопка='{btn_text}') -> ({btn_x}, {btn_y})")
            _save_row_icon_core_temp(hwnd, btn_ry)
            inv_before = _grab_inventory_bgr(hwnd)
            time.sleep(random.uniform(0.3, 0.6))

            human_click_abs(btn_x, btn_y, offset=4)
            time.sleep(random.uniform(0.85, 1.25))

            ok_clicked = _click_btn_hybrid(hwnd, "img/auction/ok_btn.png", "OK", search_zone=(0.48, 0.62, 0.72, 0.84), min_conf=0.45)
            if not ok_clicked:
                modal_check = _ocr_zone(hwnd, (0.35, 0.25, 0.65, 0.78))
                if any(w in t.lower() for _, _, _, _, t in modal_check for w in ("отменить продажу", "забрать", "комиссия")):
                    human_click_rel(hwnd, 0.590, 0.725, offset=8)
                    ok_clicked = True

            if ok_clicked:
                time.sleep(random.uniform(1.0, 1.5))
                _wait_loading(hwnd)
                inv_after = _grab_inventory_bgr(hwnd)
                success, listed_price = _relist_item_from_inventory(hwnd, item_name, price_val, inv_before, inv_after, lot_qty=1)
                if not success:
                    print(f"[Аукцион][СТОП] Прерываю окно: '{item_name}' не удалось выставить обратно!")
                    relist_failed = True
                    break

                already_relisted.add((item_base[0], item_base[1], listed_price))
                if listed_price < price_val:
                    print(f"[Аукцион][ГОТОВО] Цена снижена ({price_val} -> {listed_price}): остальные дубли за {price_val} тоже переставлю!")
                else:
                    already_relisted.add(norm_key)
                    print(f"[Аукцион][ГОТОВО] Цена прежняя ({listed_price}): остальные дубли трогать не буду.")

                human_idle(hwnd, short=True)
                action_taken = True
                break
            else:
                _delete_temp_icon()
                print(f"[Аукцион][ОШИБКА] Окно подтверждения OK не открылось для '{item_name}'")

        if relist_failed:
            break

        if action_taken:
            continue

        if current_snapshot and current_snapshot == prev_snapshot:
            print("[Аукцион][ШАГ 2] Достигнут конец списка лотов")
            break
        prev_snapshot = current_snapshot

        if not current_snapshot:
            print("[Аукцион][ШАГ 2] Лотов на экране не найдено")
            break

        print(f"[Аукцион][ШАГ 2] Листаю список лотов вниз (прокрутка {scroll_step + 1})...")
        _scroll_zone_down(hwnd, 0.38, 0.52, ticks_range=(4, 5))

    _renew_expired_ten_lots(hwnd)

    print("[Аукцион][ФИНИШ] Закрываю окно аукциона...")
    human_click_rel(hwnd, 0.962, 0.075, offset=5)
    time.sleep(random.uniform(1.0, 1.5))
