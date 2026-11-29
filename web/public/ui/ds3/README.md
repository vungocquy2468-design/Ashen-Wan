# Asset giao di?n Dark Souls III ?? l?y t? suu-tap

T?m file d??i ??y l? b?n sao nguy?n file, d?ng tr?c ti?p trong frontend. Kh?ng ph? thu?c ???ng d?n suu-tap khi ch?y.

| File trong th? m?c n?y | Ngu?n trong d? ?n | SHA-256 |
| --- | --- | --- |
| `panel-frame.svg` | `suu-tap/dark-souls-iii-ui/recreated/assets/panel-frame.svg` | `3ca06615ed25cfb19435c6cdbf36ca9795257e0f9d4813f524f01f9542765779` |
| `button-idle.svg` | `suu-tap/dark-souls-iii-ui/recreated/assets/button-idle.svg` | `62592ca26397b8b61ee0888bd23bfeda03f6f83c65f0d0818a290f7564d4feef` |
| `button-selected.svg` | `suu-tap/dark-souls-iii-ui/recreated/assets/button-selected.svg` | `0f44a9f80f5a74f7a8d2a6ceb7c6b4cd9c0a93b32e8ab37755882d0d752d2d20` |
| `selection-strip.svg` | `suu-tap/dark-souls-iii-ui/recreated/assets/selection-strip.svg` | `7d492ec6b50302256907df9f446878e2b1500aba8fa66d499b6768005c19fed4` |
| `separator.svg` | `suu-tap/dark-souls-iii-ui/recreated/assets/separator.svg` | `5f25f42302fbbf2c2e65b8b8f38eab787ee1aa4af09d22d2e60fe3fe64126b7e` |
| `keycap.svg` | `suu-tap/dark-souls-iii-ui/recreated/assets/keycap.svg` | `8dd55082f7d5e591b5b1b729c72e31d0f3a1845b5322305bd4903a7e2f1a605c` |
| `white-sign-soapstone.png` | `suu-tap/dark-souls-iii-icons/00_items/MENU_Knowledge_00001 - White Sign Soapstone.png` | `1c56602503c089552f7f484ccbb956ad7df59aea1a9735940785380b68f8e137` |
| `great-swamp-pyromancy-tome.png` | `suu-tap/dark-souls-iii-icons/00_items/MENU_Knowledge_00164 - Great Swamp Pyromancy Tome.png` | `2b3e83447c4ad64c4b168daa2fbf97738da23e8f11d0141af24ff85ed2c59354` |

Hai PNG l? icon v?t ph?m game trong b? s?u t?m do JoshSEdwards chia s?; ?nh game thu?c FromSoftware/Bandai Namco. Ngu?n b? icon: https://www.reddit.com/r/darksouls3/comments/1ucuys6/highres_ds3_item_icon_archive/ .

S?u SVG thu?c b? t? t?i t?o theo ?nh tham kh?o trong suu-tap/dark-souls-iii-ui/recreated/, kh?ng ph?i texture ???c tr?ch xu?t t? game. Kh?ng thay ??i n?i dung SVG khi sao ch?p.

PNG Darksign ?? c? ri?ng t?i web/public/darksign.png v? ?nh n?n Firelink Shrine t?i web/public/images/firelink-shrine.png. Font Noto Serif c?ng OFL n?m trong web/public/fonts/.

Xem docs/frontend.md ?? bi?t file n?o d?ng asset n?o, c?ch ch?y v? k?t qu? ki?m tra Taste Skill.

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
