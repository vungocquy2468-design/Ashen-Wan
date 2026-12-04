# Video nền màn vào

| File | Nội dung |
| --- | --- |
| `login.webm` | VP9 720p (~900 kbps) + Opus 96 kbps, 153 giây, ~17 MB |
| `login.mp4` | H.264 720p (CRF 27, tối đa 1 Mbps) + AAC 128 kbps, faststart, 153 giây, ~19 MB |

Nguồn: *Dark Souls III – Launch Trailer* (kênh PlayStation, YouTube `cWBwFhUv1-8`), đoạn 00:07–02:40. Người dùng tự tải file gốc (AV1 1080p + AAC) vì video bị giới hạn tuổi, không nhúng được. Nội dung thuộc FromSoftware/Bandai Namco, không phải tài nguyên có giấy phép mở.

Nền cả trang không còn là video: ảnh tĩnh `../images/login-bg.jpg` (1920×1080, ~220 KB) + canvas trong `src/components/LoginBackdrop.tsx` vẽ tàn lửa, đốm lửa li ti, nến và ánh sáng ở bàn tay. Nguồn tranh: hình nền Wallpaper Engine *Fire Keeper's Blessing* (Steam Workshop `1730392576`, đăng bởi ApagaloOtto), bản xem trước tại `https://media.wallpaperengine.space/fallback/live-capture/v1/dark-souls-fire-keepers-blessing.mp4` (gọi là `blessing.mp4`). Tranh là fan art DS3, không phải tài nguyên có giấy phép mở.

Bản gốc có parallax (cả tranh trôi), người dùng chỉ muốn hiệu ứng nên lấy trung vị 31 khung quanh giây 5 để có ảnh đứng yên, xóa đốm lửa đang bay:

```bash
ffmpeg -ss 4.5 -i blessing.mp4 -vf "tmedian=radius=15,select='eq(n\,15)'" -frames:v 1 -update 1 base.png
ffmpeg -i base.png -q:v 2 ../images/login-bg.jpg
```

Trước đó (04/12) từng ghép hiệu ứng vào video `login-bg.webm/mp4` bằng ffmpeg; đã bỏ vì đốm lửa tách bằng mặt nạ màu lóe/tắt đột ngột và video chỉ 30 khung/giây, còn canvas chạy mượt theo màn hình.

`login.en.vtt`: phụ đề tiếng Anh gốc cho lời Fire Keeper (bỏ lời bài hát nền), có trong git. Chép bằng `ffmpeg -i login.mp4 -vn -af "whisper=model=ggml-small.en.bin:language=en:queue=10:destination=login.srt:format=srt" -f null -` (mô hình whisper.cpp tải từ Hugging Face `ggerganov/whisper.cpp`, giữ ở `%LOCALAPPDATA%\whisper-models`), rồi sửa tay chữ và mốc.

Giữ tiếng theo yêu cầu người dùng; mặc định có tiếng, nút loa ở góc video để tắt/bật. Trình duyệt chặn tự phát có tiếng thì trang phát không tiếng tới lần bấm/chạm/gõ phím đầu tiên rồi tự mở tiếng.

Hai file video không đưa vào git (`.gitignore`), chỉ giữ trên máy. Máy khác hoặc sau khi clone: tạo lại theo lệnh dưới; thiếu file thì màn vào tự dùng ảnh Firelink Shrine.

Tạo lại (ffmpeg 9.1, `SRC` là file gốc):

```bash
ffmpeg -ss 7 -i "$SRC" -t 153 -vf scale=-2:720 -c:v libx264 -preset slow -crf 27 -maxrate 1000k -bufsize 2000k \
  -pix_fmt yuv420p -c:a aac -b:a 128k -movflags +faststart login.mp4
ffmpeg -ss 7 -i "$SRC" -t 153 -vf scale=-2:720 -c:v libvpx-vp9 -crf 38 -b:v 900k -deadline good -cpu-used 4 -row-mt 1 \
  -c:a libopus -b:a 96k login.webm
```
