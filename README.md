# 🟢 Uptime Monitor — FastAPI Edition

Website availability checker dengan HTML/CSS frontend murni.  
Backend: **FastAPI** · Frontend: **HTML + CSS + Vanilla JS** · Engine: **Playwright** (FB/IG) + **requests**

---

## Struktur File

```
monitoring/
├── main.py           # FastAPI backend + API routes
├── checker.py        # Logic cek URL
├── storage.py        # Baca/tulis data ke file
├── requirements.txt
├── static/
│   ├── index.html    # Dashboard
│   ├── style.css
│   └── app.js
└── data/             # Auto-generated
    ├── urls.json     # Daftar URL (persistent)
    └── logs.txt      # Log hasil cek
```

---

## Instalasi di Laptop (Windows)

```bash
pip install -r requirements.txt
playwright install chromium
uvicorn main:app --reload --port 8000
```

Buka: `http://localhost:8000`

---

## Instalasi di VPS (Ubuntu/Debian)

### 1. Install sistem & dependensi

```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y python3 python3-pip python3-venv git
```

### 2. Upload / clone project

```bash
# Jika pakai scp dari laptop
scp -r monitoring/ user@ip-vps:/home/user/monitoring/

# Atau git clone
git clone https://github.com/username/repo.git
cd repo/
```

### 3. Setup virtual environment

```bash
cd /home/user/monitoring
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 4. Install Playwright + Chromium

```bash
playwright install chromium
playwright install-deps chromium
```

### 5. Test jalankan

```bash
uvicorn main:app --host 0.0.0.0 --port 8000
```

Buka: `http://ip-vps:8000`

---

## Jalankan sebagai Service (systemd)

```bash
sudo nano /etc/systemd/system/uptime-monitor.service
```

```ini
[Unit]
Description=Uptime Monitor FastAPI
After=network.target

[Service]
User=ubuntu
WorkingDirectory=/home/ubuntu/monitoring
ExecStart=/home/ubuntu/monitoring/venv/bin/uvicorn main:app --host 0.0.0.0 --port 8000
Restart=always
RestartSec=5
Environment="PATH=/home/ubuntu/monitoring/venv/bin"

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable uptime-monitor
sudo systemctl start uptime-monitor
sudo systemctl status uptime-monitor
```

---

## Nginx Reverse Proxy (opsional)

```bash
sudo apt install -y nginx
sudo nano /etc/nginx/sites-available/uptime-monitor
```

```nginx
server {
    listen 80;
    server_name monitor.domain-kamu.com;

    location / {
        proxy_pass http://localhost:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

```bash
sudo ln -s /etc/nginx/sites-available/uptime-monitor /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl restart nginx
```

### HTTPS (Certbot)

```bash
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d monitor.domain-kamu.com
```

---

## API Endpoints

| Method | Endpoint | Keterangan |
|---|---|---|
| GET | `/api/urls` | Ambil semua URL |
| POST | `/api/urls` | Tambah URL baru |
| DELETE | `/api/urls/{id}` | Hapus URL |
| POST | `/api/check` | Trigger cek manual |
| GET | `/api/logs?limit=200` | Ambil log |
| GET | `/api/config` | Ambil interval |
| POST | `/api/config` | Set interval |
| GET | `/api/time` | Waktu server WIB |

---

## Troubleshooting

**Playwright error di Windows:**  
Sudah di-handle otomatis via `WindowsProactorEventLoopPolicy`.

**Port 8000 tidak bisa diakses di VPS:**
```bash
sudo ufw allow 8000
```

**Cek log service:**
```bash
sudo journalctl -u uptime-monitor -f
```
