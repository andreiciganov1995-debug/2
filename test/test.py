import win32gui
import win32process
import psutil

print("Ищу все окна с Lineage2M в заголовке...")

def callback(hwnd, extra):
    if win32gui.IsWindowVisible(hwnd):
        title = win32gui.GetWindowText(hwnd)
        if "Lineage" in title:
            cls = win32gui.GetClassName(hwnd)
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            try:
                proc_name = psutil.Process(pid).name()
            except Exception as e:
                proc_name = f"НЕТ ДОСТУПА ({e})"
            print(f"Окно: '{title}' | Класс: '{cls}' | Процесс: {proc_name}")

win32gui.EnumWindows(callback, None)
print("Проверка завершена.")
