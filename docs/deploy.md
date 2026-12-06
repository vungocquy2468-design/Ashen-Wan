# Triển khai lên VPS

Nhật ký từng bước lần đưa lên https://ashenwan.io.vn (06/12/2026), kèm giải thích và so sánh hai cách đưa dữ liệu: [vps-walkthrough.md](vps-walkthrough.md).

05/12/2026, nhánh `codex/deploy`. **Trạng thái:** cấu hình đã làm và chạy thử production trên máy (kiểm chứng ở cuối); chưa có VPS/tên miền thật.

## Kiến trúc production

```
Internet ─▶ :80/:443  web (Caddy: HTTPS Let's Encrypt, file tĩnh đã build)
                         └─ /api/* ─▶ backend:18000 ─▶ postgres · qdrant · redis
```

- `docker-compose.prod.yml` ghép sau `docker-compose.yml`. Service `web` đổi sang `web/Dockerfile.prod`: Node build file tĩnh, sau đó Caddy (`deploy/Caddyfile`, chép vào image lúc build) phục vụ và chuyển `/api/*` sang backend. Không còn Vite dev server.
- Chỉ cổng 80/443 mở ra Internet. Cổng PostgreSQL, Qdrant, Redis và backend vẫn gắn `127.0.0.1`. Swagger `/docs` của backend không đi qua Caddy (đường đó trả trang web).
- Mọi service có `restart: unless-stopped` và giới hạn RAM.
- Caddy ghi `X-Forwarded-For` mới bằng IP khách và bỏ giá trị khách tự gửi, nên `TRUSTED_PROXY_HOPS=1` ([hạn mức khách](guest-quota.md)).
- Header bảo mật được bật: HSTS, `nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`. File `/assets/*` (tên có hash) được cache 1 năm.

## Cấu hình VPS

| | Tối thiểu | Khuyên dùng |
| --- | --- | --- |
| CPU | 2 vCPU | 4 vCPU |
| RAM | 4 GB **và** swap 4 GB (chậm khi tải nặng) | **8 GB** |
| Ổ đĩa | 30 GB | 40 GB |
| Hệ điều hành | Ubuntu 24.04 LTS | |

Số đo khi chạy thử trên máy:
- Backend nạp Qwen3-Embedding-0.6B float32 trên CPU, giữ khoảng **2,4 GB** thường trực. Với câu dài, phần anon lên 2,8 GB và đỉnh (cả cache file) khoảng **3,5 GB**.
- PostgreSQL 80–160 MB, Qdrant khoảng 85 MB, Redis dưới 10 MB, Caddy khoảng 15 MB.

Giới hạn trong compose là backend 4 GB, Qdrant 1 GB, PostgreSQL 768 MB, Caddy 256 MB, Redis 128 MB, tổng khoảng 6,1 GB. Câu tìm kiếm đầu tiên sau khi bật mất khoảng **16 giây** để nạp model; các câu sau 0,3–2 giây.

Dung lượng: image backend (có torch) vài GB, model 1,2 GB, media 0,3 GB, mỗi bản sao lưu khoảng 0,2 GB (giữ 7 bản).

## 1. Chuẩn bị ngoài VPS

- Khóa SSH: `ssh-keygen -t ed25519 -f ~/.ssh/ashen-wan-prod`.
- Tên miền: bản ghi A trỏ về IP VPS. Nếu dùng Cloudflare, để **DNS only** (mây xám).
- Google Cloud Console: origin `https://<tên-miền>`, redirect `https://<tên-miền>/api/auth/google/callback`. Đường dẫn **không có `/v1`**. Nếu app OAuth đang ở chế độ Testing, chỉ test user đăng nhập được.
- Discord Portal: Reset Secret, thêm redirect `https://<tên-miền>/api/auth/discord/callback`, lấy User ID của mình cho `ADMIN_DISCORD_IDS`.
- OpenAI: dùng key riêng cho VPS và đặt budget limit.
- Mật khẩu PostgreSQL: chuỗi ngẫu nhiên dài.
- Code phải có trên GitHub: push nhánh định triển khai (khuyên dùng `main` sau khi gộp `develop`).

## 2. Cài VPS lần đầu

Đăng nhập bằng `ssh -i ~/.ssh/ashen-wan-prod root@<IP>`, sau đó chạy:

```bash
apt update && apt upgrade -y
apt install -y git make curl ca-certificates ufw

# Docker Engine + Compose plugin từ kho chính thức của Docker (compose >= 2.24 cần cho !override)
install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo $VERSION_CODENAME) stable" > /etc/apt/sources.list.d/docker.list
apt update && apt install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
docker compose version

# Tường lửa: chỉ SSH và web
ufw allow OpenSSH && ufw allow 80/tcp && ufw allow 443/tcp && ufw allow 443/udp && ufw --force enable

# Swap (bắt buộc nếu RAM 4 GB, nên có cả khi 8 GB)
fallocate -l 4G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
echo '/swapfile none swap sw 0 0' >> /etc/fstab
```

Lấy code về. Nếu repo private, tạo deploy key chỉ đọc: `ssh-keygen -t ed25519 -f ~/.ssh/github`, dán file `.pub` vào GitHub → repo → Settings → Deploy keys, rồi:

```bash
GIT_SSH_COMMAND="ssh -i ~/.ssh/github" git clone -b main git@github.com:<owner>/Ashen-Wan.git ~/Ashen-Wan
cd ~/Ashen-Wan
cp .env.production.example .env && nano .env   # điền mọi chỗ <...> và secret
chmod 600 .env
```

## 3. Chuyển dữ liệu từ máy local

`data/` và `models/` không có trong Git. Cách nhanh nhất là sao lưu ở máy rồi khôi phục trên VPS, thay vì ingest và index lại bằng CPU.

**Trên máy local (PowerShell, gốc dự án):**

```powershell
make backup
```

```powershell
scp -i $HOME\.ssh\ashen-wan-prod -r backups\<thời-điểm> data\media root@<IP>:~/upload/
```

Model có hai cách: chép `models\` (1,2 GB) theo cùng cách như trên, hoặc để VPS tự tải bằng `make prod-model`.

Video nền màn vào (`web/public/videos/login.webm`, `login.mp4`, ~36 MB) không có trong Git: chép riêng lên `~/Ashen-Wan/web/public/videos/` rồi `make prod-up` để build vào image web; thiếu thì màn vào dùng ảnh tĩnh. `git pull` không xóa hai file này. Video cắt từ trailer DS3, không có giấy phép dùng lại; người dùng chọn đưa lên web công khai (06/12).

Không nên `make ingest` + `make index` trên VPS: đo 06/12 trên 2 vCPU chỉ ~0,6 vector/giây, tức ~15–18 giờ cho 34.676 chunk; sao lưu/khôi phục mất vài phút và giữ đúng dữ liệu đã đánh giá.

**Trên VPS:**

```bash
cd ~/Ashen-Wan
mkdir -p backups data models
mv ~/upload/<thời-điểm> backups/ && mv ~/upload/media data/
# Backend chạy bằng user 10001: cần đọc media và ghi cache model.
chown -R 10001:10001 models data/media
make prod-model                                  # bỏ qua nếu đã chép models/
make up                                          # PostgreSQL, Qdrant, Redis
make restore BACKUP=backups/<thời-điểm>
make prod-up                                     # build, migrate, bật Caddy + backend
```

Bản sao lưu chứa cả bảng tài khoản, phiên, lịch sử admin và số câu hỏi của máy local. Phiên local không dùng được trên tên miền vì cookie khác origin.

## 4. Kiểm tra sau khi triển khai

- `make prod-ps`: 5 service đều `healthy`.
- `https://<tên-miền>` có ổ khóa và giao diện mở được. `http://` tự chuyển sang `https://`.
- Đăng nhập Google và Discord đều quay về trang chat. Tài khoản có ID trong `ADMIN_DISCORD_IDS` thấy trang admin.
- `make prod-logs`: cột `ip` hiện IP công cộng đã che (`113.161.x.x`), **không** phải `172.x`. Nếu thấy `172.x` thì `TRUSTED_PROXY_HOPS` sai.
- Hỏi một câu để thấy chat chạy thật (tốn token OpenAI). Lần đầu chậm khoảng 16 giây do nạp model.

## 5. Vận hành

| Việc | Lệnh trên VPS |
| --- | --- |
| Cập nhật code | `git pull && make prod-up` (build lại, migrate, tạo lại container đã đổi) |
| Sửa Caddy | Sửa `deploy/Caddyfile`, rồi `make prod-up` (build lại image web) |
| Xem log | `make prod-logs` |
| Trạng thái | `make prod-ps` |
| Dừng | `make prod-down` (giữ dữ liệu) |
| Sao lưu tay | `make backup` (giữ 7 bản mới nhất trong `backups/`) |
| Khôi phục | `make restore BACKUP=backups/<thời-điểm>` (**ghi đè**; dừng backend trước) |

Sao lưu tự động hằng ngày lúc 03:00: chạy `crontab -e`, thêm dòng

```
0 3 * * * cd /root/Ashen-Wan && bash scripts/backup.sh >> backups/backup.log 2>&1
```

Bản sao lưu nằm trên cùng VPS. Thỉnh thoảng nên chép một bản về máy (`scp`) phòng khi mất VPS.

## Lưu ý

- **Cloudflare mây cam:** Caddy sẽ thấy IP của Cloudflare. Khi đó phải đặt `CLIENT_IP_HEADER=CF-Connecting-IP` **và** dùng tường lửa chỉ nhận dải IP Cloudflare. Nếu không, mọi khách dùng chung hạn mức, hoặc khách giả được IP.
- **HSTS:** trình duyệt nhớ "chỉ dùng HTTPS" trong 1 năm. Đừng thử tên miền thật bằng HTTP sau đó.
- **Khách:** khi đã có HTTPS, ai cũng đăng nhập được. Nên để `GUEST_CHAT_ENABLED=false`, hoặc hạ `GUEST_DAILY_LIMIT`/`GUEST_DAILY_TOTAL`.
- **Đổi mật khẩu PostgreSQL sau khi volume đã tạo:** sửa `.env` không có tác dụng. Phải đổi bằng `ALTER USER` trong psql.
- **Thay dữ liệu hoặc index trên VPS:** tăng `CHAT_CACHE_VERSION` rồi chạy `make prod-up`.

## Kiểm chứng — 05/12/2026

Chạy stack production trên máy Windows với `SITE_ADDRESS=localhost`, cổng 8080/8443, `AUTH_MODE=production`, `AUTH_COOKIE_SECURE=true`, `GUEST_CLIENT_KEY=ip`, `TRUSTED_PROXY_HOPS=1`:
- `make config` (dev, GPU, prod) và `make prod-config` đạt. Image web production 159 MB. 5 service healthy.
- HTTPS 200 có đủ HSTS, nosniff, X-Frame-Options, Referrer-Policy. Đường SPA `/admin/accounts` trả `index.html`. `/assets/*.js` có `immutable`. HTTP 308 sang HTTPS. `/api/health` 200. `/docs` không lộ Swagger.
- Discord login trả 303 với `redirect_uri=https://localhost:8443/api/auth/discord/callback` và cookie `__Host-ashen_oauth; Secure; HttpOnly`.
- Gửi `X-Forwarded-For: 6.6.6.6` giả: log vẫn ghi IP thật đã che (`172.20.x.x`). Điền sẵn bộ đếm ngày của IP đó: `/api/chat` trả 429 `guest_daily_limit` kèm Retry-After, không gọi agent (`requests=?`).
- RAM như mục trên. Lần đầu đặt backend 2,5 GB thì chạm trần (`memory.peak` bằng giới hạn), nên nâng lên 4 GB. Không có sự kiện OOM.
- `make backup` tạo bản 224 MB. Khôi phục vào một project Docker tạm (volume trống, cổng riêng) cho kết quả giống bản gốc: 34.676 chunk, 2 user, migration `d4f8a1c6e295`, 34.676 điểm Qdrant. Project tạm đã xóa và máy đã trả về `make dev`.
- Không gọi OpenAI.

Chưa kiểm: Let's Encrypt với tên miền thật, IP công cộng thật trên Linux, `make prod-model` trên VPS.
