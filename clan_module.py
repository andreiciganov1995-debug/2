import time
import random
from core import get_window_monitor_info, human_click_abs, human_click_rel
from vision import find_template_verified, click_text, has_diamond_in_area

def process_clan(hwnd):
    human_click_rel(hwnd, 0.966, 0.074, offset=4)
    time.sleep(random.uniform(1.2, 1.7))

    pos_clan = find_template_verified(
        hwnd, "img/clan/clan_icon.png", search_zone=(0.80, 0.25, 1.0, 0.55), expected_text="Клан", min_conf=0.40
    )
    if not pos_clan:
        print("[Клан] Не нашел иконку Клана в меню")
        human_click_rel(hwnd, 0.966, 0.074, offset=4)
        time.sleep(random.uniform(0.8, 1.1))
        return

    ix, iy = pos_clan
    human_click_abs(ix, iy, offset=4)
    time.sleep(random.uniform(1.6, 2.2))

    # 1. Награда за посещаемость
    pos_att = find_template_verified(
        hwnd, "img/clan/attendance_reward.png", search_zone=(0.15, 0.50, 0.38, 0.80), min_conf=0.45
    )
    if pos_att:
        ax, ay = pos_att
        human_click_abs(ax, ay, offset=5)
        time.sleep(random.uniform(1.0, 1.4))

    # 2. Открываем взносы клана (по скрину или по слову "Взнос")
    pos_don = find_template_verified(
        hwnd, "img/clan/donate_open.png", search_zone=(0.40, 0.80, 0.68, 1.0), min_conf=0.40
    )
    if pos_don:
        dx, dy = pos_don
        human_click_abs(dx, dy, offset=6)
        time.sleep(random.uniform(1.2, 1.6))
    elif not click_text(hwnd, "Взнос", search_zone=(0.40, 0.80, 0.68, 1.0)):
        print("[Клан] Не нашел кнопку открытия взносов")
        human_click_rel(hwnd, 0.966, 0.074, offset=4)
        time.sleep(random.uniform(0.9, 1.3))
        return
    else:
        time.sleep(random.uniform(1.2, 1.6))

    # 3. Ищем "Внести все" СТРОГО в левой колонке (адена) по скрину или по тексту
    _, _, mon_w, _ = get_window_monitor_info(hwnd)
    pos_adena = find_template_verified(
        hwnd, "img/clan/donate_all_adena.png", search_zone=(0.03, 0.72, 0.42, 0.97), min_conf=0.40
    )
    if pos_adena:
        adx, ady = pos_adena
        if has_diamond_in_area(adx - int(0.08 * mon_w), ady - 25, int(0.16 * mon_w), 50):
            print("[СТОП Клан] Обнаружен алмаз в кнопке взноса — клик заблокирован!")
        else:
            print(f"[Клан] Нажимаю 'Внести все' по шаблону в ({adx}, {ady})")
            human_click_abs(adx, ady, offset=5)
            time.sleep(random.uniform(1.2, 1.6))
    else:
        # Запасной поиск по слову "Внести все" в левой колонке (если изменилась цифра на кнопке)
        if click_text(hwnd, "Внести все", search_zone=(0.03, 0.72, 0.42, 0.97)):
            print("[Клан] Нажал 'Внести все' через OCR в левой колонке")
            time.sleep(random.uniform(1.2, 1.6))
        else:
            print("[Клан] Не нашел активную кнопку 'Внести все' за адену")

    # 4. Закрываем окно взносов
    pos_close = find_template_verified(
        hwnd, "img/clan/close_donate.png", search_zone=(0.75, 0.05, 0.95, 0.25), min_conf=0.45
    )
    if pos_close:
        cx, cy = pos_close
        human_click_abs(cx, cy, offset=3)
        time.sleep(random.uniform(0.8, 1.2))

    # 5. Выходим из раздела "Клан"
    human_click_rel(hwnd, 0.966, 0.074, offset=4)
    time.sleep(random.uniform(0.9, 1.3))
