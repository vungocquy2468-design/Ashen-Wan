# Nhật ký đưa Ashen Wan lên VPS — 06/12/2026

Ghi lại từng bước đã làm để đưa Ashen Wan lên https://ashenwan.io.vn: lệnh nào, chạy ở đâu, để làm gì, và các lỗi đã gặp. Bản tra cứu ngắn gọn (cấu hình, vận hành) ở [deploy.md](deploy.md); file này để đọc lại và học.

> Các lệnh v1 dưới đây ghi lại lần cài đầu. Bản đang chạy dùng v2. Xem [hướng dẫn vận hành và khôi phục](deploy.md#dữ-liệu-trên-vps-đang-hoạt-động) trước khi chuyển dữ liệu.

## 0. Bức tranh chung

```
Máy bạn (Windows)                                VPS (Ubuntu, 157.66.218.59)
─────────────────                                ───────────────────────────
code ──git push──► GitHub ──git clone/pull──►    ~/Ashen-Wan (code)
.env.vps ─────────────scp────────────────────►   ~/Ashen-Wan/.env (secret)
data/, backups/ ──────scp────────────────────►   ~/Ashen-Wan/data, backups
                                                  docker compose: web (Caddy) · backend · postgres · qdrant · redis
Trình duyệt ──https://ashenwan.io.vn──► DNS (Tenten: A → 157.66.218.59) ──► Caddy :443
```

- **Code** đi qua GitHub. **Secret** (`.env`) và **dữ liệu** (database, ảnh, video) không bao giờ lên GitHub: chép thẳng qua SSH bằng `scp`.
- **Hai cửa sổ terminal**: luôn để ý mình đang gõ ở đâu.

| Dấu nhắc | Máy | Lệnh dùng |
| --- | --- | --- |
| `PS D:\Workspace\Ashen-Wan>` | Máy bạn (Windows, PowerShell) | `ssh`, `scp`, `tar`, `make backup`, `Remove-Item`… |
| `root@ashen-wan:~/Ashen-Wan#` | VPS (Linux, bash) | `apt`, `make`, `docker`, `nano`, `chown`, `tmux`… |

Gõ lệnh PowerShell vào VPS sẽ báo `command not found` (ví dụ `Remove-Item`). Linux phân biệt hoa thường: `cd Ashen-wan` lỗi, `cd Ashen-Wan` mới đúng.

## 1. Thuê VPS

- vpssieutoc.vn, gói PLAT RAM 2: KVM, 2 vCPU, 8 GB RAM (dùng được 7,8 GB), 40 GB SSD, Ubuntu 24.04.
- Vì sao 8 GB: backend giữ model embedding Qwen3 trên CPU ~2,4 GB, đỉnh đo ~3,5 GB; cộng PostgreSQL, Qdrant, Redis, Caddy ~6 GB (xem [deploy.md](deploy.md#cấu-hình-vps)).
- Nhà cung cấp gửi IP và mật khẩu root. Không gửi mật khẩu này cho ai, kể cả vào chat.

## 2. Đăng nhập bằng khóa SSH thay vì mật khẩu

**Máy bạn** — tạo cặp khóa (một lần):

```powershell
ssh-keygen -t ed25519 -f $HOME\.ssh\ashen-wan-prod
```

- Tạo hai file: `ashen-wan-prod` (**khóa riêng**, giữ trên máy, không gửi ai) và `ashen-wan-prod.pub` (**khóa công khai**, đưa lên VPS).
- Khóa giống chìa và ổ khóa: `.pub` là ổ khóa gắn vào VPS, file không đuôi là chìa trong túi bạn.

**VPS** — đăng nhập lần đầu bằng mật khẩu root rồi dán khóa công khai:

```bash
mkdir -p ~/.ssh && nano ~/.ssh/authorized_keys      # dán nội dung file .pub, Ctrl+O Enter, Ctrl+X
chmod 700 ~/.ssh && chmod 600 ~/.ssh/authorized_keys
passwd                                               # đổi mật khẩu root nhà cung cấp gửi
```

**Từ đó đăng nhập** bằng khóa:

```powershell
ssh -i $HOME\.ssh\ashen-wan-prod root@157.66.218.59
```

Lỗi đã gặp:
- `Connection closed`: VPS vừa tạo, chưa khởi động xong. Chờ vài phút.
- `Permission denied`: sai mật khẩu khi copy (thừa/thiếu ký tự).
- Gõ mật khẩu bị mất ký tự: bộ gõ tiếng Việt (Telex) đang bật. Chuyển sang **ENG** trước khi gõ mật khẩu.

## 3. Cài VPS lần đầu

```bash
apt update && apt upgrade -y        # cập nhật hệ điều hành
reboot                              # nạp kernel mới
```

Gặp hộp thoại chọn bàn phím thì chọn **English (US)**.

**Docker** (theo hướng dẫn chính thức docs.docker.com, mục apt repository), kiểm tra:

```bash
docker --version && docker compose version     # Docker 29.10.1, Compose v5.8.1
```

**Tường lửa ufw** — chỉ mở SSH và web:

```bash
ufw allow OpenSSH && ufw allow 80/tcp && ufw allow 443/tcp && ufw allow 443/udp && ufw enable
```

- Phải `allow OpenSSH` **trước** `enable`, nếu không sẽ tự khóa mình ngoài VPS.
- GitHub không cần mở cổng: VPS chủ động kết nối ra GitHub, tường lửa chỉ chặn chiều vào.

**Swap 4 GB** — RAM dự phòng trên ổ đĩa, tránh bị tắt tiến trình khi RAM đầy:

```bash
fallocate -l 4G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
echo '/swapfile none swap sw 0 0' >> /etc/fstab      # bật lại sau mỗi lần khởi động
```

**make** (Ubuntu tối giản chưa có):

```bash
apt install -y make
```

## 4. Tên miền

- Mua `ashenwan.io.vn` ở Tenten (40.800đ năm đầu, gia hạn ~50k). Tên miền `.vn` cần khai CCCD và làm **eKYC**, nếu không có thể bị tạm ngưng.
- Vào **Quản lý tên miền → Cài đặt DNS → Thêm bản ghi**:

| Loại | Tên | Giá trị |
| --- | --- | --- |
| A | `@` | `157.66.218.59` |

- `@` là tên miền gốc. Không thêm `www` vì Caddy chỉ phục vụ `ashenwan.io.vn`.
- Kiểm tra từ máy bạn:

```powershell
nslookup ashenwan.io.vn 8.8.8.8      # phải ra Address: 157.66.218.59
```

## 5. Đăng nhập Google/Discord cho tên miền thật

OAuth chỉ chuyển người dùng về địa chỉ đã đăng ký trước, nên phải thêm địa chỉ production:

| Nơi | Thêm |
| --- | --- |
| Google Cloud → APIs & Services → Credentials → OAuth client → Authorized redirect URIs | `https://ashenwan.io.vn/api/auth/google/callback` |
| Google Auth Platform → Branding → Authorized domains | `ashenwan.io.vn` |
| Google Auth Platform → Audience | **Publish app** (Testing chỉ cho email trong Test users) |
| Discord Developer Portal → OAuth2 → Redirects | `https://ashenwan.io.vn/api/auth/discord/callback` |
| Discord → OAuth2 → Client Secret | **Reset Secret** (secret cũ từng bị lộ) |

Giữ các URI `localhost` cũ để máy bạn vẫn đăng nhập được. `.env` ở máy vẫn dùng `localhost:25173`, chỉ `.env` trên VPS dùng tên miền.

## 6. Đưa code lên: git clone

**VPS:**

```bash
git clone -b main https://github.com/vungocquy2468-design/Ashen-Wan.git ~/Ashen-Wan
cd ~/Ashen-Wan && git log --oneline -1        # đối chiếu commit với GitHub
```

- Repo public nên clone qua HTTPS, không cần deploy key.
- Lần sau cập nhật code: `cd ~/Ashen-Wan && git pull && make prod-up`.

## 7. File .env trên VPS

`.env` chứa secret (OpenAI key, Google/Discord secret, mật khẩu database). Mẫu: [`.env.production.example`](../../.env.production.example).

**Cách đã làm: soạn ở máy bằng VS Code rồi chép lên** (dễ hơn gõ trong `nano`):

1. Máy bạn: `.env.vps` = bản sao mẫu, điền giá trị (copy từ `.env` của máy). `.gitignore` có `.env.*` nên file này không bao giờ bị commit.
2. Chép lên:
   ```powershell
   scp -i $HOME\.ssh\ashen-wan-prod .env.vps root@157.66.218.59:~/Ashen-Wan/.env
   ```
3. VPS:
   ```bash
   chmod 600 .env && sed -i 's/\r$//' .env && sed -i "s|<mat-khau-manh>|$(openssl rand -hex 24)|" .env
   ```
   - `chmod 600`: chỉ root đọc được.
   - `sed -i 's/\r$//'`: bỏ ký tự xuống dòng kiểu Windows (CRLF), Linux chỉ dùng LF.
   - `openssl rand -hex 24`: máy sinh mật khẩu PostgreSQL 48 ký tự ngẫu nhiên. Mật khẩu máy–máy để máy sinh là cách chuẩn; không cần nhớ, xem lại bằng `grep POSTGRES_PASSWORD .env`.
4. Kiểm tra mà không in secret:
   ```bash
   grep -n '<' .env; grep -nE '^[A-Z_]+=$' .env
   ```
   Không còn `<...>` nào; chỉ các dòng cố ý để trống.

Các dòng đáng chú ý:

| Biến | Giá trị | Vì sao |
| --- | --- | --- |
| `SITE_ADDRESS` | `ashenwan.io.vn` | Caddy xin chứng chỉ HTTPS cho tên này |
| `AUTH_PUBLIC_ORIGIN` | `https://ashenwan.io.vn` | Gốc để ghép callback OAuth |
| `GOOGLE_REDIRECT_URI`, `DISCORD_REDIRECT_URI` | Để trống (hoặc điền đúng từng ký tự) | Trống thì tự ghép từ `AUTH_PUBLIC_ORIGIN` |
| `OPENAI_API_KEY` | Key riêng tên `ashen-wan-vps` | Lộ thì xóa riêng key này; xem chi phí riêng |
| `CLIENT_IP_HEADER` | Trống | Chỉ dùng khi đặt Cloudflare phía trước |

Cách chuyên nghiệp hơn khi có đội/nhiều server: GitHub Actions Secrets, SOPS, secret manager (Doppler, Vault…). Với một VPS, soạn tay + `scp` là đủ.

## 8. Đưa dữ liệu lên — hai cách

`data/` và `models/` không có trong Git. VPS cần: **chunk trong PostgreSQL**, **vector trong Qdrant**, **ảnh** `data/media`, **model** embedding.

### Model embedding (cả hai cách đều cần)

```bash
mkdir -p models && chown -R 10001:10001 models
make prod-model        # build image backend rồi tải Qwen3 ~1,2 GB vào ./models, in "Model ready"
```

- `chown 10001`: backend chạy bằng user số 10001 (không phải root) nên cần quyền ghi `models` và đọc `data/media`.
- Cảnh báo `HF_TOKEN` không sao: tải không đăng nhập Hugging Face chỉ bị giới hạn tốc độ.

### Cách 1 — ingest + index lại trên VPS (đã thử, bỏ giữa chừng)

**Máy bạn** — nén dữ liệu thô và ảnh, chép lên:

```powershell
tar -czf data.tgz data/categories_vs1 data/media
ssh -i $HOME\.ssh\ashen-wan-prod root@157.66.218.59 "mkdir -p ~/upload"
scp -i $HOME\.ssh\ashen-wan-prod data.tgz root@157.66.218.59:~/upload/
```

**VPS:**

```bash
cd ~/Ashen-Wan && tar -xzf ~/upload/data.tgz
chown -R 10001:10001 data/media
make migrate           # tạo bảng PostgreSQL (alembic)
make validate-data     # chỉ kiểm CSV: 27.253 entity, 34.676 chunk, 26.197 quan hệ
make ingest            # ghi chunk vào PostgreSQL (vài phút)
tmux new -s index      # phiên giữ chạy dù rớt SSH
make index             # tính vector cho từng chunk bằng CPU, ghi Qdrant
```

`make index` làm gì: biến mỗi chunk thành một vector 1.024 số thể hiện **ý nghĩa** đoạn văn. Nhờ vậy agent tìm được đoạn **cùng ý** dù không trùng chữ.

**Số đo thật:** 2 vCPU chạy ~194%, chỉ ~**0,6 vector/giây** (64 vector mỗi ~2 phút) → ~**15–18 giờ** cho 34.676 chunk. Máy bạn có GPU nên nhanh hơn nhiều. Vì vậy chuyển sang cách 2.

**tmux** — giữ lệnh dài chạy trên VPS khi tắt máy hay rớt mạng:

| Phím/lệnh | Tác dụng |
| --- | --- |
| `tmux new -s index` | Mở phiên tên `index` (thanh xanh ở dưới) |
| `Ctrl+B` thả tay rồi `D` | **Thoát ra, lệnh vẫn chạy** |
| `tmux attach -t index` | Vào xem lại |
| `Ctrl+C` | **Dừng lệnh** (đã lỡ bấm — index dừng ở 256 vector; chạy lại `make index` sẽ làm tiếp, không mất phần đã xong) |
| `exit` | Đóng hẳn phiên khi không cần nữa |

### Cách 2 — sao lưu ở máy, khôi phục trên VPS (đã dùng)

Hai máy không nối database với nhau: **xuất ra file → chép file → nạp file vào**.

```
Máy bạn: PostgreSQL + Qdrant ──make backup──► backups/<thời-điểm>/ ──scp──► VPS ──make restore──► PostgreSQL + Qdrant
```

**Máy bạn** (stack Docker đang chạy):

```powershell
make backup
```

- [scripts/backup.sh](../../scripts/backup.sh) tạo `backups/20261206-103453/` (224 MB):
  - `postgres.dump`: `pg_dump` dạng custom — chunk, tài khoản, lịch sử admin.
  - `qdrant-ashen_chunks_qwen3_v1.snapshot`: snapshot collection vector.
- Tự giữ 7 bản mới nhất.

**Chép lên và kiểm tra nguyên vẹn:**

```powershell
ssh -i $HOME\.ssh\ashen-wan-prod root@157.66.218.59 "mkdir -p ~/Ashen-Wan/backups"
scp -i $HOME\.ssh\ashen-wan-prod -r backups\20261206-103453 root@157.66.218.59:~/Ashen-Wan/backups/
ssh -i $HOME\.ssh\ashen-wan-prod root@157.66.218.59 "sha256sum ~/Ashen-Wan/backups/20261206-103453/*"
Get-FileHash backups\20261206-103453\*
```

sha256 là "vân tay" của file: hai bên khớp nghĩa là file trên VPS giống hệt.

**VPS:**

```bash
make restore BACKUP=backups/20261206-103453
```

- [scripts/restore.sh](../../scripts/restore.sh): `pg_restore --clean` ghi đè PostgreSQL, upload snapshot ghi đè collection Qdrant. Dữ liệu ingest dở của cách 1 bị thay hết, đúng ý.
- Kết quả: **34.676 chunk** và **34.676 vector**, giống hệt máy bạn. Mất vài phút.
- Ảnh `data/media` đã có sẵn từ bước giải nén ở cách 1; nếu đi thẳng cách 2 thì chép `data/media` riêng (nén `tar` như trên).

### So sánh

| | Cách 1: ingest + index trên VPS | Cách 2: backup ở máy + restore |
| --- | --- | --- |
| Thời gian trên VPS | ~15–18 giờ (đo 06/12) | Vài phút |
| Tải VPS | CPU gần 200%, ~3,4 GB RAM backend | Nhẹ |
| Kết quả | Gần giống (GPU FP16 ở máy vs CPU FP32 trên VPS) | **Giống hệt** dữ liệu đã chạy bộ đánh giá |
| Tài khoản, lịch sử admin | Không chuyển | Chuyển theo |
| Tốn OpenAI | Không | Không |

Cách phổ biến: **build dữ liệu một lần ở nơi mạnh, chuyển kết quả lên server**; server production chỉ phục vụ người dùng. Khi đổi dữ liệu sau này: ingest/index ở máy → `make evaluate` → `make backup` → `scp` → `make restore` → tăng `CHAT_CACHE_VERSION` trong `.env` VPS → tạo lại backend.

## 9. Bật web

```bash
make prod-up
```

Làm lần lượt: bật PostgreSQL/Qdrant/Redis → build image backend và web (Caddy + file tĩnh) → `alembic upgrade head` → bật tất cả và chờ healthy. Caddy tự xin chứng chỉ Let's Encrypt qua cổng 80 (cần bản ghi A đúng và ufw mở 80/443).

Kiểm tra từ máy bạn:

```powershell
curl.exe -I https://ashenwan.io.vn/            # 200 + Strict-Transport-Security
curl.exe https://ashenwan.io.vn/api/health     # {"status":"ok"}
curl.exe -I http://ashenwan.io.vn/             # 308 chuyển sang https
```

## 10. Video nền màn đăng nhập

- `web/public/videos/login.webm`, `login.mp4` (~36 MB) nằm trong `.gitignore` (nặng, và là trailer DS3 không có giấy phép dùng lại) → clone không có → trang tự dùng ảnh tĩnh.
- Người dùng chọn đưa lên web công khai, chấp nhận rủi ro bản quyền:

```powershell
scp -i $HOME\.ssh\ashen-wan-prod web\public\videos\login.webm web\public\videos\login.mp4 root@157.66.218.59:~/Ashen-Wan/web/public/videos/
```
```bash
make prod-up      # build lại image web kèm video
```

`git pull` không xóa hai file này; chỉ dựng VPS mới mới phải chép lại.

## 11. Lỗi đã gặp và cách xử lý

| Triệu chứng | Nguyên nhân | Xử lý |
| --- | --- | --- |
| Mật khẩu gõ bị mất ký tự | Bộ gõ Telex | Chuyển ENG |
| `cd Ashen-wan: No such file` | Linux phân biệt hoa thường | `cd ~/Ashen-Wan` |
| `Remove-Item: command not found` | Gõ lệnh PowerShell trong VPS | Gõ ở cửa sổ máy bạn |
| `make index` dừng, `KeyboardInterrupt`, `Error 130` | Bấm `Ctrl+C` trong tmux | Thoát tmux bằng `Ctrl+B`, `D`; chạy lại thì làm tiếp |
| Video nền không chạy | File video ngoài Git | Chép riêng + `make prod-up` (mục 10) |
| Discord: "Phiên đăng nhập không hợp lệ hoặc đã hết hạn" | `DISCORD_CLIENT_SECRET` trên VPS dán nhầm (48 ký tự; secret Discord 32 ký tự), Discord trả `invalid_client` | Chép secret đúng vào `.env` VPS, `docker compose ... up -d backend` |
| Log có `/api/graphql`, `/api/config` 404 từ IP lạ | Bot quét Internet | Bình thường, đã trả 404 |

Mẹo kiểm tra secret mà không in ra: gọi thử API nhà cung cấp từ trong container backend và chỉ in mã trạng thái (Discord `client_credentials` → 200; OpenAI `GET /v1/models` → 200, không tốn tiền).

## 12. Lệnh vận hành hằng ngày (VPS, trong `~/Ashen-Wan`)

| Việc | Lệnh |
| --- | --- |
| Xem container | `make prod-ps` |
| Xem log | `make prod-logs` |
| Cập nhật code | `git pull && make prod-up` |
| Sửa Caddy | Sửa `deploy/Caddyfile`, rồi `make prod-up` |
| Sửa `.env` | `nano .env`, rồi `make prod-up` (tạo lại container đổi cấu hình) |
| Sao lưu trên VPS | `make backup` |
| Tắt tất cả | `make prod-down` |

Còn có thể làm: tắt đăng nhập SSH bằng mật khẩu, cron `make backup` hằng ngày, GitHub Actions tự deploy khi push, eKYC và gia hạn tên miền trước 06/12/2027.
