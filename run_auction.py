import random
import threading
import time
import win32api
import win32con
from core import get_l2m_windows, get_window_monitor_info, focus_and_maximize, restore_window, human_idle
from vision import unlock_eco_mode, lock_eco_mode
from auction_module import process_auction

def _watch_f12():
    while True:
        if win32api.GetAsyncKeyState(win32con.VK_F12) & 0x8000:
            print("\n[СТОП] Пользователь нажал F12 — скрипт остановлен вручную!")
            break
        time.sleep(0.05)

threading.Thread(target=_watch_f12, daemon=True).start()

# Впиши сюда часть имени нужного окна для теста (например, "ЭлемТик").
# Если оставить "" — обойдёт все окна как обычно.
TARGET_WINDOW_NAME = "ЛедиЧе"

windows = get_l2m_windows()
if TARGET_WINDOW_NAME:
    windows = [(hwnd, title) for hwnd, title in windows if TARGET_WINDOW_NAME.lower() in title.lower()]

random.shuffle(windows)
print(f"[Аукцион] Окон для проверки: {len(windows)}")

for hwnd, title in windows:
    _, _, mon_w, mon_h = get_window_monitor_info(hwnd)
    print(f"\n--- Аукцион: {title} (монитор {mon_w}x{mon_h}) ---")
    focus_and_maximize(hwnd)
    human_idle(hwnd, short=True)

    unlock_eco_mode(hwnd)
    human_idle(hwnd, short=True)

    process_auction(hwnd)
    human_idle(hwnd, short=True)

    lock_eco_mode(hwnd)
    restore_window(hwnd)
    human_idle(hwnd, short=False)
