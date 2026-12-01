from pathlib import Path

file_path = Path(r"c:\Users\Dell\Downloads\best brand-20261014T222016Z-1-001\best brand\Script - Copy\services\background_worker.py")
with open(file_path, "r", encoding="utf-8") as f:
    code = f.read()

# Replace start method to disable db_thread and clip_thread
old_start = '''    def start(self):
        self.running = True
        log("=========================================================")
        log("🤖 SMART GestCaisse Bridge - MULTI-IMAGE SELECTOR (F2)")
        log("   👉 Press [F2] in GestCaisse:")
        log("   1. Downloads 3 best candidate images into a dedicated SKU folder")
        log("   2. Opens GestCaisse File Dialog navigated directly into that folder")
        log("   3. YOU choose the exact image you want with 1 click!")
        log("=========================================================\\n")

        dialog_thread = threading.Thread(target=self._file_dialog_watcher_loop, daemon=True)
        dialog_thread.start()

        db_thread = threading.Thread(target=self._hfsql_watcher_loop, daemon=True)
        db_thread.start()

        clip_thread = threading.Thread(target=self._clipboard_monitor_loop, daemon=True)
        clip_thread.start()

        try:
            self.keyboard_listener = keyboard.Listener(on_release=self._on_key_release)
            self.keyboard_listener.start()
        except Exception as e:
            log(f"  ⚠️ Keyboard listener notice: {e}")'''

new_start = '''    def start(self):
        self.running = True
        log("=========================================================")
        log("🤖 SMART GestCaisse Bridge - MULTI-IMAGE SELECTOR (F2 SEULEMENT)")
        log("   👉 Mode Manuel F2 Activé (0 interférence f l-PC):")
        log("   • Clipboard Auto-Search : DÉSACTIVÉ (Copy/Paste 3adi)")
        log("   • DB Auto-Image Search : DÉSACTIVÉ")
        log("   • Image Search déclenché UNIQUEMENT quand vous pressez [F2]!")
        log("=========================================================\\n")

        dialog_thread = threading.Thread(target=self._file_dialog_watcher_loop, daemon=True)
        dialog_thread.start()

        # Désactivé à la demande de l'utilisateur: Aucune recherche auto sur DB ou Clipboard
        # db_thread.start()
        # clip_thread.start()

        try:
            self.keyboard_listener = keyboard.Listener(on_release=self._on_key_release)
            self.keyboard_listener.start()
        except Exception as e:
            log(f"  ⚠️ Keyboard listener notice: {e}")'''

if old_start in code:
    code = code.replace(old_start, new_start)
    with open(file_path, "w", encoding="utf-8") as f:
        f.write(code)
    print("Successfully patched background_worker.py: Disabled DB auto-search and Clipboard auto-search!")
else:
    print("Could not match exact old_start, trying normalized replace...")
    # Attempt replace of just the thread starts
    target = '''        db_thread = threading.Thread(target=self._hfsql_watcher_loop, daemon=True)
        db_thread.start()

        clip_thread = threading.Thread(target=self._clipboard_monitor_loop, daemon=True)
        clip_thread.start()'''
    sub = '''        # db_thread et clip_thread désactivés (F2 uniquement)'''
    if target in code:
        code = code.replace(target, sub)
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(code)
        print("Replaced thread starts successfully!")
    else:
        print("Target threads not found!")
