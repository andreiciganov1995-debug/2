import ctypes
ctypes.windll.user32.SetProcessDPIAware()

import time
import pyautogui

print("Наводи мышку на нужные кнопки в развернутом окне игры. Нажми Ctrl+C в терминале, чтобы остановить.")
try:
    while True:
        x, y = pyautogui.position()
        print(f"Координаты: X={x}, Y={y}   ", end="\r")
        time.sleep(0.1)
except KeyboardInterrupt:
    print("\nОстановлено.")
