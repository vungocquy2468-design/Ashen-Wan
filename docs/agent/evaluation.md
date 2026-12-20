# Đánh giá chat

Cách đo chất lượng `POST /api/chat` và kết quả còn dùng làm mốc. Báo cáo kiểm tra 90 câu ngày 29/11/2026 (thời nhà cung cấp cũ và planner, đều đã bỏ) đã rút gọn ngày 07/12/2026; bản đầy đủ: `git show 96a7556:docs/chat-evaluation.md`.

Ca C26 yêu cầu nguồn đúng thực thể Coiled Sword đã bổ sung ở v2. Bộ tra cứu mở rộng dùng cùng tiêu chí và yêu cầu URL nguồn. Trước khi sửa tra cứu, cùng tiêu chí này cho kết quả v1 đạt 41/46 và v2 đạt 42/46. Sau khi sửa, local v2 đạt 46/46 câu mở rộng và 40/40 câu cơ bản ở top 5. Điểm chat được đo riêng ở cuối trang.

## Bộ câu hỏi người chơi trên local

[player_cases.json](../../backend/tests/fixtures/player_cases.json) gồm 340 câu tự soạn theo tình huống chơi Dark Souls III, có cả câu tiếng Anh, tên viết tắt, lỗi gõ và cách gọi theo ngoại hình. P041 giữ nguyên câu farm soul người dùng đã đưa. Bộ này tách riêng khỏi 44 ca hồi quy chat. Các câu mô phỏng không cho biết tần suất người chơi thực sự hỏi từng chủ đề.

| Mã | Nhóm theo thứ tự | Số câu |
| --- | --- | ---: |
| P001–P060 | `starter`, `attributes`, `farming` | 60 |
| P061–P120 | `bosses`, `dlc`, `navigation` | 60 |
| P121–P180 | `quests`, `npcs`, `weapons` | 60 |
| P181–P240 | `infusion`, `equipment`, `spells` | 60 |
| P241–P300 | `multiplayer`, `lore`, `comparison` | 60 |
| P301–P310 | `variants` yêu cầu đúng hệ, cấp và bảng chỉ số | 10 |
| P311–P320 | `followup` cần ngữ cảnh từ câu trước | 10 |
| P321–P330 | `clarify` cần hỏi rõ đối tượng hoặc điều kiện | 10 |
| P331–P340 | `insufficient` thiếu dữ liệu hoặc biến thể không tồn tại | 10 |

Sau `make build`, hai lệnh sau chỉ dùng tài nguyên local. Có thể chọn một nhóm bằng `GROUP` hoặc danh sách mã bằng `ONLY`.

```powershell
make check-player
make check-player GROUP=followup
make evaluate-player
make evaluate-player GROUP=farming
make evaluate-player ONLY="P041 P281"
```

- `check-player` kiểm tra trùng mã và câu, cấu trúc kỳ vọng, đối chiếu 320 câu cần trả lời với `rag_chunks.csv`. Mỗi đối tượng phải có ít nhất một đoạn có URL chứa đủ cụm từ trong `source_terms` của nó. 21 câu yêu cầu nhiều đối tượng. Với 37 câu có `contains`, các giá trị phải xuất hiện trong những đoạn khớp và sẽ được kiểm lại trong câu trả lời khi chấm chat.
- `evaluate-player` chạy thêm công cụ `search` với nguyên câu hỏi, dùng PostgreSQL, Qdrant và Qwen local. Chỉ 310 câu độc lập có đáp án phù hợp với phép đo này. 10 câu nối tiếp cần lịch sử và 20 câu hỏi lại hoặc thiếu nguồn cần quyết định của agent.
- `hits_at_5` đếm số câu tìm đủ đối tượng có URL trong 5 kết quả đầu. `evidence_hits_at_5` đòi thêm các cụm từ quy định cho từng đối tượng. `misses` liệt kê mã thiếu đối tượng, `entity_only` liệt kê mã đủ đối tượng nhưng thiếu đoạn khớp. Báo cáo theo nhóm dùng hai cột `passed` và `evidence_hits`.

Kết quả khớp nguồn chỉ là chỉ báo. Ví dụ, P041 dùng đoạn mô tả triệu hồi Drakeblood Knight liên tục. Một phương án farm khác có thể hợp lệ dù trượt tiêu chí này. Tìm thấy đoạn nguồn cũng chưa chứng minh phương án nhanh nhất. Cần kiểm riêng điều kiện áp dụng, căn cứ so sánh và chất lượng tổng hợp. Các câu nâng cấp cần lưu ý rằng `search` mặc định loại bảng nâng cấp, còn agent có thể gọi `get_variant`.

### Mốc đo với VS2 local

**Giai đoạn 3**

Trên cùng 310 câu độc lập, sau giai đoạn 3, số câu đủ đối tượng trong top 5 tăng từ 235 lên 247 (79,7%). Số câu khớp đoạn nguồn tăng từ 154 lên 191 (61,6%). Đối chiếu từng mã cho thấy các câu đã đạt trước đó vẫn đạt ở từng tiêu chí. Còn 63 câu thiếu đối tượng và 56 câu chỉ đúng đối tượng. Đây là bộ đã dùng để tinh chỉnh. Cần đo thêm trên câu hỏi mới và kiểm tra tổng hợp với model thật khi được phép.

| Nhóm | Đủ đối tượng trước → sau | Khớp đoạn nguồn trước → sau |
| --- | ---: | ---: |
| Nhiệm vụ | 18 → 18/20 | 16 → 16/20 |
| Thuộc tính nhân vật | 18 → 20/20 | 11 → 19/20 |
| Farm | 17 → 17/20 | 12 → 14/20 |
| Vũ khí | 11 → 12/20 | 6 → 9/20 |
| So sánh | 9 → 12/20 | 4 → 11/20 |
| Biến thể nâng cấp | 9 → 9/10 | 0 → 0/10 |

P041 nay có cả ghi chú về farm souls và cơ chế triệu hồi liên tục của Drakeblood Knight trong 5 kết quả. Khi gọi riêng `get_variant` với cấp và hệ đã xác định, cả 10 câu P301–P310 và hai vũ khí của P281 đều có nguồn khớp, kể cả `Uchi`, `claymor` và `Lothric Knigt Sword`. Các phép đo bằng công cụ giữ riêng với điểm tìm nguyên câu.

Kiểm thử tích hợp mô phỏng quyết định của model và lấy bằng chứng PostgreSQL thật. P281 hoàn thành trong hai lượt với hai trích dẫn và hai dòng Heavy +10. P041 dùng bốn trích dẫn trong hai lượt. Chưa chạy chat OpenAI thật sau khi sửa prompt.

**Giai đoạn 4**

Giữ nguyên câu và tiêu chí chấm. Trong 119 câu thiếu bằng chứng ở giai đoạn 3, có 79 câu chuyển sang khớp đủ nguồn, gồm 37 câu từng thiếu đối tượng và 42 câu từng thiếu đoạn khớp. Không có mã nào mất điểm đã đạt ở cả hai tiêu chí. Còn 23 câu thiếu đối tượng và 17 câu chỉ đúng đối tượng. Trong số đó, 10 câu P301–P310 cần bảng nâng cấp vốn được tra riêng bằng `get_variant`.

| Nhóm | Đủ đối tượng trước → sau | Khớp đoạn nguồn trước → sau |
| --- | ---: | ---: |
| Cả bộ 310 câu | 247 → 287 | 191 → 270 |
| NPC | 15 → 17/20 | 7 → 16/20 |
| Tìm đường | 14 → 18/20 | 11 → 17/20 |
| Vũ khí | 12 → 17/20 | 9 → 15/20 |
| So sánh | 12 → 18/20 | 11 → 18/20 |
| Farm | 17 → 19/20 | 14 → 19/20 |

Điểm 92,6% đủ đối tượng và 87,1% khớp bằng chứng thuộc bộ đã tinh chỉnh. Xem thêm [bộ F](#giai-đoạn-5) để đánh giá trên câu mới. Các phép đo này không chấm lời giải của model.

## Bộ H dùng để kiểm tra hồi quy

[holdout_cases.json](../../backend/tests/fixtures/holdout_cases.json) chứa 100 câu tự soạn, khóa tại commit `47a42be`. Bộ này có 73 đối tượng chưa từng là mục tiêu của bộ 340 câu. Các câu độc lập về cách hỏi, một số vẫn có chung đối tượng với bộ cũ. Bộ H dùng để kiểm tra độc lập ở giai đoạn 4 và gỡ lỗi ở giai đoạn 5. Đây là mẫu tình huống chơi, chưa đo được tần suất câu hỏi ngoài thực tế.

| Mã | Nhóm | Số câu |
| --- | --- | ---: |
| H001–H040 | Mô tả không nêu tên đối tượng cần tìm | 40 |
| H041–H060 | Biệt danh, tiếng lóng, viết tắt | 20 |
| H061–H075 | Nhiều điều kiện | 15 |
| H076–H090 | Tư vấn, so sánh, chiến thuật | 15 |
| H091–H100 | Hỏi lại hoặc thiếu dữ liệu | 10 |

```powershell
make check-holdout
make evaluate-holdout
```

Kiểm tra cấu trúc cả 100 câu và đối chiếu nguồn của 90 câu. Tìm kiếm dùng nguyên văn câu hỏi với cùng giới hạn 5 đoạn như bộ cũ. H091–H095 cần hỏi lại, H096–H100 thiếu dữ liệu và không thuộc mẫu số của phép đo. Chưa chạy OpenAI để đánh giá hành vi chat.

### Kết quả độc lập trên VS2 local

| Nhóm | Đủ đối tượng trước → sau | Khớp đoạn nguồn trước → sau |
| --- | ---: | ---: |
| Mô tả không nêu tên | 19 → 19/40 | 18 → 16/40 |
| Biệt danh và viết tắt | 6 → 14/20 | 6 → 11/20 |
| Nhiều điều kiện | 14 → 15/15 | 13 → 15/15 |
| Tư vấn và so sánh | 13 → 13/15 | 12 → 12/15 |
| Tổng | 52 → 61/90 | 49 → 54/90 |

Chín câu mới khớp bằng chứng. Bốn câu từng khớp bị mất đoạn nguồn, gồm H024 (giấu vũ khí), H039 và H040 (công dụng chìa khóa), H042 (phản ứng của Fire Keeper). H024 cũng mất đối tượng đích. Điểm khớp đoạn nguồn tăng từ 54,4% lên 60,0%, thấp hơn mức 87,1% trên bộ đã tinh chỉnh. Nhóm mô tả không nêu tên giảm hai câu, cần ưu tiên kiểm tra độ liên quan của các đoạn được thay thế. Đây là mốc trước giai đoạn 5.

## Giai đoạn 5

Đã dùng bộ H để gỡ lỗi nên kết quả trên H là hồi quy. [Bộ F gồm 50 câu](../../backend/tests/fixtures/pilot_cases.json) được khóa trước khi chỉnh tìm kiếm ở `ecc0f97`. Các câu có thể dùng lại đối tượng ở P và H. Điểm bên dưới chỉ đo 5 kết quả đầu khi gửi nguyên câu hỏi vào `search`. Đủ đối tượng yêu cầu tìm thấy tất cả các bên cần so sánh. Khớp đoạn nguồn còn yêu cầu văn bản đúng tiêu chí của từng bên.

| Bộ | Đủ đối tượng trước → sau | Khớp đoạn nguồn trước → sau |
| --- | ---: | ---: |
| P001–P310 | 287 → 288/310 | 270 → 271/310 |
| H001–H090 | 61 → 82/90 | 54 → 78/90 |
| Riêng H001–H040 mô tả | 19 → 40/40 | 16 → 40/40 |
| F001–F045 | 38 → 41/45 | 34 → 37/45 |
| Riêng F011–F020 mô tả | 5 → 8/10 | 5 → 8/10 |

Trên 310 câu P, giữ toàn bộ kết quả từng đạt ở cả hai tiêu chí, thêm một câu khớp nguồn là P221. Trong bộ F, số câu khớp nguồn gồm 9/10 câu thường, 8/10 mô tả, 4/5 biệt danh, 7/10 so sánh và 9/10 nhiệm vụ hoặc chiến thuật. Còn thiếu đối tượng ở F019, F020, F023, F033 và thiếu đoạn khớp ở F002, F027, F031, F043. F046–F048 cần hỏi lại, F049–F050 cần báo thiếu dữ liệu. Kết quả chat trên cả 50 câu được tách riêng bên dưới.

```powershell
make check-player PLAYER_CASES=pilot_cases.json
make evaluate-player PLAYER_CASES=pilot_cases.json
```

Mô phỏng model với PostgreSQL thật và tắt nhánh vector trong kiểm thử tích hợp, hai lượt đủ để so sánh nhẫn hồi HP và FP khi chí mạng với hai trích dẫn hợp lệ. Các bộ hồi quy khác của `search` đạt 10/10 gameplay, 24/40 cơ bản và 40/46 mở rộng. Pipeline của `/api/search` đạt 40/40 và 46/46.

### Chat thật trên 50 câu

Chạy tuần tự F001–F050 trên local ở `b36455e` bằng `evaluate_chat.run_case` và `check_case`, GPT-6 Luna mức low, tắt cache câu trả lời và judge. Dùng số liệu `usage` của từng phản hồi để tính cả lần bắt đầu lại. Không sửa các câu, tiêu chí hoặc hành vi agent trong khi đo.

| Nhóm | Đạt | Lượt model | HTTP | USD |
| --- | ---: | ---: | ---: | ---: |
| Câu thường | 7/10 | 32 | 32 | 0,007672 |
| Mô tả | 10/10 | 23 | 23 | 0,009974 |
| Biệt danh | 5/5 | 12 | 12 | 0,004113 |
| So sánh | 6/10 | 33 | 33 | 0,008828 |
| Nhiệm vụ và chiến thuật | 9/10 | 20 | 20 | 0,011796 |
| Hỏi lại hoặc thiếu dữ liệu | 5/5 | 8 | 8 | 0,001890 |
| **Tổng** | **42/50** | **128** | **128** | **0,044273** |

Đạt 37/45 câu có đáp án, cả 3 câu cần hỏi lại và 2 câu cần báo thiếu dữ liệu. Có 59 lần chạy cho 50 câu, không lần nào vượt 3 lượt. Chín câu bắt đầu lại đúng một lần, gồm F022 dùng 2 + 2 lượt, F049 và F050 dùng 1 + 1 lượt, sáu câu còn lại dùng 3 + 3 lượt. Trung bình 2,56 lượt mỗi câu. Đếm riêng 128 lần gửi HTTP, không lỗi API, không có HTTP phát sinh do retry. Tổng 81 lần thực thi công cụ. Thời gian trung vị 6,40 giây mỗi câu, phân vị 95 là 14,04 giây, loại thời gian nghỉ giữa các câu.

- F006, F007, F010 và F028 dùng `miracles` hoặc `sorceries` thay cho `spells`. F032 và F034 dùng `consumables` thay cho `items`. Cả hai lần chạy đều lặp bộ lọc sai ở sáu câu này.
- F033 đúng hai mức 20% khi đối chiếu VS2 nhưng một trích dẫn bị loại do không khớp nguyên văn, thiếu nguồn cho Estus Ring. F043 có căn cứ về điều kiện triệu hồi từ trang Sirris, trong khi tiêu chí chỉ nhận trang Abyss Watchers. Giữ điểm chấm ban đầu.
- Cả 56 đoạn nguồn giữ lại đều khớp VS2 về văn bản, tên, bảng và URL. Có 55 đoạn kèm bản dịch. F014 thiếu bản dịch dù đạt tiêu chí nguồn.

Theo [giá GPT-6 Luna Standard](https://developers.openai.com/api/docs/models/gpt-6-luna) và [cách tính cache](https://developers.openai.com/api/docs/guides/prompt-caching), trong 741.663 token đầu vào có 19.024 token thông thường, 512.249 đọc cache và 210.390 ghi cache 30 phút. Cộng 21.898 token đầu ra. Đơn giá tương ứng là 0,10, 0,01, 0,125 và 0,50 USD mỗi triệu token. Tổng tính từ usage là **0,04427264 USD**, gồm 0,003644705 USD cho các lần chạy lại. Bình quân 0,00088545 USD mỗi câu. Chưa đối soát hóa đơn, thuế hoặc ưu đãi tài khoản.

Trước khi chạy, dự toán 0,10–0,15 USD dựa trên khoảng 718 nghìn token đầu vào và 1.000–3.000 token đầu ra mỗi câu, chưa tính lợi ích đọc cache. Mức dự trù là 0,30 USD. Lần chạy thật có ít token đầu ra hơn và được giảm giá cho phần đọc cache.

Bộ chấm tự động xét hành vi, đối tượng và đoạn nguồn, không đánh giá đầy đủ mọi phát biểu hay chất lượng bản dịch. Giữ nguyên bộ F để kiểm tra hồi quy. Mỗi lần chạy lại bằng model thật đều cần được phép và sẽ có chi phí mới.

## Giai đoạn 6

Phát lại 64 lời gọi tra cứu ở lần chạy đầu của F001–F045 theo nhật ký giai đoạn 5, dùng PostgreSQL và Qdrant local với khóa OpenAI tắt. Mỗi câu có vùng lưu bằng chứng mới. Dừng trước `final_answer`, đối chiếu tất cả đối tượng và điều kiện `source_terms` với các đoạn công cụ trả về. Đây là phép kiểm tra công cụ với các tham số cũ. Nó khác phép tìm nguyên câu trong top 5 và khác điểm chat thật 42/50.

| Phép đo | Trước | Sau |
| --- | ---: | ---: |
| Đủ nguồn từ các lệnh tra cứu đã ghi | 38/45 | 44/45 |
| Nguyên câu, đúng đối tượng trong top 5 | 41/45 | 41/45 |
| Nguyên câu, đủ đoạn khớp trong top 5 | 37/45 | 37/45 |

Bản trước gửi cho model 39 tên bảng từ `entities`. Mười bảng phụ không có đoạn trong `chunks`. Danh mục mới có 29 bảng có nội dung. Khi phát lại lệnh cũ, F006, F007, F010, F028, F032 và F034 đã có đúng đoạn cần tìm sau khi chuyển bảng và nhóm mục. F043 vẫn thiếu trang Abyss Watchers theo tiêu chí cố định. Kiểm thử riêng xác nhận đoạn của Sirris có cả địa điểm gặp và điều kiện triệu hồi. Giữ nguyên tiêu chí của bộ F.

Kiểm thử tích hợp dùng nguồn PostgreSQL thật và nội dung dịch mẫu cho F014. Mô phỏng F033 ghép được hai trích dẫn và hai bản dịch tương ứng trong hai lượt. Các bộ tìm kiếm khác của agent đạt 10/10, 24/40 và 40/46. Pipeline `/api/search` đạt 40/40 và 46/46.

### So sánh hai lần chạy model thật

Giai đoạn 6 dùng `2fa32af`, đối chiếu với `b36455e` của giai đoạn 5. Giữ nguyên F001–F050, chạy tuần tự trên local với GPT-6 Luna mức low, không dùng cache câu trả lời hoặc model chấm điểm phụ. Chấm lại cả hai bộ phản hồi bằng cùng hàm `check_case`. Bộ F đã được dùng để phân tích lỗi nên kết quả này đo hồi quy, chưa đo khả năng trả lời câu mới.

| Nhóm | Đạt trước | Đạt lần này | Lượt trước → sau | USD lần này |
| --- | ---: | ---: | ---: | ---: |
| Câu thường | 7/10 | 10/10 | 32 → 20 | 0,006497275 |
| Mô tả | 10/10 | 10/10 | 23 → 20 | 0,012450825 |
| Biệt danh | 5/5 | 5/5 | 12 → 10 | 0,003294230 |
| So sánh | 6/10 | 9/10 | 33 → 20 | 0,006263615 |
| Nhiệm vụ và chiến thuật | 9/10 | 9/10 | 20 → 22 | 0,015122250 |
| Hỏi lại hoặc thiếu dữ liệu | 5/5 | 5/5 | 8 → 7 | 0,001318100 |
| **Tổng** | **42/50** | **48/50** | **128 → 99** | **0,044946295** |

Đạt 43/45 câu có đáp án và 5/5 câu cần hỏi lại hoặc báo thiếu dữ liệu. Sáu câu gặp lỗi bộ lọc trước đây (F006, F007, F010, F028, F032, F034) và F033 đã đạt. F035 chuyển sang chưa đạt vì thiếu trích dẫn hợp lệ cho Lloyd’s Shield Ring dù số liệu khớp VS2. F043 vẫn trượt do chỉ chấp nhận trang Abyss Watchers trong khi hai nguồn Sirris có thông tin cần thiết.

Có 62/62 đoạn được giữ lại khớp văn bản, tên, bảng và URL trong VS2, tất cả có trường bản dịch không rỗng, gồm F014. Bốn câu F016, F035, F037, F042 bị bỏ một trích dẫn mỗi câu, so với chỉ F033 lần trước. F038 có hai nguồn nhưng chỉ đánh dấu một nguồn trong câu trả lời. F007, F016 và F042 còn chi tiết phụ thiếu nguồn trực tiếp. Điểm tự động chưa phản ánh hết những vấn đề này.

Có 53 lần chạy, không lần nào dùng quá 2 lượt trong giới hạn 3. Số câu bắt đầu lại giảm từ 9 xuống 3, gồm F040 dùng 2 + 2 lượt, F049 và F050 mỗi câu 1 + 1 lượt. Ghi nhận 99 lượt model, 99 lần gửi HTTP, 0 lỗi API và 57 lần thực thi công cụ. Trung bình 1,98 lượt mỗi câu. Trung vị giảm từ 6,40 xuống 3,62 giây và phân vị 95 từ 14,04 xuống 7,22 giây. Mỗi phiên bản được đo một lần.

| Token theo usage | Giai đoạn 5 | Giai đoạn 6 | Chi phí giai đoạn 6 (USD) |
| --- | ---: | ---: | ---: |
| Đầu vào thông thường | 19.024 | 14.949 | 0,001494900 |
| Đọc cache | 512.249 | 378.427 | 0,003784270 |
| Ghi cache 30 phút | 210.390 | 242.789 | 0,030348625 |
| Đầu ra | 21.898 | 18.637 | 0,009318500 |
| Tổng | 763.561 | 654.802 | 0,044946295 |

Theo [giá GPT-6 Luna Standard](https://developers.openai.com/api/docs/models/gpt-6-luna) và [quy tắc cache](https://developers.openai.com/api/docs/guides/prompt-caching), tổng tăng 0,000673655 USD (1,52%) vì lượng ghi cache tăng. Mức 0,044946295 USD đã cộng 0,003152825 USD của các lần bắt đầu lại. Bình quân 0,000898926 USD/câu, chưa đối soát hóa đơn hoặc ưu đãi tài khoản.

## Giai đoạn 7

### Bộ G gồm 200 câu mới

Khóa [G001–G200](../../backend/tests/fixtures/challenge_cases.json) tại `6b7b4bc` trước khi sửa trích dẫn. Các câu mô phỏng cách người chơi hỏi bằng tiếng Việt, có thể dùng lại đối tượng từ các bộ cũ. Đối chiếu 650 truy vấn trước đó không có câu trùng sau chuẩn hóa chữ và dấu câu. Phép kiểm này không loại trừ mọi ý tương tự. Kiểm thử giữ cố định nội dung bộ G bằng SHA-256.

Đã kiểm 190 câu có đáp án với CSV VS2. Mỗi mục tiêu cần đoạn có URL và đủ cụm từ yêu cầu. Có 55 câu kiểm thêm giá trị trong đáp án. Cả 20 câu so sánh đều yêu cầu nguồn từng bên. Đo tìm kiếm trực tiếp trên 175 câu độc lập, để riêng 15 câu nối tiếp có lịch sử, 5 câu mơ hồ và 5 câu ngoài phạm vi dữ liệu.

| Nhóm | Câu | Đủ đối tượng trong top 5 | Đủ đoạn nguồn trong top 5 |
| --- | ---: | ---: | ---: |
| Cơ bản | 20 | 19 | 19 |
| Mô tả không tên | 25 | 15 | 14 |
| Tiếng lóng, viết tắt, gõ sai | 20 | 15 | 15 |
| Build | 20 | 19 | 18 |
| So sánh | 20 | 15 | 13 |
| Chiến thuật boss | 20 | 20 | 11 |
| Nhiệm vụ NPC nhiều điều kiện | 20 | 18 | 17 |
| Farm và tài nguyên | 15 | 10 | 8 |
| Lore | 15 | 12 | 10 |
| **Tổng** | **175** | **143** | **125** |

Đây là mốc đầu của `search` khi tìm nguyên câu. Agent còn có thể chọn công cụ khác hoặc tách truy vấn. Chưa đo chất lượng trả lời trên bộ G với model thật. Các bộ hồi quy của `search` đạt 10/10 gameplay, 24/40 cơ bản và 40/46 mở rộng. Pipeline `/api/search` đạt 40/40 và 46/46.

```sh
make check-player PLAYER_CASES=challenge_cases.json
make evaluate-player PLAYER_CASES=challenge_cases.json
make check-player PLAYER_CASES=pilot_cases.json
```

### Chấm lại bộ F tại local

Giữ `pass` và `fail` gốc. `pass_with_alternatives` tính thêm các ca trong `equivalent_only`. [Danh sách duyệt riêng](../../backend/tests/fixtures/pilot_cases.alternatives.json) yêu cầu khớp tên, bảng, URL, đủ cụm từ trong cùng đoạn có ký hiệu dẫn và từ khóa trong đáp án. Với F043, đoạn về Sirris phải nói cả việc gặp lại ở Firelink Shrine và khả năng triệu hồi cho trận Abyss Watchers. Từ chối, thiếu giá trị bắt buộc hoặc thiếu bên còn lại vẫn trượt.

| Phản hồi đã lưu | Điểm gốc | Tính nguồn tương đương | Ca được tính thêm |
| --- | ---: | ---: | --- |
| Giai đoạn 5 | 42/50 | 43/50 | F043 |
| Giai đoạn 6 | 48/50 | 49/50 | F043 |

Chấm lại phản hồi cũ chỉ thay cách đánh giá. Không suy ra điểm chat giai đoạn 7. Khi kiểm phần chữ với các nguồn hiển thị của giai đoạn 6, F007 thiếu căn cứ cho 30 INT và 45 FP, F016 cho +2 và 40%, F035 cho 20% và F042 cho −27%. F038 có một nguồn chưa đánh dấu. F037 từng bị loại một trích dẫn nhưng phép kiểm số không báo thiếu. Bản dịch F014 bị thiếu ở giai đoạn 5.

Với PostgreSQL local và model mô phỏng, F035 dùng hai lượt, hai nguồn và hai bản dịch riêng. Thay trích dẫn nhẫn thứ hai bằng đoạn của nhẫn thứ nhất khiến kiểm tra thất bại. Dấu dẫn bị mất hoặc thiếu nguồn một bên so sánh đã khai báo áp dụng giới hạn bắt đầu lại sẵn có. Phần chữ trước mỗi cụm dấu dẫn được đối chiếu số với các nguồn tương ứng. Phần cuối sau dấu dẫn cuối được đối chiếu với toàn bộ nguồn đã dẫn. Cảnh báo không tự chứng minh sai, vì có thể có phép tính hoặc khác cách viết đơn vị. Kiểm tra bản dịch phát hiện thiếu nội dung hay sao chép nguyên văn, chưa đánh giá đầy đủ ý nghĩa.

Chạy từ `backend` với tệp NDJSON cục bộ có đủ các trường `id`, `query`, `response` cho mỗi ca. Báo cáo rút gọn chỉ có 300 ký tự đầu không đủ để chấm lại. Lệnh sau không gọi OpenAI.

```sh
python -m scripts.rescore_chat --cases tests/fixtures/pilot_cases.json --responses results.ndjson
```

## Cách chạy chat trả phí

Chỉ chạy khi đã được phép dùng OpenAI. Mặc định giữ bộ 44 câu. Để chấm câu người chơi, chọn `CHAT_CASES=player_cases.json` và giới hạn bằng `ONLY="P041 P311"` khi gọi `make evaluate-chat`. Bỏ `ONLY` sẽ chạy cả bộ đã chọn. Lịch sử `history` được truyền trực tiếp vào service, không gọi model để tạo hội thoại trước.

```powershell
make evaluate-chat
```

- Bộ câu: [chat_cases.json](../../backend/tests/fixtures/chat_cases.json), 44 ca. Mỗi ca khai báo kết quả mong đợi (`answer`, `clarify` hoặc `insufficient`) và tùy chọn `entities`/`contains` (nguồn và chữ/số phải có), `expect_all_entities`, `expect_stats`.
- Chạy vài ca: `make evaluate-chat ONLY="C26 C33"`. Chấm độ trung thực bằng OpenAI: thêm `JUDGE=1` (+1 request mỗi câu đã trả lời, chỉ chạy offline).
- Mỗi câu thường dùng 2–3 lượt model, tối đa 6 khi bắt đầu lại. Cả bộ dự kiến khoảng 90–130 lượt, chưa tính judge. Retry HTTP có thể làm số request khác số lượt. Báo chi phí trước khi chạy, tránh lúc người dùng đang thử tay. Bộ luôn bỏ qua cache.
- Báo cáo ghi kết quả từng ca, `steps`, số request và `agent_requests.by_rounds`. Lỗi OpenAI (429/5xx) được báo riêng; evaluator không tự retry hoặc chạy lại ca.
- `make evaluate` (miễn phí) đo pipeline `/api/search`, không đo chat; `SEARCH_TOOL=1` đo riêng công cụ `search` của agent.

## Kiểm tra tìm kiếm gameplay

Chạy `make evaluate SEARCH_TOOL=1 RETRIEVAL_CASES=agent_search_queries.json` trên local. Bộ này đo đối tượng mục tiêu có URL nguồn trong 5 kết quả đầu với truy vấn cố định. Kết quả tăng từ 6/10 lên 10/10. Với `increase item discovery`, Symbol of Avarice đứng thứ tư sau khi ưu tiên các nguồn khác nhau cho hiệu ứng khớp đủ từ. Bộ nhỏ này có bốn cách hỏi về farm souls và một số câu có nhiều đáp án phù hợp. Điểm chỉ đo khả năng tìm đúng đối tượng trong bộ thử.

Kiểm thử tích hợp dùng PostgreSQL thật và mô phỏng lời gọi model để kiểm đường đi của trích dẫn từ nhiều nguồn. Khi đánh giá chat thật, kiểm tra thêm việc chọn đúng công cụ, nêu điều kiện áp dụng và không suy ra souls/phút từ souls/lần hạ địch. Chưa đo lại chất lượng hoặc số lượt của OpenAI thật cho giai đoạn này.

## Phân loại câu sai

1. Log có citation bị bỏ hoặc `unverified=true` → lỗi trích dẫn: agent không chép đúng nguyên văn. Sửa mô tả `quote` hoặc prompt.
2. Không có → xem `steps` và dữ liệu PostgreSQL. Dữ liệu có mà agent tra sai → sửa mô tả/hành vi công cụ hoặc `prompts/agent.md` (không thêm router hay regex). Dữ liệu không có → từ chối là đúng.
3. Thêm câu vào `chat_cases.json`, đo trước và sau khi sửa, ghi số vào [roadmap.md](../roadmap.md)/[decisions.md](../decisions.md). Không kết luận giảm lượt từ một lần chạy model.

Ví dụ 07/12/2026: "Pontiff Sulyvahn rơi ra bao nhiêu souls" trả "Cần làm rõ câu hỏi" dù `bosses_stats` có số souls → loại 2: `get_entity` không chọn section trả 5 chunk của `bosses`, không có dòng chỉ số. Sửa ở `find_entity_chunks` ([decisions.md](../decisions.md#chat-agentic-rag-một-agent)).

## Mốc hiện có

| Ngày | Phạm vi | Kết quả |
| --- | --- | --- |
| 04/12/2026 | Chuyển sang OpenAI, model giả lập (0 HTTP thật) | [openai-migration-evaluation.json](../openai-migration-evaluation.json) |
| 04/12/2026 | Bắt đầu lại một lần khi thiếu bằng chứng, model giả lập | [chat-restart-evaluation.json](../chat-restart-evaluation.json) |
| 05/12/2026 | SDK `openai`, 12 ca runtime, model giả lập | [openai-sdk-evaluation.json](../openai-sdk-evaluation.json) |
| 07/12/2026 | Một câu Pontiff qua web, OpenAI thật | 28.000 souls ở NG, 3 request, 1 lần chạy |
| 17/12/2026 | Local v2, GPT-6 Luna, 44 câu không dùng judge | 36 đạt, 8 trượt, 0 lỗi API. Tổng 99 lượt model, trung bình 2,25 và tối đa 5 lượt/câu |

### Tám ca cần xem lại

| Ca | Kết quả ghi nhận |
| --- | --- |
| C03, C58, C60 | Trích Estus Flask nhưng thiếu nguồn trực tiếp từ Estus Shard hoặc Undead Bone Shard. |
| C07, N01 | Bộ chấm ghi nhận yêu cầu làm rõ cho câu cần từ chối vì thiếu dữ liệu. |
| C23 | Có câu trả lời cho Claymore Heavy +100, trong khi bộ kiểm tra yêu cầu từ chối. |
| C04 | Yêu cầu làm rõ câu hỏi về chiếc nhẫn liên quan đến Artorias và poise. |
| A05 | Thiếu bảng chỉ số khi so sánh hai nhẫn. |

Đây là số đo trước khi bổ sung bốn dòng sát thương, sửa mô tả công cụ và prompt, cho phép truyền nguyên cấp +100 và sửa bộ chấm. Khi service đã hết lượt, thông báo cố định thiếu nguồn cũng bật `needs_clarification`. Bộ chấm mới nhận diện thông báo đó, tách lỗi trích dẫn và vẫn kiểm tra câu hỏi làm rõ. Giữ nguyên điểm cũ vì chưa chạy lại model sau khi sửa.
