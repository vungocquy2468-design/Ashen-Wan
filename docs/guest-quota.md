# Hạn mức khách — thiết kế

05/12/2026, nhánh `codex/guest-quota`. **Trạng thái: đã làm** (kiểm chứng ở cuối). Dùng cho cả máy local (Wi-Fi/Radmin) lẫn VPS sau này.

## Vấn đề

[Chế độ khách](admin-account-access.md#chế-độ-khách) cho người không đăng nhập chat; mỗi câu gọi OpenAI và tính tiền vào cùng một key. Không có giới hạn thì một người (hoặc một script) có thể tiêu hết credit.

## Mục tiêu và ngoài phạm vi

- Mỗi khách có số câu tối đa mỗi ngày, cộng thêm giới hạn nhịp (chống gửi dồn) và trần tổng cho mọi khách.
- Hết lượt thì từ chối **trước** khi gọi retrieval/model: không tốn token.
- Tài khoản đã đăng nhập không bị đếm theo cơ chế này (đã có `chat_usage` và khóa chat).
- Cấu hình được cho local và VPS mà không sửa code.
- Ngoài phạm vi: thống kê khách trên trang admin, chặn tay từng IP, đếm token/tiền. Giới hạn ngân sách tuyệt đối đặt ở OpenAI Platform → Limits (người dùng tự làm).

## Nhận diện khách

Server không cần biết trước ai là ai: mỗi kết nối TCP mang địa chỉ người gửi, nếu không trang web không trả về được. Khó khăn là giữa trình duyệt và backend có các lớp chuyển tiếp, mỗi lớp thay địa chỉ người gửi bằng địa chỉ của nó.

```
Local:  trình duyệt → Docker (cổng 25173) → Vite (web) → backend
VPS:    trình duyệt → [Cloudflare] → Caddy (web tĩnh + /api) → backend
```

Mỗi lớp proxy **nối thêm** địa chỉ nó thấy vào cuối `X-Forwarded-For` (Vite làm vậy nhờ `xfwd: true`). Khách tự gửi được header này, nên phần đầu danh sách là giả mạo được; chỉ các phần tử **cuối** do proxy của mình thêm mới đáng tin.

**Quy tắc:** cấu hình `TRUSTED_PROXY_HOPS` = số proxy của mình đứng trước backend. IP khách = phần tử thứ `TRUSTED_PROXY_HOPS` tính từ **cuối** `X-Forwarded-For`; thiếu phần tử thì dùng địa chỉ kết nối (`request.client.host`).

| Triển khai | Lớp trước backend | `TRUSTED_PROXY_HOPS` | `CLIENT_IP_HEADER` |
| --- | --- | --- | --- |
| Local `make dev` | Vite | 1 | (trống) |
| VPS `make prod-up`: Caddy → backend ([deploy.md](deploy.md)) | Caddy | 1 | (trống) |
| Nếu thêm một proxy nữa giữa Caddy và backend | 2 lớp | 2 | (trống) |
| VPS sau Cloudflare | Cloudflare + các lớp trên | — | `CF-Connecting-IP` |

`CLIENT_IP_HEADER` (khi đặt) thắng `TRUSTED_PROXY_HOPS`, và **chỉ** được đặt khi VPS chặn mọi kết nối không đến từ Cloudflare; nếu không, khách gửi thẳng header giả và có lượt vô hạn. Backend luôn chỉ publish trên `127.0.0.1`/mạng Docker nội bộ, để mọi request phải đi qua các proxy đã khai.

**Khóa đếm:** IPv4 giữ nguyên; IPv6 gom theo dải `/64` (một nhà/thiết bị thường có cả dải, đổi địa chỉ trong dải dễ dàng). Địa chỉ không hợp lệ → dùng địa chỉ kết nối.

**Hệ quả cần biết:**
- Local Wi-Fi/Radmin: mỗi máy một IP (`192.168.1.x`, `26.x.x.x`) — đếm theo máy.
- VPS: thấy IP công cộng của modem/nhà mạng. Cả nhà, quán net, 4G (CGNAT) dùng chung hạn mức; khởi động lại modem có thể được IP mới. Trần tổng là chốt chặn chi phí, hạn mức theo IP chỉ để chia đều.
- Docker Desktop trên Windows thay IP thật bằng IP gateway: đã đo trước đây và đo lại 05/12, mọi request (localhost, Wi-Fi, Radmin) đều là `172.20.0.1`, nên mọi khách thành một. Vì vậy `.env` local đặt `GUEST_CLIENT_KEY=visitor` để đếm theo `X-Visitor-Id` (mã ngẫu nhiên web lưu trong localStorage — xóa dữ liệu trình duyệt là có lượt mới, nhưng trần tổng vẫn giữ). Docker trên Linux (VPS) giữ IP nguồn nên dùng `ip`.

## Ba giới hạn

| Biến | Mặc định | Đếm theo | Hết thì |
| --- | --- | --- | --- |
| `GUEST_PER_MINUTE` | 3 | khách, cửa sổ 60 giây | 429 `guest_rate_limit`, `Retry-After` đến hết cửa sổ |
| `GUEST_DAILY_LIMIT` | 10 | khách, ngày giờ Việt Nam | 429 `guest_daily_limit`, `Retry-After` đến 00:00 |
| `GUEST_DAILY_TOTAL` | 100 | mọi khách, ngày giờ Việt Nam | 429 `guest_total_limit`, `Retry-After` đến 00:00 |

`0` = không giới hạn loại đó. Ngày tính theo `Asia/Ho_Chi_Minh`, giống `chat_usage`. Mọi câu hợp lệ của khách đều tính một lượt, kể cả cache hit hoặc lỗi model: muốn biết cache hit phải chạy tra cứu trước, phức tạp hơn mà tiết kiệm không đáng kể; cách này cũng giống `chat_usage` của tài khoản. Câu bị 422 (body sai) không tính vì kiểm hạn mức chạy sau validate.

## Luồng `POST /api/chat`

1. FastAPI validate body (422 nếu sai, không đếm).
2. `require_chat_user`: có phiên → tài khoản (403 nếu khóa), bỏ qua hạn mức khách; không phiên và cờ khách tắt → 401.
3. Khách: `client_key(request)` → `guest_quota.consume(key)`.
4. Redis chạy một script Lua: đọc ba bộ đếm; nếu cái nào đã chạm giới hạn thì trả lý do và **không tăng gì**; nếu không thì tăng cả ba và đặt hạn sống. Một lệnh nguyên tử nên hai request song song không vượt hạn mức.
5. Bị từ chối → 429, `detail` là mã lý do, kèm `Retry-After`; còn lượt → trả lời như cũ, trường `guest_remaining` trong body = số lượt còn trong ngày (nhỏ hơn của hạn mức riêng và trần tổng; `null` khi không giới hạn theo ngày hoặc là tài khoản).
6. Redis lỗi/không kết nối → khách nhận 503 "Chế độ khách tạm không dùng được" (đóng an toàn: không để tiêu token khi không đếm được). Tài khoản không phụ thuộc Redis ở bước này.

Khóa Redis (`<ngày>` dạng `YYYYMMDD` giờ Việt Nam):

```
ashen:guest:min:<phút epoch>:<khóa khách>   TTL 120 giây
ashen:guest:day:<ngày>:<khóa khách>         TTL 48 giờ
ashen:guest:day:<ngày>:total                TTL 48 giờ

Khóa khách: ip:<IPv4 hoặc dải IPv6 /64> hoặc v:<mã trình duyệt 6 hex>
```

Redis đang `allkeys-lru`, 64 MB, không lưu đĩa: khởi động lại Redis thì bộ đếm về 0 (chấp nhận được; trần tổng vẫn giới hạn phần còn lại của ngày). Mỗi khách chỉ tốn vài khóa nhỏ.

## Thành phần code

| File | Tầng | Việc |
| --- | --- | --- |
| `backend/app/api/client_ip.py` | API | `client_key(request) -> str` theo `GUEST_CLIENT_KEY`, `TRUSTED_PROXY_HOPS`, `CLIENT_IP_HEADER`; gom IPv6 `/64` |
| `backend/app/services/guest_quota.py` | service | `consume(key) -> QuotaResult(allowed, reason, retry_after, remaining)`; tính ngày/giây đến 00:00 giờ Việt Nam |
| `backend/app/storage/redis/rate_limit.py` | storage | Script Lua kiểm-và-tăng (file đang trống từ commit đầu) |
| `backend/app/api/routes/chat.py` | API | Gọi `consume` cho khách sau `note_query`, trước `answer_question`; map lý do → 429/503 |
| `backend/app/middleware.py` | API | Log thêm cột `ip`: dev in đầy đủ; `AUTH_MODE=production` che bớt (`113.161.x.x`) vì IP công cộng là dữ liệu cá nhân |
| `backend/app/api/schemas/chat.py` | API | `ChatResponse.guest_remaining` |
| `backend/app/config.py`, `docker-compose.yml`, `.env.example` | cấu hình | 6 biến mới |
| `web/src/api/client.ts`, `api/chat.ts`, `api/types.ts`, `ChatPage.tsx`, `styles/admin.css` | web | 429 khách → thông báo theo lý do; kiểm `guest_remaining`; hiện "Chế độ khách: còn N lượt hỏi hôm nay" dưới cùng khung chat |

Thông báo web:
- `guest_rate_limit`: "Bạn hỏi nhanh quá. Vui lòng chờ một phút rồi thử lại."
- `guest_daily_limit`: "Hôm nay bạn đã dùng hết lượt hỏi của khách. Đăng nhập để hỏi tiếp, hoặc quay lại ngày mai."
- `guest_total_limit`: "Hôm nay khách đã dùng hết lượt chung của máy chủ. Đăng nhập để hỏi tiếp, hoặc quay lại ngày mai."

## Cấu hình

```dotenv
GUEST_CHAT_ENABLED=true
GUEST_PER_MINUTE=3
GUEST_DAILY_LIMIT=10
GUEST_DAILY_TOTAL=100
GUEST_CLIENT_KEY=ip            # ip | visitor (local Windows: visitor)
TRUSTED_PROXY_HOPS=1           # local: Vite; VPS: Caddy
CLIENT_IP_HEADER=              # VPS sau Cloudflare (đã chặn truy cập trực tiếp): CF-Connecting-IP
```

Ước tính chi phí tối đa mỗi ngày của khách ≈ `GUEST_DAILY_TOTAL` × chi phí một câu (tối đa 6 lượt model). Đo chi phí một câu từ `make evaluate-chat` trước khi chọn số cho VPS.

## Lên VPS

Cấu hình và lệnh triển khai: [deploy.md](deploy.md). Caddy ghi lại `X-Forwarded-For` bằng IP khách nên `TRUSTED_PROXY_HOPS=1`; đã kiểm header giả bị bỏ.

- Có tên miền HTTPS thì Google/Discord đăng nhập được từ mọi máy (redirect `https://<tên miền>/api/auth/.../callback`, `AUTH_MODE=production`, `AUTH_COOKIE_SECURE=true`, `AUTH_PUBLIC_ORIGIN=https://<tên miền>`). Khách khi đó chỉ để hỏi thử: hạ `GUEST_DAILY_LIMIT` (ví dụ 3) và `GUEST_DAILY_TOTAL`, hoặc tắt `GUEST_CHAT_ENABLED`.
- Đặt `TRUSTED_PROXY_HOPS` đúng số lớp proxy; sai số lớp thì hoặc mọi khách chung một IP (thiếu lớp), hoặc khách giả được IP (thừa lớp). Kiểm bằng log sau khi triển khai.
- Không publish cổng backend ra ngoài; chỉ reverse proxy mở 80/443.
- Đặt budget limit ở OpenAI Platform.

## Kiểm chứng — 05/12/2026

- Unit: 648 đạt (thêm 20 ở `test_guest_quota.py`: nhận diện khách, ba giới hạn, 00:00 giờ Việt Nam, chặn không tăng đếm, route 429/503 không gọi model, tài khoản không bị đếm). Integration Postgres + Redis: 99 đạt, 1 bỏ qua (cần Qdrant), gồm script Lua thật, TTL và 30 request song song chỉ 5 lọt với giới hạn 5. Web: 32 test, typecheck và build đạt.
- Docker (`GUEST_CLIENT_KEY=visitor`): đặt sẵn bộ đếm ngày của một mã trình duyệt bằng 10 trong Redis, gửi câu hợp lệ qua `localhost`, IP Wi-Fi và IP Radmin → cả ba 429 `guest_daily_limit`, `Retry-After` tới 00:00, `requests=?` (không chạy agent). Log cột `ip` đều là `172.20.0.1`, xác nhận Docker Desktop che IP.
- Browser qua IP Wi-Fi, chế độ khách, bộ đếm đã chạm giới hạn: khung chat hiện "Hôm nay bạn đã dùng hết lượt hỏi của khách…". Bộ đếm thử đã xóa.
- Chưa kiểm bằng câu trả lời thật (dòng "còn N lượt" sau câu trả lời) vì sẽ gọi OpenAI; phần này có unit/web test.
- Không gọi OpenAI.
