import ctypes
ctypes.windll.user32.SetProcessDPIAware()

import os
import time
import random
import math
import threading
import cv2
import numpy as np
import mss
import pydirectinput
import win32gui
import win32con
import win32process
import win32api
import psutil

pydirectinput.FAILSAFE = False
pydirectinput.PAUSE = 0
BASE_W, BASE_H = 1920, 1080
CURRENT_HWND = None

SPEED = 0.55

def sleep_s(sec):
    time.sleep(sec * SPEED)

def get_window_monitor_info(hwnd):
    hmon = win32api.MonitorFromWindow(hwnd, win32con.MONITOR_DEFAULTTONEAREST)
    mon_info = win32api.GetMonitorInfo(hmon)
    w_left, w_top, w_right, w_bottom = mon_info.get("Work")
    if is_window_maximized(hwnd):
        title_bar_h = 30
        return w_left, w_top + title_bar_h, w_right - w_left, (w_bottom - w_top) - title_bar_h
    return w_left, w_top, w_right - w_left, w_bottom - w_top

def rel_to_abs(hwnd, rel_x, rel_y):
    win_left, win_top, win_w, win_h = get_window_monitor_info(hwnd)
    return int(win_left + rel_x * win_w), int(win_top + rel_y * win_h)

def _move_curve(start_x, start_y, target_x, target_y, duration, jitter=True):
    dist = math.hypot(target_x - start_x, target_y - start_y)
    steps = max(12, min(36, int(dist / random.randint(28, 46))))
    step_delay = duration / steps

    spread = max(12, min(55, int(dist * random.uniform(0.07, 0.16))))
    ctrl_x = (start_x + target_x) / 2 + random.randint(-spread, spread)
    ctrl_y = (start_y + target_y) / 2 + random.randint(-spread, spread)

    for i in range(1, steps + 1):
        t = i / steps
        ease_t = t * t * (3 - 2 * t)
        x = (1 - ease_t)**2 * start_x + 2 * (1 - ease_t) * ease_t * ctrl_x + ease_t**2 * target_x
        y = (1 - ease_t)**2 * start_y + 2 * (1 - ease_t) * ease_t * ctrl_y + ease_t**2 * target_y

        if jitter and 0.15 < t < 0.85:
            x += random.randint(-2, 2)
            y += random.randint(-2, 2)

        pydirectinput.moveTo(int(x), int(y))
        time.sleep(step_delay * random.uniform(0.85, 1.15))

def human_move(target_x, target_y, speed_factor=1.0, exact=False):
    start_x, start_y = win32api.GetCursorPos()
    dist = math.hypot(target_x - start_x, target_y - start_y)
    base_duration = random.uniform(0.26, 0.62) * speed_factor * SPEED

    if not exact and dist > 260 and random.random() < 0.35:
        angle = math.atan2(target_y - start_y, target_x - start_x) + random.uniform(-0.25, 0.25)
        overshoot = random.randint(8, 22)
        over_x = int(target_x + math.cos(angle) * overshoot)
        over_y = int(target_y + math.sin(angle) * overshoot)
        _move_curve(start_x, start_y, over_x, over_y, base_duration * 0.82, jitter=True)
        time.sleep(random.uniform(0.03, 0.08))
        _move_curve(over_x, over_y, target_x, target_y, base_duration * 0.30, jitter=False)
    else:
        _move_curve(start_x, start_y, target_x, target_y, base_duration, jitter=not exact)

def human_idle(hwnd=None, short=True):
    if short:
        pause = random.uniform(0.6, 1.6) if random.random() < 0.82 else random.uniform(2.0, 3.5)
    else:
        pause = random.uniform(1.8, 3.8) if random.random() < 0.80 else random.uniform(4.2, 7.2)

    if random.random() < 0.40:
        cx, cy = win32api.GetCursorPos()
        drift_x = max(10, cx + random.randint(-55, 55))
        drift_y = max(10, cy + random.randint(-45, 45))
        human_move(drift_x, drift_y, speed_factor=1.3)

    time.sleep(pause)

def human_click_abs(x, y, offset=3, exact=False):
    tx = x if exact else x + random.randint(-offset, offset)
    ty = y if exact else y + random.randint(-offset, offset)
    human_move(tx, ty, exact=exact)
    sleep_s(random.uniform(0.08, 0.24))
    pydirectinput.mouseDown()
    sleep_s(random.uniform(0.05, 0.13))
    pydirectinput.mouseUp()

def human_click_rel(hwnd, rel_x, rel_y, offset=3):
    abs_x, abs_y = rel_to_abs(hwnd, rel_x, rel_y)
    human_click_abs(abs_x, abs_y, offset=offset)

def _bring_to_front(hwnd):
    if win32gui.IsIconic(hwnd):
        win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
        time.sleep(0.4)
    try:
        fg_hwnd = win32gui.GetForegroundWindow()
        fg_tid, _ = win32process.GetWindowThreadProcessId(fg_hwnd)
        cur_tid = win32api.GetCurrentThreadId()
        if fg_tid != cur_tid:
            win32process.AttachThreadInput(fg_tid, cur_tid, True)
            win32gui.SetForegroundWindow(hwnd)
            win32gui.BringWindowToTop(hwnd)
            win32process.AttachThreadInput(fg_tid, cur_tid, False)
        else:
            win32gui.SetForegroundWindow(hwnd)
    except Exception:
        win32api.keybd_event(0x12, 0, 0, 0)
        win32api.keybd_event(0x12, 0, win32con.KEYEVENTF_KEYUP, 0)
        win32gui.SetForegroundWindow(hwnd)
    time.sleep(0.5)

def _click_caption_button(hwnd, tmpl_path, min_conf=0.45):
    if not os.path.exists(tmpl_path):
        print(f"[Окно] Файл не найден: {tmpl_path}")
        return False
    template = cv2.imread(tmpl_path, cv2.IMREAD_COLOR)
    if template is None:
        return False

    th, tw = template.shape[:2]
    left, top, right, _ = win32gui.GetWindowRect(hwnd)
    grab_left = max(0, left - 20)
    grab_top = max(0, top - 60)
    grab_w = (right - left) + 40
    grab_h = max(160, th + 80)

    with mss.MSS() as sct:
        screenshot = np.array(sct.grab({"left": grab_left, "top": grab_top, "width": grab_w, "height": grab_h}))
        screen_bgr = cv2.cvtColor(screenshot, cv2.COLOR_BGRA2BGR)

    sh, sw = screen_bgr.shape[:2]
    best_val = -1.0
    best_loc = None
    best_size = (tw, th)

    for scale in (1.0, 0.85, 1.15, 0.75, 1.25, 1.35, 0.92, 1.08):
        nw = int(tw * scale)
        nh = int(th * scale)
        if nw < 8 or nh < 8 or nw >= sw or nh >= sh:
            continue
        tmpl_scaled = template if scale == 1.0 else cv2.resize(template, (nw, nh), interpolation=cv2.INTER_AREA)
        res = cv2.matchTemplate(screen_bgr, tmpl_scaled, cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(res)
        if max_val > best_val:
            best_val = max_val
            best_loc = max_loc
            best_size = (nw, nh)
        if best_val >= 0.80:
            break

    print(f"[Окно] Поиск {os.path.basename(tmpl_path)} -> {best_val:.2f}")
    if best_val >= min_conf and best_loc is not None:
        loc_x, loc_y = best_loc
        w, h = best_size
        cx = grab_left + loc_x + w // 2
        cy = grab_top + loc_y + h // 2
        human_click_abs(cx, cy, offset=0, exact=True)
        time.sleep(1.6)
        return True
    return False

def restore_window(hwnd):
    pydirectinput.mouseUp(button='left')
    pydirectinput.mouseUp(button='right')
    if hwnd and is_window_maximized(hwnd):
        _click_caption_button(hwnd, "img/system/restore.png", min_conf=0.45)

def _hotkey_listener():
    while True:
        if win32api.GetAsyncKeyState(0x7B) & 0x8000:
            restore_window(CURRENT_HWND)
            os._exit(0)
        time.sleep(0.05)

threading.Thread(target=_hotkey_listener, daemon=True).start()

def get_l2m_windows():
    l2m_hwnds = []
    def callback(hwnd, extra):
        if win32gui.IsWindowVisible(hwnd):
            title = win32gui.GetWindowText(hwnd)
            if "Lineage2M" in title:
                _, pid = win32process.GetWindowThreadProcessId(hwnd)
                try:
                    if psutil.Process(pid).name() == "Lineage2M.exe" and win32gui.GetClassName(hwnd) == "UnrealWindow":
                        l2m_hwnds.append((hwnd, title))
                except Exception:
                    pass
    win32gui.EnumWindows(callback, None)
    return l2m_hwnds

def is_window_maximized(hwnd):
    if ctypes.windll.user32.IsZoomed(hwnd):
        return True
    left, _, right, _ = win32gui.GetWindowRect(hwnd)
    hmon = win32api.MonitorFromWindow(hwnd, win32con.MONITOR_DEFAULTTONEAREST)
    w_left, _, w_right, _ = win32api.GetMonitorInfo(hmon).get("Work")
    return (right - left) >= (w_right - w_left) - 40

def focus_and_maximize(hwnd):
    global CURRENT_HWND
    CURRENT_HWND = hwnd

    _bring_to_front(hwnd)

    if not is_window_maximized(hwnd):
        _click_caption_button(hwnd, "img/system/maximize.png", min_conf=0.45)

    if not is_window_maximized(hwnd):
        print("[СТОП] Окно не развернулось — экстренная остановка бота (как F12)!")
        os._exit(0)

    return True
