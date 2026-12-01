import sys
import os
import re
import time
import ctypes
from pathlib import Path

root_dir = str(Path(__file__).resolve().parent.parent)
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

import pyperclip
from pynput import keyboard
from pynput.keyboard import Key, Controller as KeyboardController, GlobalHotKeys
from pynput.mouse import Button, Controller as MouseController

from backend.config import DATA_DIR, IMAGES_DIR, log
from backend.scraper import fetch_product_images, parse_sku_and_size
from backend.hfsql_reader import sync_missing_images

user32 = ctypes.windll.user32
kb_controller = KeyboardController()
mouse_controller = MouseController()

class RECT(ctypes.Structure):
    _fields_ = [
        ('left', ctypes.c_long),
        ('top', ctypes.c_long),
        ('right', ctypes.c_long),
        ('bottom', ctypes.c_long)
    ]

def inject_image_file_into_dialog(dialog_hwnd: int, image_file_path: str) -> bool:
    """
    Directly injects the full image file path into the Open File Dialog and confirms.
    Windows 10/11 DirectUI ignores WM_SETTEXT, so we focus the 'File name' box via Alt+N
    and paste the absolute path via Ctrl+V + Enter.
    """
    if not os.path.exists(image_file_path):
        log(f"  ❌ Image file does not exist: {image_file_path}")
        return False

    abs_path = os.path.abspath(image_file_path)
    log(f"  📥 Auto-injecting photo: {Path(abs_path).name}")

    # Copy exact path to clipboard
    pyperclip.copy(abs_path)
    time.sleep(0.1)

    for attempt in range(3):
        if dialog_hwnd and user32.IsWindow(dialog_hwnd):
            user32.SetForegroundWindow(dialog_hwnd)
            time.sleep(0.15)

        # 1. Focus the 'File name:' box using Alt+N (universal shortcut in Windows file dialogs)
        kb_controller.press(Key.alt)
        kb_controller.press('n')
        kb_controller.release('n')
        kb_controller.release(Key.alt)
        time.sleep(0.1)

        # 2. Select any existing text in the box
        kb_controller.press(Key.ctrl)
        kb_controller.press('a')
        kb_controller.release('a')
        kb_controller.release(Key.ctrl)
        time.sleep(0.08)

        # 3. Paste the full absolute path
        kb_controller.press(Key.ctrl)
        kb_controller.press('v')
        kb_controller.release('v')
        kb_controller.release(Key.ctrl)
        time.sleep(0.15)

        # 4. Press Enter to confirm selection
        kb_controller.press(Key.enter)
        kb_controller.release(Key.enter)
        time.sleep(0.4)

        # Check if dialog closed (success!)
        if dialog_hwnd and not user32.IsWindowVisible(dialog_hwnd):
            log("  ✅ Photo successfully attached to GestCaisse!")
            return True

        time.sleep(0.2)

    return True

def wait_for_file_dialog(timeout_sec: float = 3.5) -> int:
    """Waits for Windows Open File Dialog to appear and returns hwnd."""
    start_time = time.time()
    while time.time() - start_time < timeout_sec:
        hwnd = user32.GetForegroundWindow()
        if hwnd:
            length = user32.GetWindowTextLengthW(hwnd)
            buff = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buff, length + 1)
            title = buff.value.lower()
            cls_buff = ctypes.create_unicode_buffer(256)
            user32.GetClassNameW(hwnd, cls_buff, 256)

            if any(k in title for k in ["sélectionnez", "select", "ouvrir", "open", "parcourir", "browse"]) or cls_buff.value == "#32770":
                return hwnd
        time.sleep(0.1)
    return 0

def click_gestcaisse_photo_frame(gestcaisse_hwnd: int) -> bool:
    """Clicks on the top-right photo area of the GestCaisse Article form."""
    try:
        user32.SetForegroundWindow(gestcaisse_hwnd)
        rect = RECT()
        user32.GetWindowRect(gestcaisse_hwnd, ctypes.byref(rect))
        width = rect.right - rect.left
        height = rect.bottom - rect.top

        if width > 300 and height > 200:
            target_x = rect.right - 115
            target_y = rect.top + 175
            mouse_controller.position = (target_x, target_y)
            time.sleep(0.1)
            # Try double click first (standard for WinDev image frames)
            mouse_controller.click(Button.left, 2)
            time.sleep(0.2)
            return True
    except Exception as e:
        log(f"  ⚠️ Error clicking photo frame: {e}")
    return False

def get_best_local_image_for_sku(sku: str) -> str | None:
    """Returns path to candidate image 1, downloading it if not present."""
    parent_sku, _ = parse_sku_and_size(sku)
    parent_safe = "".join(c if c.isalnum() else "_" for c in parent_sku.strip())
    raw_safe = "".join(c if c.isalnum() else "_" for c in sku.strip())

    for folder_name in [parent_safe, raw_safe]:
        f_dir = IMAGES_DIR / folder_name
        if f_dir.exists():
            imgs = sorted([p for p in f_dir.glob("*.jpg") if p.stat().st_size > 2000])
            if imgs:
                return str(imgs[0])

    # If missing, fetch from search engines
    log(f"  🌐 Auto-fetching images for '{sku}'...")
    res = fetch_product_images(sku, max_images=3)
    if res.get("images"):
        return res["images"][0]
    return None

def auto_attach_photo_for_active_article(auto_save: bool = False):
    """
    Executes 1-touch full cycle for the currently open article:
    1. Selects reference (Ctrl+A, Ctrl+C).
    2. Finds/downloads photo.
    3. Clicks photo frame in GestCaisse.
    4. Injects photo into file dialog.
    5. Leaves the window open without pressing Enter (so user sees photo)!
    """
    active_hwnd = user32.GetForegroundWindow()
    if not active_hwnd:
        return False

    # Check if a file dialog is ALREADY open
    cls_buff = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(active_hwnd, cls_buff, 256)
    if cls_buff.value == "#32770":
        log("  ℹ️ File dialog is already open, injecting from clipboard SKU...")
        raw_sku = pyperclip.paste().strip()
        img_path = get_best_local_image_for_sku(raw_sku)
        if img_path:
            return inject_image_file_into_dialog(active_hwnd, img_path)

    # Copy SKU from active field
    kb_controller.press(Key.ctrl)
    kb_controller.press('a')
    kb_controller.release('a')
    kb_controller.release(Key.ctrl)
    time.sleep(0.08)

    kb_controller.press(Key.ctrl)
    kb_controller.press('c')
    kb_controller.release('c')
    kb_controller.release(Key.ctrl)
    time.sleep(0.12)

    raw_sku = pyperclip.paste().strip()
    if len(raw_sku) < 3 or '\n' in raw_sku:
        log("  ⚠️ No valid reference copied from field.")
        return False

    log(f"\n⚡ Auto-Filler processing article: '{raw_sku}'")
    img_path = get_best_local_image_for_sku(raw_sku)
    if not img_path:
        log(f"  ❌ No image available for '{raw_sku}'.")
        return False

    # Click photo frame
    click_gestcaisse_photo_frame(active_hwnd)
    dialog_hwnd = wait_for_file_dialog(timeout_sec=3.0)
    if not dialog_hwnd:
        log("  ⚠️ Open File Dialog did not appear. Trying fallback single click...")
        mouse_controller.click(Button.left, 1)
        dialog_hwnd = wait_for_file_dialog(timeout_sec=2.0)

    if not dialog_hwnd:
        log("  ⚠️ Open File Dialog did not appear.")
        return False

    # Inject file
    ok = inject_image_file_into_dialog(dialog_hwnd, img_path)
    if ok:
        time.sleep(0.3)
        if auto_save:
            # Press Enter only if auto_save requested
            kb_controller.press(Key.enter)
            kb_controller.release(Key.enter)
            log(f"✨ Successfully saved photo into GestCaisse for '{raw_sku}'!")
        else:
            log(f"✨ Photo attached into box for '{raw_sku}'! (Bla Entrée - bqat l-fenêtre maftouha)")
        return True
    return False

def run_hotkey_listener():
    """
    Background Hotkey Daemon:
    Runs quietly in the background. Whenever the user is on an article,
    pressing F9 or Ctrl+F9 triggers instant auto-fill and save!
    """
    print("=" * 65)
    print(" 🎯 SMART GESTCAISSE - HOTKEY AUTO-FILLER DAEMON")
    print("=" * 65)
    print(" 🟢 STATUT: Khddam f l-khalfia (Background Active)")
    print(" 👉 TARIQA D'KHLDEMA:")
    print("   1. Fteh SMART GestCaisse 3la chi Article (Fiche Article).")
    print("   2. Wrek 3la bouton [ F9 ] f l-clavier.")
    print("   3. L-Robot kay-akhod Reference, kay-jbed tswira,")
    print("      kay-injecteha f GestCaisse o kay-enregistriha direct!")
    print("=" * 65)
    print(" Press Ctrl+C f had l-fenêtre bach twaqqef l-khdema.")
    print("=" * 65 + "\n")

    def on_hotkey_triggered():
        print("\n⚡ [F9] Détecté ! Auto-Filler kay-lsaq tswira...")
        try:
            auto_attach_photo_for_active_article()
        except Exception as e:
            print(f"❌ Error during auto-fill: {e}")

    hotkeys = {
        '<f9>': on_hotkey_triggered,
        '<ctrl>+<f9>': on_hotkey_triggered,
    }

    with GlobalHotKeys(hotkeys) as listener:
        try:
            listener.join()
        except KeyboardInterrupt:
            print("\n🛑 Hotkey listener arrêté.")

def run_batch_autofiller(count: int = 50, open_key: str = "f2"):
    """
    Automated batch loop:
    Navigates through GestCaisse articles table row-by-row and attaches photos automatically!
    """
    print("=" * 65)
    print(" 🤖 SMART GESTCAISSE - BATCH PHOTO AUTO-FILLER")
    print("=" * 65)
    print(" 👉 TA3LIMAT (INSTRUCTIONS):")
    print(" 1. Fteh SMART GestCaisse 3la Tableau d les Articles.")
    print(" 2. Séléctionni l-article l-lowel li bghiti tebda menno.")
    print(" 3. Bddel l-fenêtre l GestCaisse DABA. L-Robot ghadi yebda f 5 tawani...")
    print(f"    (Touche d'ouverture: [{open_key.upper()}])")
    print(" ⚠️ ARRET D'URGENCE: Dwer la souris l qent l-foqani 3la liser (0, 0) bach twaqqfo f ay wqt.")
    print("=" * 65)

    for i in range(5, 0, -1):
        print(f" Bdaya f {i} tawani...", end="\r")
        time.sleep(1)
    print("\n🚀 L-Robot bda l-khdema daba...\n")

    filled = 0
    skipped = 0

    key_to_press = Key.f2 if open_key.lower() == "f2" else Key.enter

    for idx in range(1, count + 1):
        # Emergency stop check
        cur_x, cur_y = mouse_controller.position
        if cur_x < 15 and cur_y < 15:
            print("\n🛑 Arret d'urgence déclenché ! L-Robot t-waqqef.")
            break

        print(f"[{idx}/{count}] Processing row...")

        # 1. Press F2 or Enter to open the article
        kb_controller.press(key_to_press)
        kb_controller.release(key_to_press)
        time.sleep(0.65)

        gestcaisse_hwnd = user32.GetForegroundWindow()
        success = auto_attach_photo_for_active_article(auto_save=True)
        if success:
            filled += 1
        else:
            skipped += 1
            # Close dialog / return to list if open
            kb_controller.press(Key.esc)
            kb_controller.release(Key.esc)

        time.sleep(0.4)

        # 2. Press Down Arrow to move to next article in table
        kb_controller.press(Key.down)
        kb_controller.release(Key.down)
        time.sleep(0.3)

    print("\n" + "=" * 65)
    print(f"✨ KHMAL BATCH: {filled} tsawer t-lasqo | {skipped} dazo bla tsawer.")
    print("=" * 65)

def interactive_menu():
    print("=" * 65)
    print("       🤖 SMART GESTCAISSE - ASSISTANT AUTO-FILLER")
    print("=" * 65)
    print(" Khtar chno bghiti tdir:")
    print("  [1] Mode Hotkey F9 (Khellih khddam, wrek 3la F9 f GestCaisse)")
    print("  [2] Mode Batch Automatique (Kay-dwer 3la l-articles bohdito)")
    print("  [3] Télécharger ga3 tsawer dial les modèles en avance")
    print("  [4] Test 1 Article Daba")
    print("  [0] Khroj")
    print("=" * 65)
    choice = input("👉 Khtar raqm (1-4): ").strip()

    if choice == "1":
        run_hotkey_listener()
    elif choice == "2":
        nb = input("Chhal mn article bghiti t3emmer? (par défaut 30): ").strip()
        limit = int(nb) if nb.isdigit() else 30
        key_input = input("Touche bach kay-fteh l'article f GestCaisse? (f2 / enter, défaut f2): ").strip().lower()
        key = "enter" if key_input == "enter" else "f2"
        run_batch_autofiller(count=limit, open_key=key)
    elif choice == "3":
        print("\n📦 Téléchargement d ga3 tsawer en cours...")
        sync_missing_images()
    elif choice == "4":
        print("\nBddel l-fenêtre l GestCaisse daba... Test ghadi yebda f 3 tawani:")
        for i in range(3, 0, -1):
            print(f" {i}...", end="\r")
            time.sleep(1)
        print("\n⚡ Test en cours...")
        auto_attach_photo_for_active_article()
    else:
        print("Bslama!")

if __name__ == "__main__":
    if "--hotkey" in sys.argv:
        run_hotkey_listener()
    elif "--batch" in sys.argv:
        limit = 50
        for arg in sys.argv[1:]:
            if arg.isdigit():
                limit = int(arg)
                break
        open_key = "enter" if "--enter" in sys.argv else "f2"
        run_batch_autofiller(count=limit, open_key=open_key)
    elif "--sync-images" in sys.argv:
        sync_missing_images()
    elif "--test" in sys.argv:
        auto_attach_photo_for_active_article()
    else:
        interactive_menu()
