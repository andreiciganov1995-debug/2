import time
import random
from core import human_click_abs, human_click_rel
from vision import find_template_verified

def _find_and_click(hwnd, template_path, search_zone, expected_text=None, min_conf=0.45):
    pos = find_template_verified(
        hwnd, template_path, search_zone=search_zone, expected_text=expected_text, min_conf=min_conf
    )
    if pos:
        cx, cy = pos
        human_click_abs(cx, cy, offset=3)
        return pos
    return None

def collect_mail(hwnd):
    human_click_rel(hwnd, 0.966, 0.074, offset=4)
    time.sleep(random.uniform(1.2, 1.7))

    if _find_and_click(hwnd, "img/mail/mail_icon.png", search_zone=(0.70, 0.45, 1.0, 0.95), expected_text="Почта", min_conf=0.40):
        time.sleep(random.uniform(1.6, 2.2))

        if _find_and_click(hwnd, "img/mail/get_all.png", search_zone=(0.25, 0.70, 1.0, 1.0), min_conf=0.40):
            # Ждем, пока заберутся все письма и появится окно подтверждения
            time.sleep(random.uniform(2.2, 2.8))
            if not _find_and_click(hwnd, "img/daily/ok_btn.png", search_zone=(0.35, 0.45, 0.75, 0.85), min_conf=0.50):
                _find_and_click(hwnd, "img/mail/cancel.png", search_zone=(0.20, 0.45, 0.60, 0.80), min_conf=0.45)
            time.sleep(random.uniform(1.2, 1.6))

        _find_and_click(hwnd, "img/mail/close.png", search_zone=(0.85, 0.0, 1.0, 0.20), min_conf=0.45)
        time.sleep(random.uniform(0.9, 1.3))
    else:
        human_click_rel(hwnd, 0.966, 0.074, offset=4)
        time.sleep(random.uniform(0.8, 1.1))
