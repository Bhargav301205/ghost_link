from __future__ import annotations
import os, shutil, subprocess, sys, time, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
HOST, PORT = "0.0.0.0", 8765
CLOUDFLARED = Path(r"C:\Program Files (x86)\cloudflared\cloudflared.exe")

def main():
    print("\n=== GHOSTLINK | Network Systems Lab ===", flush=True)
    print(f"Local: http://localhost:{PORT}", flush=True)
    print("Starting server...", flush=True)
    server = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "ghostlink.server:app",
         "--host", HOST, "--port", str(PORT)],
        cwd=ROOT
    )
    tunnel = None
    try:
        for _ in range(40):
            if server.poll() is not None:
                raise RuntimeError("GHOSTLINK server stopped during startup.")
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health", timeout=1)
                break
            except Exception:
                time.sleep(0.5)
        else:
            raise RuntimeError("GHOSTLINK server did not become ready.")
        print("\nGHOSTLINK SERVER READY.", flush=True)
        exe = shutil.which("cloudflared")
        if not exe and CLOUDFLARED.exists():
            exe = str(CLOUDFLARED)
        if exe:
            print("Starting Cloudflare HTTPS Quick Tunnel...", flush=True)
            tunnel = subprocess.Popen(
                [exe, "tunnel", "--url", f"http://127.0.0.1:{PORT}"],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, bufsize=1
            )
            import re, threading
            def relay_output():
                for line in tunnel.stdout:
                    print("[cloudflared] " + line.rstrip(), flush=True)
                    match = re.search(r"https://[a-z0-9-]+\.trycloudflare\.com", line, re.I)
                    if match:
                        print("\n" + "="*68, flush=True)
                        print("SHARE THIS HTTPS LINK WITH NOVA, ECHO AND PHANTOM:", flush=True)
                        print(match.group(0), flush=True)
                        print("="*68 + "\n", flush=True)
            threading.Thread(target=relay_output, daemon=True).start()
        else:
            print("\nCloudflare executable not found. Install cloudflared once or use LAN HTTP for local-only testing.", flush=True)
            print("LAN link: http://<HOST-LAPTOP-IP>:8765", flush=True)
        print("\nKeep this window open. Press Ctrl+C to stop.", flush=True)
        while server.poll() is None:
            if tunnel and tunnel.poll() is not None:
                print("Cloudflare tunnel stopped. Restart the tunnel process to get a new link.", flush=True)
                tunnel = None
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nStopping GHOSTLINK...", flush=True)
    finally:
        if tunnel and tunnel.poll() is None:
            tunnel.terminate()
            try: tunnel.wait(timeout=5)
            except subprocess.TimeoutExpired: tunnel.kill()
        if server.poll() is None:
            server.terminate()
            try: server.wait(timeout=5)
            except subprocess.TimeoutExpired: server.kill()

if __name__ == "__main__":
    main()
