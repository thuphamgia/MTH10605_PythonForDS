# Cách lấy và khôi phục dữ liệu nguồn — Nhóm 27

Tệp này ghi **bản dữ liệu đang dùng** theo `cau_hinh.yaml` tại ngày kiểm toán 2026-12-01. SHA-256 được tính trực tiếp từ từng tệp; dung lượng tính bằng byte. Các URL dịch vụ bên dưới chỉ mô tả nguồn thu thập, **không phải liên kết tải lại đúng bản có SHA-256 này**. Hiện chưa có kho lưu trữ phiên bản được phép chia sẻ: **BLOCKED đối với khôi phục chính xác và bàn giao dữ liệu nguồn**. Không tự crawl lại để thay thế vì dữ liệu trên dịch vụ có thể đã thay đổi.

| Nguồn / tệp | Đường dẫn cần đặt | Byte | SHA-256 | Nơi lấy đúng phiên bản / điều kiện sử dụng |
|---|---|---:|---|---|
| Tin đăng Nhà Tốt, CSV dùng trong pipeline | `data/raw/gia_tro/tin_dang_thue_tro_20261201_070752.csv` | 24.850.617 | `A7B53D9B94842BBDA6A74BD2DD58E633BD3528B2AFA339D7D9D720A8E833B045` | **BLOCKED**: chưa có liên kết bản lưu trữ được phép chia sẻ. [API nguồn](https://gateway.chotot.com/v1/public/ad-listing) không bảo đảm cùng phiên bản. Giảng viên chỉ cho phép dùng trong bài tập; chưa xác nhận quyền công bố/tái phân phối. |
| Tin đăng, phản hồi gốc JSONL dùng để kiểm tra thu thập | `data/raw/gia_tro/tin_dang_thue_tro_20261201_070752.raw.jsonl` | 198.439.309 | `D7D98B3CC07C472478D01F04936D7F0B805FB6CBAC74C12C35FDA1BB1B538D70` | **BLOCKED**: chưa có liên kết bản lưu trữ được phép chia sẻ; có thể chứa nội dung nhận dạng, không đưa vào gói bàn giao. |
| Ranh giới hành chính OSM | `data/external/ranh_gioi_quan_2025.json` | 9.378.625 | `8877179B99A3279FA95B5CA4AA3009811416288FD9DFABF7EC54071F3C69BBB9` | **BLOCKED**: chưa có snapshot tải đúng hash; [Overpass](https://overpass-api.de/api/interpreter) là dịch vụ truy vấn. OSM cần ghi công và tuân thủ [ODbL](https://www.openstreetmap.org/copyright). |
| Điểm tiện ích OSM dùng trong pipeline | `data/external/tien_ich_xung_quanh.json` | 1.318.519 | `B2148F9E2A7B0D5191DAC5DF3FC1085618C3B0F822A9E279F1756B8717DF1ECC` | **BLOCKED**: chưa có snapshot đúng hash; nguồn OSM/Overpass, ODbL. |
| Cơ sở đại học dùng trong pipeline | `data/external/truong_dai_hoc_toa_do.json` | 5.440 | `88C198C515739AB0E04DAC14618327F2BFE7DDCF55E183850A5CA46097ECF781` | **BLOCKED**: chưa có snapshot đúng hash; danh mục đối chiếu OSM, ODbL cho dữ liệu OSM. |
| Mạng đường đi bộ | `data/external/mang_luoi_duong.graphml` | 521.171.379 | `0F1D03786F663C6A6B69974E2C40845E9B0299BE34F4D26F798555ECEDC8AA9C` | **BLOCKED**: chưa có bản lưu trữ đúng hash; nguồn OSM qua OSMnx, ODbL. Không tải lại trong pipeline. |
| Phản hồi tiện ích gốc | `data/external/overpass_tien_ich_goc.json` | 1.969.651 | `1DC3001DEC2FC11CD3AB448B6D2B50B64FC720111A6B0DF2F145976939321A25` | **BLOCKED**: chưa có bản lưu trữ đúng hash; OSM/Overpass, ODbL. |
| Báo cáo tiện ích | `data/external/bao_cao_tien_ich.json` | 1.617 | `E3B7E420BD398FA9DA38DEF78E1E6D28F092FD543D36DF10B68D403538CAA2D8` | **BLOCKED**: báo cáo đi kèm bản tiện ích, chưa có liên kết đúng hash. |
| Báo cáo trường | `data/external/bao_cao_dai_hoc.json` | 10.754 | `C6F0B102A62B7193D898B5E07A0B0F8EA002243289C9627B1BB79AA9082E1424` | **BLOCKED**: báo cáo đi kèm bản trường, chưa có liên kết đúng hash. |
| Metadata mạng đường | `data/external/mang_luoi_duong.json` | 618 | `C3BB77553C48DFE2628B1ADB0445E665D54CBFA051D00D2B176F34239168CEA6` | **BLOCKED**: metadata đi kèm GraphML, chưa có liên kết đúng hash. |

`data/external/thong_tin_quan_huyen.csv` là nguồn **tùy chọn và hiện không tồn tại**. Không tạo dữ liệu giả.

## Khôi phục khi có quyền và bản lưu trữ

1. Nhận từ người quản lý dữ liệu một đường dẫn truy cập tới **đúng bản đã nghiệm thu**, kèm xác nhận quyền sử dụng/chia sẻ theo phạm vi môn học. Không ghi token hoặc thông tin đăng nhập trong tài liệu này.
2. Tạo các thư mục `data/raw/gia_tro/` và `data/external/`; tải tệp vào đúng đường dẫn trong bảng. Bốn đầu vào chính của pipeline là CSV, JSON trường, JSON tiện ích và GraphML; ranh giới phục vụ đối chiếu EDA.
3. So sánh SHA-256 trước khi chạy. Trên PowerShell: `Get-FileHash -Algorithm SHA256 -LiteralPath data/external/mang_luoi_duong.graphml`. Lặp cho mỗi tệp cần dùng; nếu hash khác, dừng và kiểm tra phiên bản, không sửa tệp để khớp.
4. Đối chiếu các khóa `duong_dan` trong `cau_hinh.yaml`, sau đó chạy CLI theo README. Pipeline chạy offline từ nguồn đã đặt.

Notebook crawl `notebooks/0.1-crawl-tin-dang.ipynb`, `0.2.crawl_tien_ich_osm.ipynb` và `0.3-crawl-mang-luoi-duong.ipynb` giải thích phương pháp thu thập. Chúng không thay thế bản dữ liệu có hash trong bảng. Không đưa CSV/JSONL tin đăng hoặc tọa độ từng phòng vào ZIP nộp bài.
