import tkinter as tk
from tkinter import messagebox
import socket
import os
import subprocess
from datetime import datetime
import threading
from PIL import ImageGrab
import psycopg2  

# Конфігурація бази даних
DB_CONFIG = {
    "dbname": "postgres",  
    "user": "postgres",      
    "password": "1234",       
    "host": "localhost",     
    "port": "5432"
}

# Модуль збору даних 

def get_system_info():
    """ Збирає базову інформацію про систему."""
    hostname = socket.gethostname()
    username = os.getlogin()
    try:
        addresses = socket.gethostbyname_ex(hostname)[2]
        ip_address = next((ip for ip in addresses if not ip.startswith("127.")), "N/A")
    except Exception:
        ip_address = "N/A"
    return hostname, username, ip_address

def ping_servers():
    """ Перевіряє доступність серверів."""
    servers = {
        "Gateway": "192.168.1.1",
        "Google DNS": "8.8.8.8",
        "Localhost": "127.0.0.1" 
    }
    ping_results = ""
    for name, ip in servers.items():
        command = ["ping", "-n", "1", "-w", "1000", ip]
        try:
            subprocess.run(command, capture_output=True, text=True, check=True, creationflags=0x08000000)
            ping_results += f"{name} ({ip}): OK\n"
        except (subprocess.CalledProcessError, FileNotFoundError):
            ping_results += f"{name} ({ip}): FAIL\n"
    return ping_results

def save_screenshot(base_path):
    """ Робить скріншот екрану."""
    try:
        screenshot_path = base_path + ".png"
        screenshot = ImageGrab.grab()
        screenshot.save(screenshot_path)
        return screenshot_path  # повний шлях
    except Exception as e:
        return None

#Робота з Базою Даних 

def save_to_database(hostname, username, ip, ping_res, registry, desc, screen_path):
    """Відправляє звіт у PostgreSQL."""
    try:
        # Підключення
        conn = psycopg2.connect(**DB_CONFIG)
        cursor = conn.cursor()
        
        # SQL запит
        query = """
            INSERT INTO support_tickets 
            (hostname, username, ip_address, ping_status, registry_category, problem_description, screenshot_path)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """
        data = (hostname, username, ip, ping_res, registry, desc, screen_path)
        
        cursor.execute(query, data)
        conn.commit()
        
        cursor.close()
        conn.close()
        return True, "Успішно збережено в Базу Даних!"
    except Exception as e:
        return False, f"Помилка БД: {e}"

#  Логіка

def generation_task(problem_desc, selected_reg, need_screenshot, wait_window):
    """Основна логіка: збір -> збереження (БД або Файл)."""
    
    # Збір даних
    hostname, username, ip_address = get_system_info()
    ping_result = ping_servers()
    
    timestamp = datetime.now().strftime('%Y-%m-%d_%H%M%S')
    
    # Визначаємо папку для скріншотів/резервних файлів
    save_dir = os.path.join(os.getcwd(), "Reports")
    if not os.path.exists(save_dir):
        os.makedirs(save_dir)
        
    file_base_path = os.path.join(save_dir, f"Report_{hostname}_{timestamp}")
    
    # Скріншот 
    saved_screenshot_path = None
    if need_screenshot:
        saved_screenshot_path = save_screenshot(file_base_path)

    # Спроба запису в БД 
    success_db, msg_db = save_to_database(
        hostname, username, ip_address, ping_result, selected_reg, problem_desc, saved_screenshot_path
    )

    final_message = ""
    
    if success_db:
        final_message = f" Вашу заявку прийнято!\n{msg_db}"
    else:
        #  Fallback : Якщо БД недоступна
        try:
            txt_path = file_base_path + ".txt"
            report_content = f"""
            ЧАС: {datetime.now()}
            КОРИСТУВАЧ: {username} ({hostname} / {ip_address})
            РЕЄСТР: {selected_reg}
            ДІАГНОСТИКА:
            {ping_result}
            ОПИС:
            {problem_desc}
            СКРІНШОТ: {saved_screenshot_path}
            ПОМИЛКА БД: {msg_db}
            """
            with open(txt_path, "w", encoding="utf-8") as f:
                f.write(report_content)
            
            final_message = f" Сервер недоступний.\nЗаявку збережено локально (резервний режим):\n{txt_path}"
        except Exception as e:
            final_message = f" Критична помилка: Не вдалося зберегти дані.\n{e}"

    wait_window.destroy()
    messagebox.showinfo("Результат", final_message)

def start_generation():
    problem_description = problem_text.get("1.0", tk.END).strip()
    if not problem_description:
        messagebox.showwarning("Увага", "Опишіть проблему!")
        return

    wait_window = tk.Toplevel(root)
    wait_window.title("Обробка")
    tk.Label(wait_window, text="З'єднання з сервером та діагностика...", padx=20, pady=20).pack()
    wait_window.grab_set()
    
    t = threading.Thread(target=generation_task, args=(
        problem_description, register_var.get(), screenshot_var.get(), wait_window
    ))
    t.start()

#  GUI
root = tk.Tk()
root.title("IT Support Client v2.0")
root.geometry("500x600")

main_frame = tk.Frame(root, padx=10, pady=10)
main_frame.pack(fill=tk.BOTH, expand=True)

tk.Label(main_frame, text="Опис проблеми:", font=("Arial", 12)).pack(anchor="w")
problem_text = tk.Text(main_frame, height=12, width=60, relief=tk.SOLID, borderwidth=1)
problem_text.pack(pady=5)

tk.Label(main_frame, text="Інформаційна система:", font=("Arial", 12)).pack(anchor="w", pady=(10,0))
register_options = ["ЄДДР", "Відомості", "РТГ", "Інше"]
register_var = tk.StringVar(root)
register_var.set(register_options[0])
tk.OptionMenu(main_frame, register_var, *register_options).pack(anchor="w", fill=tk.X, pady=5)

screenshot_var = tk.BooleanVar()
tk.Checkbutton(main_frame, text="Додати скріншот", variable=screenshot_var).pack(anchor="w")

tk.Button(main_frame, text="ВІДПРАВИТИ ЗАЯВКУ", command=start_generation, bg="#4CAF50", fg="white", font=("Arial", 12, "bold")).pack(pady=20, fill=tk.X)

root.mainloop()
