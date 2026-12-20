# Asset giao diện Dark Souls III đã lấy từ suu-tap

Tám file dưới đây là bản sao nguyên file, dùng trực tiếp trong frontend. Không phụ thuộc đường dẫn suu-tap khi chạy.

| File trong thư mục này | Nguồn trong dự án | SHA-256 |
| --- | --- | --- |
| `panel-frame.svg` | `suu-tap/dark-souls-iii-ui/recreated/assets/panel-frame.svg` | `3ca06615ed25cfb19435c6cdbf36ca9795257e0f9d4813f524f01f9542765779` |
| `button-idle.svg` | `suu-tap/dark-souls-iii-ui/recreated/assets/button-idle.svg` | `62592ca26397b8b61ee0888bd23bfeda03f6f83c65f0d0818a290f7564d4feef` |
| `button-selected.svg` | `suu-tap/dark-souls-iii-ui/recreated/assets/button-selected.svg` | `0f44a9f80f5a74f7a8d2a6ceb7c6b4cd9c0a93b32e8ab37755882d0d752d2d20` |
| `selection-strip.svg` | `suu-tap/dark-souls-iii-ui/recreated/assets/selection-strip.svg` | `7d492ec6b50302256907df9f446878e2b1500aba8fa66d499b6768005c19fed4` |
| `separator.svg` | `suu-tap/dark-souls-iii-ui/recreated/assets/separator.svg` | `5f25f42302fbbf2c2e65b8b8f38eab787ee1aa4af09d22d2e60fe3fe64126b7e` |
| `keycap.svg` | `suu-tap/dark-souls-iii-ui/recreated/assets/keycap.svg` | `8dd55082f7d5e591b5b1b729c72e31d0f3a1845b5322305bd4903a7e2f1a605c` |
| `white-sign-soapstone.png` | `suu-tap/dark-souls-iii-icons/00_items/MENU_Knowledge_00001 - White Sign Soapstone.png` | `1c56602503c089552f7f484ccbb956ad7df59aea1a9735940785380b68f8e137` |
| `great-swamp-pyromancy-tome.png` | `suu-tap/dark-souls-iii-icons/00_items/MENU_Knowledge_00164 - Great Swamp Pyromancy Tome.png` | `2b3e83447c4ad64c4b168daa2fbf97738da23e8f11d0141af24ff85ed2c59354` |

Hai PNG là icon vật phẩm game trong bộ sưu tầm do JoshSEdwards chia sẻ; ảnh game thuộc FromSoftware/Bandai Namco. Nguồn bộ icon: https://www.reddit.com/r/darksouls3/comments/1ucuys6/highres_ds3_item_icon_archive/ .

Sáu SVG thuộc bộ tự tái tạo theo ảnh tham khảo trong suu-tap/dark-souls-iii-ui/recreated/, không phải texture được trích xuất từ game. Không thay đổi nội dung SVG khi sao chép.

PNG Darksign đã có riêng tại web/public/darksign.png và ảnh nền Firelink Shrine tại web/public/images/firelink-shrine.jpg (bản nén JPG từ 30/11/2026). Font Noto Serif cùng OFL nằm trong web/public/fonts/.

Xem docs/architecture/frontend.md để biết file nào dùng asset nào, cách chạy và kết quả kiểm tra Taste Skill.

## Bổ sung 29/11/2026: icon thu nhỏ, hoa văn, font tiêu đề

`icons/` có 15 PNG 128×128, thu nhỏ từ ảnh 512×512 trong `suu-tap/dark-souls-iii-icons/` (cùng nguồn JoshSEdwards, thuộc FromSoftware/Bandai Namco). Bảng tên → file gốc nằm trong `web/src/ui/icons.ts` và script thu nhỏ dùng System.Drawing, nội suy bicubic.

| File | Nguồn |
| --- | --- |
| `icons/ashen-estus-flask.png` | `00_items/MENU_Knowledge_00010 - Ashen Estus Flask.png` |
| `icons/claymore.png` | `01_weapons/MENU_Knowledge_01047 - Claymore.png` |
| `icons/coiled-sword.png` | `00_items/MENU_Knowledge_00177 - Coiled Sword.png` |
| `icons/ember.png` | `00_items/MENU_Knowledge_00088 - Ember.png` |
| `icons/estus-flask.png` | `00_items/MENU_Knowledge_00006 - Estus Flask.png` |
| `icons/estus-shard.png` | `00_items/MENU_Knowledge_00195 - Estus Shard.png` |
| `icons/eyes-of-a-fire-keeper.png` | `00_items/MENU_Knowledge_00184 - Eyes of a Fire Keeper.png` |
| `icons/fire-keeper-soul.png` | `00_items/MENU_Knowledge_00049 - Fire Keeper Soul.png` |
| `icons/fireball.png` | `04_spells/MENU_Knowledge_04021 - Fireball.png` |
| `icons/heal.png` | `04_spells/MENU_Knowledge_04034 - Heal.png` |
| `icons/homeward-bone.png` | `00_items/MENU_Knowledge_00041 - Homeward Bone.png` |
| `icons/lothric-knight-helm.png` | `03_armor/MENU_Knowledge_03152 - Lothric Knight Helm.png` |
| `icons/lothric-knight-shield.png` | `02_shields/MENU_Knowledge_02017 - Lothric Knight Shield.png` |
| `icons/ring-of-favor.png` | `05_rings/MENU_Knowledge_05010 - Ring of Favor.png` |
| `icons/soul-arrow.png` | `04_spells/MENU_Knowledge_04000 - Soul Arrow.png` |

`ornament-corner.svg` và `item-banner.svg` sao chép nguyên từ `suu-tap/dark-souls-iii-ui/recreated/assets/` (SVG tự tái tạo, không phải texture game).

Font OptimusPrinceps từng được thêm cho logo nhưng đã gỡ (29/11/2026): logo và tiêu đề câu trả lời dùng chung Noto Serif với phần còn lại của giao diện.

## Ảnh phím Enter/Esc (29/11/2026)

| File | Nguồn | SHA-256 |
| --- | --- | --- |
| `keys/key-enter.png` | `D:\Workspace\NLP\IndexBeast\item\hi_01_common-tpf-dcx_split\KG_Key_Enter.png` | `fc03fd932bb699231d3d343c4fd57c2f929cb86cba69cb16ad1172d8fd172b67` |
| `keys/key-esc.png` | `D:\Workspace\NLP\IndexBeast\item\hi_01_common-tpf-dcx_split\KG_Key_Esc.png` | `40492504277e6094a9e438b91f8af7d9542f0eb75a289ce21b743e83af427800` |

Sao chép nguyên file (100×66) theo yêu cầu người dùng; texture menu `hi/01_common` của game FromSoftware. Chưa xác nhận là từ Dark Souls III hay Elden Ring (thư mục cha có kho ảnh Elden Ring). Dùng cho nút gửi (Enter) và nút dừng chờ (Esc) trong `MessageInput.tsx`.

## Cắt lại icon (29/11/2026)

Mọi PNG trong `icons/` được tạo lại từ ảnh 512px gốc trong `suu-tap/`: cắt theo khung bao phần hình thật (alpha > 40), đặt vào ô vuông lề 6%, thu về 128px. Phần hình giờ chiếm ~89% ô ở mọi icon (trước đó 61–80%), nên các icon cùng cỡ ô hiện to bằng nhau. Thêm `icons/white-sign-soapstone.png` và `icons/great-swamp-pyromancy-tome.png` (bản cắt) cho menu; hai bản 512px cũ ở thư mục này không còn được dùng.

`icons/boss-soul.png` (29/11/2026): cắt từ `suu-tap/dark-souls-iii-icons/00_items/MENU_Knowledge_00089 - Soul of Champion Gundyr.png` theo cùng cách trên; dùng cho ô Boss và nguồn thuộc bảng boss/enemies.

`icons/young-white-branch.png` (29/11/2026): cắt từ `suu-tap/dark-souls-iii-icons/00_items/MENU_Knowledge_00101 - Young White Branch.png`; icon cho từng dòng lịch sử "Trong phiên này".

## Khung ô nhập kiểu băng nhặt vật phẩm DS3 (30/11/2026)

Người dùng muốn ô "Hỏi ASHEN WAN" giống khung nhặt vật phẩm DS3 ("Blue Sentinels") và không cho dùng tài nguyên Elden Ring. Không tìm thấy texture DS3 công khai trên mạng: Spriters Resource chặn truy cập tự động, các trang PNG chỉ có icon; texture thật nằm trong `menu/01_common.tpf.dcx` của game (cần UXM + WitchyBND giải nén).

Vì vậy khung được tự vẽ theo ảnh người dùng gửi (không phải texture game):

| File | Vai trò |
| --- | --- |
| `frame-band.svg` (1000×120, `preserveAspectRatio="none"`) | Băng tối #1a1a19 có hạt (feTurbulence), hai mép mờ nhanh trong ~4.5% bề rộng. |
| `frame-ornament.svg` (44×14) | Hoa văn giữa vạch: hai nét mảnh vồng lên gặp nhau ở giữa, cặp lọn xoắn chúc vào trong băng. |
| `frame-notch.svg` (12×14) | Cặp hạt sáng trên vạch, đặt ở 23% và 77% chiều dài vạch. |

Vạch bạc 2px (kèm 1px bóng tối bên dưới) vẽ bằng CSS gradient trong `.composer`, chạy từ 3% đến 97% bề rộng, đầu vạch gần như cắt gọn. Bản vẽ lại lần 2 (30/11/2026) theo ảnh chụp có cả băng "Đồng ý".

Lưu ý: thư mục `D:\Workspace\NLP\IndexBeast\item\hi_01_common-tpf-dcx_split\` là texture **Elden Ring** (có `MENU_BR_40051_A_Margit.png`, `MENU_BR_40056_A_Malenia.png`, `MENU_Title_EldenRing_01.png`). Bản thử dùng texture Elden Ring cho khung này đã bị gỡ.

## Khung menu DS3 cho khung câu trả lời và hộp Về dự án (30/11/2026)

Người dùng gửi ảnh màn hình cài đặt phím của DS3 và yêu cầu áp dụng khung này. Khung khớp với `suu-tap/dark-souls-iii-ui/community-reference/character-creator-background.png` (960×1037, SHA-256 `e39dc462e916c7463d7012f4915c1d16387f4ffab4e504c7a1b25026676fda2c`), tải ngày 28/11/2026 từ [nick-cothran/ds3AutoSliders](https://github.com/nick-cothran/ds3AutoSliders/blob/master/assets/images/ui/background.png). Đây là ảnh của công cụ cộng đồng; chưa xác minh là trích xuất từ game. Không phải tài nguyên Elden Ring.

Cắt 4 góc 320×320 (khung chỉ hiện gần góc, mờ hết sau ~300px theo mỗi cạnh). Nền đặc (13,13,15) được chuyển thành trong suốt: alpha theo kênh màu sáng nhất vượt nền (đỉnh 97), màu được khử trộn nền. Cắt bằng System.Drawing, không đổi hình nét.

| File | Vùng cắt trong ảnh gốc | SHA-256 |
| --- | --- | --- |
| `menu-frame/corner-tl.png` | x 0–319, y 0–319 | `ac26c4de976fd3a240e3dae4a25f2cd175d513d48bf5d485f86f7b7a0a3a89cf` |
| `menu-frame/corner-tr.png` | x 640–959, y 0–319 | `25502ba75f84a3b37c6765149277fe506f83ee7c5dcdbb8824953b77a621d837` |
| `menu-frame/corner-bl.png` | x 0–319, y 717–1036 | `c86564dd34619f085485cfc93bcb462327560d82abe3bb70825a2e05f3abbadd` |
| `menu-frame/corner-br.png` | x 640–959, y 717–1036 | `b21d7813f6729d6427bf5e458c45a18a3b7de3812de69197e4b72d5c8cade03e` |

`panel-frame.svg` và `ornament-corner.svg` không còn được dùng trong giao diện (đã xóa, xem mục dưới).

## Dọn asset không dùng (30/11/2026)

Đã xóa khỏi thư mục này vì giao diện không còn tham chiếu: `panel-frame.svg`, `ornament-corner.svg`, `item-banner.svg`, `keycap.svg`, `selection-strip.svg`, cùng `white-sign-soapstone.png` và `great-swamp-pyromancy-tome.png` bản 512px (menu dùng bản cắt 128px trong `icons/`). Các bảng nguồn phía trên vẫn giữ để biết lịch sử; file còn trong Git và bản gốc vẫn ở `suu-tap/`.

## Ô nhập dùng khung menu (01/12/2026)

Theo yêu cầu người dùng, ô nhập "Hỏi ASHEN WAN" đổi từ khung băng nhặt vật phẩm sang khung menu (`menu-frame/`), giống khung câu trả lời. `frame-band.svg`, `frame-ornament.svg`, `frame-notch.svg` không còn được dùng và đã xóa theo yêu cầu người dùng (chưa từng commit nên không còn bản trong Git).

## Bonfire khi đang chờ trả lời (01/12/2026)

`bonfire.png` (116×81, PNG nền trong suốt, SHA-256 `83d905f6a0cdf18abcd3479bfb1798b17b3852f53fd3423be22422c6b1f6b650`) là đống lửa ở góc màn hình load map Dark Souls III. Nguồn: ảnh chụp màn hình do người dùng cung cấp ngày 01/12/2026 (nền đen đặc, SHA-256 `66ea1b4dcc5e906e7b10a8ed48a2c56e56d2098926e6cb505403daa825227f7d`); không tìm được bản PNG gốc trong `suu-tap/` hay trên wiki. Nền đen được tách bằng System.Drawing: alpha = kênh màu sáng nhất của từng điểm ảnh, màu chia lại theo alpha (điểm gần đen thành trong suốt), nên viền lửa và tro vẫn mềm. Ảnh thuộc FromSoftware/Bandai Namco.

Dùng ở dòng "Đang nhen lửa...." trong `MessageList.tsx`, thay `icons/ember.png`; CSS `.thinking-mark` hiện 64×45 và cho lửa bập bùng bằng `brightness` + ánh cam `drop-shadow` (tắt khi người dùng chọn giảm chuyển động). `icons/ember.png` vẫn là icon nguồn mặc định trong `sourceIcon()`.
