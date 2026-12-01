import os
import sys
import time
import subprocess
import json
import socket
import webbrowser
import urllib.request

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
CLOUDFLARED = os.path.join(PROJECT_DIR, "cloudflared.exe")
FRONTEND_DIR = os.path.join(PROJECT_DIR, "frontend")

def is_port_open(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0

def kill_process(name):
    try:
        subprocess.run(f"taskkill /F /IM {name}", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass

def copy_to_clipboard(text):
    try:
        cmd = f'powershell.exe -NoProfile -Command "Set-Clipboard -Value \'{text}\'"'
        subprocess.run(cmd, shell=True, check=False)
    except Exception:
        pass

def save_link_files(url):
    # 1. Update LIEN_POUR_TELEPHONE.bat
    bat_path = os.path.join(PROJECT_DIR, "LIEN_POUR_TELEPHONE.bat")
    content = f"""@echo off
title BestBrand - Acces Telephone
color 0A
cls
echo ========================================================
echo   BESTBRAND - LIEN ACCESS TELEPHONE / EXTERNE
echo ========================================================
echo.
echo  1. LIEN ONLINE 4G / WI-FI (Cloudflare Tunnel ACTIF):
echo     {url}
echo     (Kheddam direct partout 3la 4G wla Wi-Fi)
echo.
echo --------------------------------------------------------
echo  2. LIEN WI-FI LOCAL (Ila knti f nfs l-Wi-Fi m3a l-PC):
echo     http://192.168.100.35:3000/?admin=true
echo     (Fte7 had l-lien f Safari / Chrome f l-phone)
echo.
echo ========================================================
pause
"""
    try:
        with open(bat_path, "w", encoding="utf-8") as f:
            f.write(content)
    except Exception as e:
        print(f"Warning: could not update LIEN_POUR_TELEPHONE.bat: {e}")

    # 2. Update DERNIER_LIEN_ONLINE.txt
    txt_path = os.path.join(PROJECT_DIR, "DERNIER_LIEN_ONLINE.txt")
    try:
        with open(txt_path, "w", encoding="utf-8") as f:
            f.write(f"{url}\n")
    except Exception:
        pass

def get_quicktunnel_url():
    for _ in range(25):
        try:
            req = urllib.request.Request("http://127.0.0.1:20241/quicktunnel")
            with urllib.request.urlopen(req, timeout=1) as resp:
                data = json.loads(resp.read().decode())
                hostname = data.get("hostname")
                if hostname:
                    return f"https://{hostname}/?admin=true"
        except Exception:
            time.sleep(0.5)
    return None

def main():
    force_fresh = "--fresh" in sys.argv or "-f" in sys.argv
    os.system("title BestBrand - Serveur Online & Cloudflare Tunnel")
    print("=" * 68)
    print("  🚀 DEMARRAGE DU SERVEUR ONLINE BEST BRAND...")
    print("=" * 68)
    
    if force_fresh:
        print("[*] Reinitialisation forcee demandee : fermeture des anciens tunnels...")
        kill_process("cloudflared.exe")
        time.sleep(1)

    # 1. Start Backend if not running
    if not is_port_open(5001):
        print("[*] Lancement du Backend QA Service (Port 5001)...")
        subprocess.Popen(
            [sys.executable, "qa_backend_service.py"],
            cwd=PROJECT_DIR,
            creationflags=subprocess.CREATE_NEW_CONSOLE
        )
        time.sleep(2)
    else:
        print("[OK] Backend Service est deja actif (Port 5001).")

    # 2. Start Frontend if not running
    if not is_port_open(3000):
        print("[*] Lancement du Frontend React/Vite (Port 3000)...")
        subprocess.Popen(
            "npm.cmd run dev -- --host 0.0.0.0 --port 3000",
            cwd=FRONTEND_DIR,
            shell=True,
            creationflags=subprocess.CREATE_NEW_CONSOLE
        )
        time.sleep(3)
    else:
        print("[OK] Frontend Storefront est deja actif (Port 3000).")

    # Wait for local services
    print("[*] Verification des services locaux...")
    for _ in range(20):
        if is_port_open(3000) and is_port_open(5001):
            break
        time.sleep(1)

    # 3. Check cloudflared executable
    if not os.path.exists(CLOUDFLARED):
        print(f"[ERREUR] cloudflared.exe introuvable dans {PROJECT_DIR}")
        input("Appuyez sur Entree pour quitter...")
        return

    # Check if cloudflared is already giving an active url
    online_url = None if force_fresh else get_quicktunnel_url()
    cf_proc = None

    if not online_url:
        kill_process("cloudflared.exe")
        time.sleep(1)
        print("[*] Generation d'un NOUVEAU Cloudflare Tunnel...")
        cf_proc = subprocess.Popen(
            [CLOUDFLARED, "tunnel", "--metrics", "localhost:20241", "--url", "http://localhost:3000"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        online_url = get_quicktunnel_url()

    if not online_url:
        print("[ERREUR] Impossible de recuperer le lien Cloudflare Tunnel.")
        input("Appuyez sur Entree pour quitter...")
        return

    # Copy to clipboard & update files
    copy_to_clipboard(online_url)
    save_link_files(online_url)

    # Clean display
    os.system("cls")
    print("=" * 68)
    print("  🚀 BEST BRAND - LIEN ONLINE OPERATIONNEL 100% !")
    print("=" * 68)
    print()
    print("  📱 NOUVEAU LIEN ONLINE 4G / WI-FI (Copie dans le presse-papier):")
    print(f"     👉  {online_url}  👈")
    print()
    print("     (Daba t9der t-collih direct f WhatsApp b Ctrl+V)")
    print()
    print("  💻 LIEN LOCAL PC:")
    print("     http://localhost:3000/?admin=true")
    print()
    print("=" * 68)
    print("  [!] Khalli had la fenetre ouverte pour que le lien reste actif.")
    print("  [!] Pour generer un autre nouveau lien, relancez simplement ce fichier.")
    print("=" * 68)

    # Open in browser automatically
    try:
        webbrowser.open(online_url)
    except Exception:
        pass

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        if cf_proc:
            cf_proc.terminate()
        print("\nFermeture du tunnel...")

if __name__ == "__main__":
    main()
