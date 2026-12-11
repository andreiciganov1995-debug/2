from core import get_l2m_windows, get_window_monitor_info, focus_and_maximize, restore_window
from vision import unlock_eco_mode, lock_eco_mode
from mail_module import collect_mail
from daily_module import collect_daily_bonus
from clan_module import process_clan
from alliance_module import process_alliance
from shop_module import process_shop

windows = get_l2m_windows()
print(f"Найдено окон: {len(windows)}")

for hwnd, title in windows:
    _, _, mon_w, mon_h = get_window_monitor_info(hwnd)
    print(f"\n--- Работаю с окном: {title} (монитор {mon_w}x{mon_h}) ---")
    
    focus_and_maximize(hwnd)
    unlock_eco_mode(hwnd)

    collect_mail(hwnd)
    collect_daily_bonus(hwnd)
    process_clan(hwnd)
    process_alliance(hwnd)
    process_shop(hwnd)

    lock_eco_mode(hwnd)
    restore_window(hwnd)
