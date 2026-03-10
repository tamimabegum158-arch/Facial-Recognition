# How to Deploy Face Recognition Attendance System

## Option 1: Linux server (VPS – Ubuntu/Debian)

### 1. Prepare the server

- Rent a VPS (e.g. DigitalOcean, Linode, AWS EC2, or any Linux server).
- SSH into the server: `ssh user@your-server-ip`

### 2. Install dependencies

```bash
sudo apt update
sudo apt install -y python3 python3-pip python3-venv git
```

### 3. Clone your repo

```bash
cd /var/www   # or any folder you prefer
sudo git clone https://github.com/tamimabegum158-arch/Facial-Recognition.git
sudo chown -R $USER:$USER Facial-Recognition
cd Facial-Recognition
```

### 4. Create virtual environment and install packages

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
pip install gunicorn
```

### 5. Create `.env` on the server

```bash
cp .env.example .env
nano .env
```

Set at least:

- `SECRET_KEY` = a long random string (e.g. `openssl rand -hex 32`)
- `DATABASE_URL` = leave empty for SQLite, or use MySQL URL if you have one
- `MAIL_*` = only if you want email (optional)

Save and exit (Ctrl+X, Y, Enter).

### 6. Run the app (production mode)

**Simple way (runs in foreground; use for testing):**

```bash
source venv/bin/activate
export PRODUCTION=1
python app.py
```

**With Gunicorn (recommended for production):**

```bash
source venv/bin/activate
gunicorn -w 2 -b 0.0.0.0:5000 "app:app"
```

- `-w 2` = 2 workers  
- `-b 0.0.0.0:5000` = listen on port 5000 for all IPs  

**Run in background with `nohup`:**

```bash
source venv/bin/activate
nohup gunicorn -w 2 -b 0.0.0.0:5000 "app:app" > gunicorn.log 2>&1 &
```

Then open: `http://your-server-ip:5000`

### 7. (Optional) Use Nginx + HTTPS

Install Nginx and a certificate (e.g. Let’s Encrypt):

```bash
sudo apt install -y nginx certbot python3-certbot-nginx
sudo certbot --nginx -d yourdomain.com
```

Example Nginx config for your app (`/etc/nginx/sites-available/face-attendance`):

```nginx
server {
    listen 80;
    server_name yourdomain.com;
    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Enable and reload:

```bash
sudo ln -s /etc/nginx/sites-available/face-attendance /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
```

### 8. Run app as a systemd service (starts on reboot)

Create `/etc/systemd/system/face-attendance.service`:

```ini
[Unit]
Description=Face Recognition Attendance
After=network.target

[Service]
User=www-data
WorkingDirectory=/var/www/Facial-Recognition
Environment="PATH=/var/www/Facial-Recognition/venv/bin"
ExecStart=/var/www/Facial-Recognition/venv/bin/gunicorn -w 2 -b 127.0.0.1:5000 "app:app"
Restart=always

[Install]
WantedBy=multi-user.target
```

Then:

```bash
sudo systemctl daemon-reload
sudo systemctl enable face-attendance
sudo systemctl start face-attendance
sudo systemctl status face-attendance
```

---

## Option 2: Windows server

1. Install Python 3.8+ and Git.
2. Clone the repo, open a terminal in the project folder.
3. Create venv and install:

   ```powershell
   python -m venv venv
   .\venv\Scripts\activate
   pip install -r requirements.txt
   ```

4. Copy `.env.example` to `.env` and set `SECRET_KEY`, etc.
5. Run with Waitress (production):

   ```powershell
   $env:PRODUCTION="1"
   python app.py
   ```

   Or run in background (e.g. as a Windows Service or scheduled task).

---

## Option 3: Cloud platforms (Railway, Render, etc.)

- **Railway / Render:** Connect your GitHub repo, set **build command** `pip install -r requirements.txt` and **start command** `gunicorn -w 2 -b 0.0.0.0:$PORT app:app` (use `$PORT` if the platform provides it).
- Add **environment variables** in the dashboard: `SECRET_KEY`, `DATABASE_URL`, `MAIL_*` (no `.env` file needed).
- **Note:** Face recognition needs a webcam; these platforms usually don’t have one. Use them for the **web app and database**; run **Live Recognition / camera** on a local machine or a server that has a camera.

---

## After deployment

1. Open the app URL and log in (default **admin** / **admin123**).
2. **Change the admin password** (e.g. add a new admin under Admins and use that, or change the default).
3. Add persons and capture faces from a device that has a camera (same network as server or local).
4. If you use **HTTPS**, set `SESSION_COOKIE_SECURE = True` in production (Flask config) so login works over HTTPS.

---

## Quick checklist

| Step                    | Done |
|-------------------------|------|
| Clone repo on server    |      |
| Create venv, install deps |    |
| Create `.env` (SECRET_KEY, etc.) | |
| Run with Gunicorn or `PRODUCTION=1` | |
| (Optional) Nginx + SSL   |      |
| (Optional) systemd service |     |
| Change default admin password |   |
