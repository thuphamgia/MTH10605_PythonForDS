# Từ điển dữ liệu và quy tắc làm sạch — MTH10605

Khảo sát ngày 2026-12-01. Nguồn CSV đang cấu hình: **31.494 dòng × 21 cột**;
JSON tiện ích OSM 3.294 × 12, JSON đại học OSM 25 × 6,
ranh giới OSM 56 quan hệ × 5, GraphML 487.172 node và 1.179.338 cạnh.
`data/external/thong_tin_quan_huyen.csv` chưa có và là nguồn tùy chọn.
CSV chỉ được giảng viên cho phép dùng trong phạm vi bài tập; quyền sao chép
công khai từ chủ nguồn chưa xác nhận. Không xuất tiêu đề, mô tả, địa chỉ hoặc
tọa độ tin đăng từ bản làm sạch hiện tại. Đường dẫn CSV đọc từ `cau_hinh.yaml`.

**Quy ước:** “Thiếu” gồm `null` và chuỗi rỗng. Số thiếu của CSV là số đo thực tế
trong notebook EDA và lần chạy thử `BoLamSach` ngày 2026-12-01. Không làm sạch
ở bước nạp; các quy tắc dưới đây chỉ chạy trên bản sao DataFrame.

**Nguồn đối chiếu:** `cau_hinh.yaml`; `DoAn_CuoiKy.pdf`,
`PhuLuc_Hai_Nguon_Du_Lieu.docx`, `project_mau/MTH10605_Final_Project-main/`
trong `D:/Do_An_Python/tai_lieu_tham_chieu`. Project mẫu có đợt thu thập khác
(33.667 tin, 3.291 tiện ích), không dùng số đó thay số hiện tại. Dữ liệu OSM
cần ghi công **© OpenStreetMap contributors** và dẫn
[giấy phép ODbL](https://www.openstreetmap.org/copyright) khi công bố.

## 1. Tin đăng — CSV đang cấu hình 31.494 × 21

Tệp `data/raw/gia_tro/tin_dang_thue_tro_20261201_070752.csv` là UTF-8,
24.850.617 byte; tên và thứ tự cột khớp `luoc_do.nguon_tin_dang.cot` trong YAML.
`ma_tin` và `ad_id` cần đọc dạng chuỗi để giữ mã nguyên vẹn.

| Trường | Kiểu dự kiến | Ý nghĩa; đơn vị | Nguồn | Thiếu | Đề xuất xử lý sau nghiệm thu |
|---|---|---|---|---|---|
| `ma_tin` | chuỗi | Mã tin; — | Nhà Tốt/Chợ Tốt | 0 | Giữ duy nhất trong bộ nhớ; ẩn danh trước công bố. |
| `ad_id` | chuỗi | Mã quảng cáo gốc; — | Nhà Tốt/Chợ Tốt | 0 | Không xuất bản phân tích công khai. |
| `ngay_dang` | epoch ms → datetime UTC | Thời điểm đăng; ngày/giờ | Nhà Tốt/Chợ Tốt | 0 | Chuyển từ epoch ms, sai cú pháp thành `NaT`. |
| `loai_hinh` | danh mục | Loại hình cho thuê; — | Nhà Tốt/Chợ Tốt | 0 | Chuẩn hóa nhãn đã kiểm chứng; giữ 3 nhóm. |
| `category` | số nguyên | Mã loại hình; — | Nhà Tốt/Chợ Tốt | 0 | Dùng đối chiếu `loai_hinh`, không xem là biến liên tục. |
| `loai_tin` | danh mục | Hình thức tin; — | Nhà Tốt/Chợ Tốt | 0 | Giữ nguyên. |
| `area_v2_truy_van` | mã chuỗi/số | Khu vực truy vấn; — | Nhà Tốt/Chợ Tốt | 0 | Giữ để kiểm tra nguồn. |
| `quan_huyen` | danh mục | Quận/huyện tin; — | Nhà Tốt/Chợ Tốt | 0 | Ánh xạ 22 tên sang nhãn OSM; giữ nhãn lạ để rà. |
| `phuong_xa` | chuỗi | Phường/xã; — | Nhà Tốt/Chợ Tốt | 16 | Giữ thiếu; không xuất kết hợp vị trí chi tiết. |
| `dien_tich_m2` | số thực | Diện tích; m² | Nhà Tốt/Chợ Tốt | 78 | Số không dương thành NA; ngoài P01–P99 chỉ gắn cờ. |
| `gia_thue_vnd` | số thực | Giá thuê; VND/tháng | Nhà Tốt/Chợ Tốt | 0 | Số không dương thành NA; ngoài P01–P99 chỉ gắn cờ. |
| `gia_thue_text` | chuỗi | Giá hiển thị gốc; — | Nhà Tốt/Chợ Tốt | 0 | Giữ để đối chiếu đơn vị, không tự điền giá. |
| `tien_coc_vnd` | số thực | Tiền cọc; VND | Nhà Tốt/Chợ Tốt | 14.269 | Chuyển số nếu có, không điền. |
| `co_noi_that` | danh mục | Tình trạng nội thất; — | Nhà Tốt/Chợ Tốt | 23.528 | Giữ thiếu; không coi thiếu là không có. |
| `tieu_de_tin` | chuỗi | Tiêu đề; — | Nhà Tốt/Chợ Tốt | 0 | Giữ nội bộ; cần ẩn danh trước công bố. |
| `mo_ta` | chuỗi | Mô tả; — | Nhà Tốt/Chợ Tốt | 0 | Chỉ trích tiện ích từ bản đã ẩn danh. |
| `latitude` | số thực | Vĩ độ; độ | Nhà Tốt/Chợ Tốt | 12 | Cặp sai miền thành NA, không tự điền. |
| `longitude` | số thực | Kinh độ; độ | Nhà Tốt/Chợ Tốt | 12 | Xử lý cùng vĩ độ; không xuất tọa độ chính xác. |
| `coordinate_source` | danh mục | Nguồn tọa độ; — | Nhà Tốt/Chợ Tốt | 12 | Giữ để kiểm tra chất lượng vị trí. |
| `coordinate_status` | danh mục | Trạng thái tọa độ; — | Nhà Tốt/Chợ Tốt | 0 | Giữ để đối chiếu. |
| `thoi_diem_crawl` | thời gian | Lúc thu thập; ngày/giờ | Notebook thu thập | 0 | Giữ dấu vết lô, không thay `ngay_dang`. |

Rà soát định danh đã thực hiện ở giai đoạn 8.2 trên lô CSV trước đó. Những số
đếm regex của lô đó không áp dụng cho tệp 31.494 dòng hiện tại; trước khi chia sẻ
hoặc xuất dữ liệu dẫn xuất cần kiểm lại văn bản và tọa độ. Regex không chứng minh
dữ liệu an toàn. `BoLamSach` hiện chỉ xử lý chất lượng dữ liệu, không ẩn danh.

### Các trường tạo trong bước làm sạch

| Trường | Kiểu | Ý nghĩa; đơn vị | Nguồn | Thiếu sau làm sạch | Cách xử lý |
|---|---|---|---|---:|---|
| `gia_thue_m2` | số thực | Đơn giá; VND/m²/tháng | Giá và diện tích tin đăng | 78 | Chỉ tính khi cả hai số dương; không tự điền. |
| `gia_thue_vnd_ngoai_le_p01_p99` | boolean | Giá nằm ngoài P01–P99 cùng loại hình; — | Giá và loại hình | 0 | Cờ rà soát, không tự xóa. |
| `dien_tich_m2_ngoai_le_p01_p99` | boolean | Diện tích ngoài P01–P99 cùng loại hình; — | Diện tích và loại hình | 0 | Cờ rà soát, không tự xóa. |

## 2. Tiện ích OSM — `data/external/tien_ich_xung_quanh.json`

Danh sách **3.294 bản ghi × 12 trường**; 3.294 mã riêng biệt. Chuỗi rỗng
được tính là thiếu. Có 852 tiện ích không có tên quận trong tệp hiện tại.

| Trường | Kiểu thực tế | Ý nghĩa; đơn vị | Nguồn | Thiếu | Đề xuất xử lý |
|---|---|---|---|---:|---|
| `ma_tien_ich` | chuỗi | Mã tiện ích; — | OSM | 0 | Giữ khóa riêng. |
| `ten_tien_ich` | chuỗi | Tên địa điểm; — | OSM | 462 | Không tự tạo tên. |
| `loai_tien_ich` | chuỗi | Nhóm tiện ích; — | OSM/nhóm thu thập | 0 | Đối chiếu YAML. |
| `tag_osm` | chuỗi | Nhãn OSM gốc; — | OSM | 0 | Giữ để truy nguyên phân loại. |
| `quan_huyen` | chuỗi | Quận gán theo ranh; — | OSM/ranh | 852 | Giữ cờ ngoài phạm vi; không tự điền. |
| `trong_tphcm` | boolean | Cờ trong ranh nghiên cứu; — | OSM/ranh | 0 | Đối chiếu `quan_huyen`. |
| `quan_huyen_addr_osm` | chuỗi | Nhãn quận từ địa chỉ OSM; — | OSM | 2.879 | Không dùng làm khóa chính. |
| `latitude` | số thực | Vĩ độ điểm đại diện; độ | OSM | 0 | Kiểm tra miền trước tính khoảng cách. |
| `longitude` | số thực | Kinh độ điểm đại diện; độ | OSM | 0 | Dùng cùng vĩ độ. |
| `nguon_toa_do` | chuỗi | Cách lấy điểm đại diện; — | OSM/nhóm thu thập | 0 | Phân tầng độ tin cậy vị trí. |
| `ban_kinh_doi_tuong_m` | số thực | Độ trải rộng đối tượng; m | OSM/nhóm thu thập | 0 | Xem xét sai số đối tượng diện rộng. |
| `toa_do_xap_xi` | boolean | Cờ điểm đại diện xấp xỉ; — | OSM/nhóm thu thập | 0 | Báo cáo trước phân tích khoảng cách. |

## 3. Cơ sở đại học — `data/external/truong_dai_hoc_toa_do.json`

Danh sách **25 bản ghi × 6 trường**; 25 mã riêng biệt, không có ô thiếu theo
kiểm tra `null`/chuỗi rỗng. Project mẫu mô tả biến thể 9 trường, không áp đặt
lên nguồn thực tế. Cơ sở nằm trong 16 tên quận của tệp.

| Trường | Kiểu thực tế | Ý nghĩa; đơn vị | Nguồn | Thiếu | Đề xuất xử lý |
|---|---|---|---|---:|---|
| `ma_truong` | chuỗi | Mã cơ sở; — | OSM/nhóm thu thập | 0 | Giữ khóa riêng. |
| `ten_truong` | chuỗi | Tên cơ sở công cộng; — | OSM/nhóm thu thập | 0 | Dùng nhãn khi phù hợp. |
| `quan_huyen` | chuỗi | Quận đã gán; — | OSM/ranh | 0 | Ánh xạ tên trước đối chiếu CSV. |
| `latitude` | số thực | Vĩ độ; độ | OSM | 0 | Kiểm tra bao phủ mạng đường. |
| `longitude` | số thực | Kinh độ; độ | OSM | 0 | Dùng cùng vĩ độ. |
| `so_truong_dai_hoc` | số nguyên | Số trường theo thuộc tính nguồn; cơ sở | Nhóm thu thập | 0 | Xác minh ý nghĩa trước khi tổng hợp. |

## 4. Ranh giới OSM — `data/external/ranh_gioi_quan_2025.json`

Phản hồi OSM 9.378.625 byte có metadata `version`, `generator`, `osm3s`
và `elements` **56 quan hệ × 5 trường**. Có 55 phần tử `admin_level=6`
và 1 phần tử `admin_level=4`; không coi 56 phần tử là 56 quận.

| Trường | Kiểu thực tế | Ý nghĩa; đơn vị | Nguồn | Thiếu | Đề xuất xử lý |
|---|---|---|---|---:|---|
| `type` | chuỗi | Kiểu đối tượng; — | OSM | 0 | Kiểm tra loại relation. |
| `id` | số nguyên | Mã OSM; — | OSM | 0 | Không ghép với mã tin. |
| `bounds` | dict | Hộp bao min/max lat/lon; độ | OSM | 0 | Giữ cấu trúc lồng. |
| `members` | list | Thành phần hình học; độ | OSM | 0 | Không bỏ `geometry`. |
| `tags` | dict | Nhãn hành chính/tên; — | OSM | 0 | Đối chiếu cấp và tên chuẩn. |

## 5. Mạng đường — `data/external/mang_luoi_duong.graphml`

Tệp **521.171.379 byte**, **487.172 node**, **1.179.338 cạnh**,
CRS `epsg:4326`. `NguonGraphML` nạp offline trong 71,33 giây; phép đo khác
được dừng ở ngưỡng an toàn 4 GB RAM. Quét XML tuần tự mất 47,06 giây,
dùng khoảng 21 MB RAM và không thấy thuộc tính bắt buộc thiếu/sai.

| Trường | Cấp/kiểu | Ý nghĩa; đơn vị | Nguồn | Thiếu/sai | Đề xuất xử lý |
|---|---|---|---|---:|---|
| `x` | node/số thực | Kinh độ; độ | OSM/OSMnx | 0/487.172 | Giữ nguyên tọa độ mạng. |
| `y` | node/số thực | Vĩ độ; độ | OSM/OSMnx | 0/487.172 | Giữ nguyên tọa độ mạng. |
| `length` | cạnh/số thực | Chiều dài; m | OSMnx | 0/1.179.338 | Đã kiểm tra hữu hạn, không âm; không sửa trọng số. |
| `crs` | đồ thị/chuỗi | Hệ tọa độ; — | OSMnx | 0/1 | Xác minh trước phép tính không gian. |
| `osmid`, `highway`, `geometry` | tùy chọn | Dấu vết và hình học đường; — | OSM | Chưa thống kê | Kiểm tra khi cần dùng. |

Ước tính phẳng khi quét node: 25/25 cơ sở đại học cách node gần nhất dưới
100 m (lớn nhất 97,4 m). Đây không phải khoảng cách đi trên mạng đường.

## 6. Bảng quận/huyện và khóa liên kết

`data/external/thong_tin_quan_huyen.csv` **chưa tìm thấy** trong repository,
`data/`, project mẫu hoặc ZIP tham khảo. Project mẫu chỉ mô tả lược đồ dự kiến
`quan_huyen`, `dien_tich_km2`, `dan_so_nguoi`, `khu_vuc`; chưa thể xác nhận
kiểu, số dòng, nguồn hoặc ô thiếu thực tế. Không tạo bảng giả.

CSV đang cấu hình dùng tên quận có dấu và tiền tố hành chính; hai JSON dùng dạng
không dấu. Khớp nguyên văn CSV–JSON là 0/22 tên. Ánh xạ thử trong bộ nhớ cho
22/22 tên CSV–tiện ích và 16/16 tên quận có trường. Sáu quận không có trường
không phải lỗi khóa. Mỗi tin có một mã riêng; trường/tiện ích cùng quận là
quan hệ một–nhiều. Để giữ một dòng/mã tin ở bảng cuối, chỉ ghép bảng tổng hợp
một dòng/quận (nhiều–một) hoặc chỉ tiêu không gian một dòng/tin. Không ghép
trực tiếp nhiều–nhiều theo `quan_huyen`.

## 7. Căn cứ và quy tắc làm sạch đã áp dụng

EDA của CSV 31.494 dòng ghi nhận 37.927 ô thiếu/rỗng, 0 mã tin và 0 dòng trùng,
0 ô không chuyển được kiểu ở các trường kiểm tra, 22 nhãn quận khác cách viết
OSM. Epoch mili giây hợp lệ là cách biểu diễn thời gian, không là lỗi kiểu.
Điều kiện mục 3.11 “ít nhất ba trong bốn loại khuyết tật” **chưa được chứng minh**:
hiện thấy thiếu và danh mục chưa chuẩn hóa; không tự tạo lỗi thử nghiệm trong
dữ liệu thật để đạt điều kiện.

Giá và diện tích phải **lớn hơn 0** để tính đơn giá. Không đặt trần loại bỏ chung:
giá lớn nhất 65 tỷ VND/tháng và diện tích lớn nhất 30 tỷ m² cần rà nghiệp vụ,
nhưng ngưỡng trên chưa có bằng chứng xác nhận. P01–P99 được tính theo ba loại
hình và chỉ gắn cờ (lần chạy thử: 590 cờ giá, 436 cờ diện tích). Mốc của project
mẫu 0,8–25 triệu VND/tháng, 8–120 m² áp dụng cho lô khác nên không sao chép.
Mỗi dòng chỉ bị loại khi thiếu `ma_tin` hoặc trùng `ma_tin`; giá, diện tích, tọa
độ và thuộc tính phụ thiếu không loại dòng. Tên quận được ánh xạ 22/22 sang tên
OSM; loại hình được giữ ba nhóm phòng trọ, căn hộ/chung cư và nhà ở.

Lần chạy thử trên bản sao: **31.494 → 31.494 dòng**, 0 loại thiếu mã, 0 loại
trùng mã; 78 dòng không tính được đơn giá, 12 dòng không dùng được cho khoảng
cách do thiếu tọa độ. Bốn thống kê nguồn: `gia_tri_thieu=37.927` ô,
`ban_ghi_trung=0` dòng, `kieu_sai=0` ô, `danh_muc_chuan_hoa=31.494` ô.
Các phép đếm theo ô loại trừ dòng đã loại vì trùng hoặc thiếu mã để tránh tính
lặp; giá trị thiếu hợp lệ có thể vẫn còn sau làm sạch. Việc đạt 20.000 dòng
**sau hợp nhất** chưa thể xác nhận khi chưa hợp nhất.

Nguồn tham khảo mã: `project_mau/MTH10605_Final_Project-main/src/
gia_thue_tro_tien_ich/lam_sach.py` (trình tự kiểm tra, ép số, đổi ngày, thống kê),
`cau_hinh.yaml` của mẫu (cấu trúc ánh xạ và ngưỡng); số liệu và quy tắc hiện tại
dựa trên `notebooks/1.0-khao-sat-ban-dau.ipynb` của repository này.

## 8. Đặc trưng tiện ích giai đoạn 9.2

`BoTrichXuatTienIch` đọc ba cột `co_noi_that`, `tieu_de_tin`, `mo_ta` từ bảng
đã nghiệm thu trong bộ nhớ. Bộ từ khóa ở `cau_hinh.yaml` kế thừa và mở rộng
`tu_khoa_noi_that`, `tu_khoa_ban_cong_cua_so` trong project mẫu. Đoạn mã tham
khảo ở `project_mau/MTH10605_Final_Project-main/src/gia_thue_tro_tien_ich/
lam_sach.py` (mục `BoTrichXuatTienIchVaKhoangCach`). Bước này bổ sung gấp dấu
Unicode, từ đồng nghĩa, phủ định và ba trạng thái để tránh coi không nhắc tới
tiện ích là “không có”. Mã `furnishing_rent` 1/2/3 được hiểu lần lượt là đầy
đủ/cơ bản/trống theo project mẫu; cách mã hóa này cần xác minh lại với nguồn
trước khi công bố kết quả. Mâu thuẫn giữa mã và văn bản được giữ chưa xác định.

| Trường mới | Kiểu; đơn vị | Ý nghĩa và nguồn | Quy tắc thiếu |
|---|---|---|---|
| `co_noi_that_co_ban` | Int8 nullable; 0/1 | Nội thất cơ bản; mã hoặc văn bản khẳng định | `NA` khi không đủ tin hoặc mâu thuẫn. |
| `co_may_lanh` | Int8 nullable; 0/1 | Máy lạnh/điều hòa; tiêu đề, mô tả | `NA` nếu không nhắc hoặc mâu thuẫn. |
| `co_may_giat` | Int8 nullable; 0/1 | Máy giặt; tiêu đề, mô tả | Như trên. |
| `co_tu_lanh` | Int8 nullable; 0/1 | Tủ lạnh; tiêu đề, mô tả | Như trên. |
| `co_cua_so` | Int8 nullable; 0/1 | Cửa sổ; tiêu đề, mô tả | Như trên. |
| `co_ban_cong` | Int8 nullable; 0/1 | Ban công/lô gia; tiêu đề, mô tả | Như trên. |
| `co_wc_rieng` | Int8 nullable; 0/1 | WC riêng; tiêu đề, mô tả | Như trên. |
| `co_gac` | Int8 nullable; 0/1 | Gác/gác lửng; tiêu đề, mô tả | Như trên. |
| `so_tien_ich_noi_that` | Int8 nullable; tiện ích | Tổng cờ 1 của bảy tiện ích cụ thể, không gồm nội thất cơ bản | `NA` nếu cả bảy cờ chưa rõ; nếu biết một phần, đây là cận dưới. |
| `so_tien_ich_noi_that_chua_ro` | Int8; tiện ích | Số cờ cụ thể còn `NA` | 0 khi cả bảy đã xác định. |

`BoTinhTienIchXungQuanh` nhận DataFrame OSM từ `NguonJSON`, giữ một điểm trên
mỗi `ma_tien_ich`, chỉ dùng điểm được đánh dấu `trong_tphcm=True`. Haversine
vector hóa theo lô 512 tin dựa trên công thức trong `project_mau/.../nap.py`.
Khoảng cách là **đường chim bay**, không là khoảng cách đi bộ. Bán kính 500 m
là ngưỡng nghiên cứu dự kiến, không phải quy chuẩn nghiệp vụ. Khung tọa độ
TP.HCM trong YAML và tập tên quận có OSM chỉ là phép kiểm tra phạm vi xấp xỉ,
không thay thế phép kiểm tra nằm trong đa giác hành chính. Tin thiếu tọa độ,
ngoài khung hoặc có tên quận ngoài tập OSM nhận `NA`
cho đặc trưng OSM; số đếm 0 chỉ nghĩa là không có *điểm OSM đã thu thập* trong
500 m, không chứng minh thực tế không có tiện ích.

| Trường mới | Kiểu; đơn vị | Ý nghĩa và nguồn | Quy tắc thiếu |
|---|---|---|---|
| `khoang_cach_cho_m` | float; m | Chợ OSM gần nhất | `NA` nếu thiếu tọa độ, ngoài khung hoặc nhóm OSM vắng. |
| `khoang_cach_cua_hang_tien_loi_m` | float; m | Cửa hàng tiện lợi OSM gần nhất | Như trên. |
| `khoang_cach_sieu_thi_m` | float; m | Siêu thị OSM gần nhất | Như trên. |
| `khoang_cach_nha_thuoc_m` | float; m | Nhà thuốc OSM gần nhất | Như trên. |
| `khoang_cach_benh_vien_m` | float; m | Bệnh viện OSM gần nhất | Như trên. |
| `khoang_cach_tiem_sua_xe_m` | float; m | Tiệm sửa xe OSM gần nhất | Như trên. |
| `so_cho_trong_ban_kinh` | Int64 nullable; điểm | Số chợ OSM trong 500 m | `NA` nếu không đánh giá được. |
| `so_cua_hang_tien_loi_trong_ban_kinh` | Int64 nullable; điểm | Số cửa hàng tiện lợi OSM trong 500 m | Như trên. |
| `so_sieu_thi_trong_ban_kinh` | Int64 nullable; điểm | Số siêu thị OSM trong 500 m | Như trên. |
| `so_nha_thuoc_trong_ban_kinh` | Int64 nullable; điểm | Số nhà thuốc OSM trong 500 m | Như trên. |
| `so_benh_vien_trong_ban_kinh` | Int64 nullable; điểm | Số bệnh viện OSM trong 500 m | Như trên. |
| `so_tiem_sua_xe_trong_ban_kinh` | Int64 nullable; điểm | Số tiệm sửa xe OSM trong 500 m | Như trên. |
| `so_tien_ich_trong_ban_kinh` | Int64 nullable; điểm | Tổng điểm OSM trong 500 m, không trùng mã | `NA` nếu không đánh giá được. |
| `so_nhom_tien_ich_trong_ban_kinh` | Int8 nullable; nhóm | Số nhóm OSM khác nhau có ít nhất một điểm trong 500 m | Như trên. |

Tiêu chí A là `co_noi_that_co_ban`; B là `co_cua_so` **hoặc** `co_ban_cong`;
C là chợ **hoặc** cửa hàng tiện lợi trong 500 m theo OSM. Mỗi tiêu chí xác
nhận có nhận 1 điểm, xác nhận không nhận 0; thiếu thông tin giữ `NA`.

| Trường mới | Kiểu; đơn vị | Ý nghĩa và nguồn | Quy tắc thiếu |
|---|---|---|---|
| `diem_tich_hop_tien_ich` | Int8 nullable; điểm 0–3 | Tổng A+B+C khi cả ba xác định | `NA` nếu một tiêu chí chưa rõ. |
| `nhom_tien_ich` | danh mục | 0 `toi_thieu`, 1 `thap`, 2 `trung_binh`, 3 `day_du` | `chua_xac_dinh` khi thiếu tiêu chí. |
| `so_tieu_chi_chua_xac_dinh` | Int8; tiêu chí | Số tiêu chí trong A/B/C còn `NA` | Luôn có giá trị 0–3. |
| `diem_tich_hop_can_duoi` | Int8; điểm | Số tiêu chí đã xác nhận có | Luôn có giá trị 0–3. |
| `diem_tich_hop_can_tren` | Int8; điểm | Cận dưới cộng số tiêu chí chưa rõ | Luôn có giá trị 0–3. |

Thử trên nguồn hiện tại: 31.494 → 31.494 dòng, 8.192 dòng (26,0%) đủ ba
tiêu chí để phân nhóm. Điểm 1/2/3 lần lượt có 83/1.698/6.411 dòng; 23.302
dòng chưa xác định, không có dòng đủ căn cứ xếp điểm 0. Có 18 tin thiếu hoặc
ngoài khung tọa độ dùng cho OSM. Các tỷ lệ này là kết quả trích xuất sơ bộ;
cần kiểm tra thủ công mẫu văn bản đã ẩn danh để ước lượng báo động giả, đặc
biệt ở từ khóa ngắn và mã nội thất.

## 9. Khoảng cách đến cơ sở đại học — giai đoạn 9.3

`KhoangCachHaversine` kế thừa `BoTinhKhoangCach`; công thức vectơ lấy từ
`project_mau/MTH10605_Final_Project-main/src/gia_thue_tro_tien_ich/nap.py`
và được dùng chung cho tiện ích 9.2. Với hai điểm có vĩ độ `φ`, kinh độ `λ`
tính bằng radian: `a = sin²(Δφ/2) + cos(φ₁)cos(φ₂)sin²(Δλ/2)`;
`d = 2 × 6.371.000 × asin(√a)` mét. Đây là khoảng cách đường chim bay.

`KhoangCachDijkstra` nhận đồ thị đã nạp bên ngoài, tạo chỉ mục node gần nhất
theo CRS: mặt cầu đơn vị với đồ thị WGS84, tọa độ phẳng với CRS chiếu. Khoảng
cách tuyến được tính bằng **đoạn nối từ tin đến node + tổng `length` của cạnh
theo hướng đi + đoạn nối từ node trường đến trường**. Mức nối tối đa 500 m
được chọn làm ngưỡng rà soát vì lần kiểm định 8.2 thấy 25/25 trường cách node
gần nhất dưới 100 m; đây là ngưỡng nghiên cứu, cần đánh giá thêm với tin đăng.
Nếu không có đường đi, khoảng cách giữ thiếu; không thay bằng Haversine.

`BoTimTruongGanNhat` chạy Dijkstra đa nguồn trên **đồ thị đảo chiều** của mạng
có hướng. Mỗi node trường được khởi tạo với chi phí nối đến trường. Bản đồ chỉ
giữ khoảng cách tốt nhất và `ma_truong`, không giữ toàn bộ đường đi. Khi bằng
nhau, chọn mã trường tăng dần. Haversine 3.000 m chỉ đếm ứng viên và đối chiếu;
quyết định cuối cùng xét toàn bộ node mạng có đường đi. Cách dùng:
`BoTimTruongGanNhat(truong_df, KhoangCachHaversine(),
KhoangCachDijkstra(graph)).bo_sung_dac_trung(tin_df)`.

| Trường mới | Kiểu; đơn vị | Ý nghĩa | Giá trị thiếu |
|---|---|---|---|
| `ma_truong_gan_nhat` | chuỗi; — | Mã trường gần nhất theo **đường đi** | Thiếu nếu định tuyến thất bại. |
| `ten_truong_gan_nhat` | chuỗi; — | Tên tương ứng mã trường đã chọn | Như trên. |
| `ma_truong_haversine_gan_nhat` | chuỗi; — | Mã trường gần nhất đường chim bay | Thiếu nếu tọa độ tin không hợp lệ. |
| `kc_dai_hoc_haversine_gan_nhat_m` | float; m | Khoảng chim bay tới trường gần nhất theo Haversine | Như trên. |
| `kc_dai_hoc_haversine_m` | float; m | Khoảng chim bay tới **trường đã chọn theo Dijkstra** | Thiếu nếu định tuyến thất bại. |
| `kc_dai_hoc_duong_di_m` | float; m | Đường đi + hai đoạn nối tọa độ–node | Thiếu nếu định tuyến thất bại. |
| `so_truong_trong_3km` | Int8 nullable; cơ sở | Số cơ sở trong 3 km Haversine ban đầu | Thiếu nếu tọa độ tin không hợp lệ. |
| `kc_noi_node_tin_m` | float; m | Khoảng nối tin–node gần nhất | Thiếu nếu chưa ánh xạ node. |
| `kc_noi_node_truong_m` | float; m | Khoảng nối node–trường đã chọn | Thiếu nếu không có đường đi. |
| `trang_thai_dinh_tuyen` | danh mục; — | Kết quả kiểm tra và định tuyến | Luôn có giá trị. |

Các trạng thái: `thanh_cong`, `thieu_toa_do`, `toa_do_khong_hop_le`,
`ngoai_pham_vi_do_thi`, `node_qua_xa`, `khong_co_duong_di`. Hộp bao node có
biên 500 m chỉ là kiểm tra phạm vi xấp xỉ, không thay thế đa giác phủ mạng.
Mạng `walk` của OSM cho **khoảng cách ước lượng đi bộ**, không cho thời gian
di chuyển hay quãng đường xe máy. Tọa độ nguồn có thể xấp xỉ; một node gần
nhất không phản ánh mọi lối vào của tòa nhà. Độ phủ và hướng đường OSM cũng
ảnh hưởng kết quả. Nếu nhiều trường cùng node, đoạn nối trường và mã hòa được
tính trong bước khởi tạo đa nguồn.

Thử Haversine trên 31.494 tin × 25 cơ sở mất 0,04 giây: 31.482 tin có tọa độ
hợp lệ toàn cầu; 23.374 tin có ít nhất một trường trong 3 km. Phân vị khoảng
chim bay gần nhất P25/P50/P75 là 1.030/1.752/3.049 m; giá trị cực đại phản
ánh tọa độ ngoài khu vực nghiên cứu nên không diễn giải như quãng đường TP.HCM.
Ở giai đoạn 9.3 chưa nạp GraphML; benchmark đồ thị mẫu
6.400 node, 25.280 cạnh: lập chỉ mục 0,032 s, gán node cho 31.494 điểm
0,036 s, Dijkstra đa nguồn 0,242 s, bổ sung đặc trưng 0,434 s; RSS cuối
khoảng 148 MB trong tiến trình mẫu. Số này **không ngoại suy trực tiếp** cho
487.172 node/1.179.338 cạnh thực tế. Kết quả GraphML thật được cập nhật ở mục 10.

## 10. Bảng processed và nghiệm thu hợp nhất giai đoạn 9.4

`BoHopNhatDuLieu` nhận bốn bộ xử lý và bảng trường đã nạp bên ngoài. Trình tự:
làm sạch → trích xuất nội thất → tính tiện ích OSM và điểm → định tuyến →
left merge metadata trường. Các bước đặc trưng trả thẳng DataFrame bổ sung
cột nên không tách bảng rồi ghép lại. `ma_tin` được kiểm tra duy nhất, không
thiếu và không đổi số dòng sau mỗi bước. Bảng trường ghép bằng
`ma_truong_gan_nhat` → `ma_truong` với `validate="many_to_one"`; đây là quan
hệ nhiều tin : một cơ sở. Không ghép trường và tiện ích nhiều–nhiều theo quận.

Bảng trả về có **53 cột** thuộc các nhóm: thông tin tin đã chuẩn hóa, giá và
diện tích, cờ ngoại lệ, tiện ích phòng, tiện ích OSM, điểm tích hợp, trường gần
nhất và khoảng cách, cờ điều kiện phân tích. Các trường chi tiết đã có trong
mục 1, 8 và 9; bảng dưới đây mô tả cột mới của giai đoạn 9.4.

| Trường | Kiểu; đơn vị | Ý nghĩa | Quy tắc |
|---|---|---|---|
| `ma_tin` trong processed | chuỗi; — | Mã nội bộ `TIN` và số thứ tự từ 1 trong lần xuất | Thay mã nguồn sau toàn bộ kiểm tra; không xuất `ad_id`. Mã thay đổi nếu thứ tự nguồn thay đổi. |
| `quan_huyen_truong` | chuỗi; — | Quận của trường đã chọn | Thiếu khi không chọn được trường. |
| `so_truong_dai_hoc` | số nguyên; cơ sở | Thuộc tính nguồn JSON của trường đã chọn | Thiếu khi không chọn được trường; cần xác minh ý nghĩa thuộc tính nguồn. |
| `trong_pham_vi_nghien_cuu` | boolean; — | Tin thuộc phòng trọ hoặc căn hộ/chung cư | Nhà ở giữ trong bảng với cờ false. |
| `du_dieu_kien_cau_hoi_1` | boolean; — | Trong phạm vi, có giá/m² dương và đủ ba tiêu chí tiện ích | Không yêu cầu định tuyến thành công. |
| `du_dieu_kien_cau_hoi_2` | boolean; — | Trong phạm vi, có giá/m² dương và định tuyến thành công | Không yêu cầu nhóm tiện ích xác định. |

Danh sách trắng loại `ad_id`, tiêu đề, mô tả, phường/xã, tọa độ tin, giá hiển
thị gốc và các cột khác không cần thiết. Tệp processed chỉ dùng trong phạm vi
bài tập được giảng viên cho phép; quyền công bố rộng từ chủ nguồn chưa được
xác nhận. Các khoảng cách chi tiết kết hợp quận và giá vẫn cần rà rủi ro tái
định vị trước khi chia sẻ công khai. Không gán khoảng cách 0 hoặc tiện ích 0
cho tin chưa xác định.

Kết quả GraphML thật trong tiến trình riêng: **487.172 node, 1.179.338 cạnh**;
nạp **70,41 s**, lập chỉ mục node **0,66 s**, Dijkstra đa nguồn **4,76 s**,
gán node theo lô cho 31.482 tọa độ hợp lệ **0,04 s**, hợp nhất và bổ sung đặc
trưng **12,22 s**. Tổng thời gian tiến trình khoảng **96,55 s**. RSS do chính
tiến trình đo sau nạp là **6.863 MB**, cuối quá trình **6.985 MB**; giá trị
cực đại chưa đo được vì bộ giám sát bên ngoài không trả mẫu RAM tin cậy.
Do đó không khẳng định giới hạn RAM an toàn đã được thực thi trong phép đo này.

Kết quả: 31.494 tin → **31.494 dòng × 53 cột**; **31.423** định tuyến thành
công, **53** không có đường đi, **12** thiếu tọa độ, **6** ngoài phạm vi đồ
thị, không có tin báo node quá xa. Cả **25** cơ sở được khởi tạo và được chọn
ít nhất một lần. Khoảng đường đi có P25/P50/P75/P95 là
**1.416/2.365/3.986/6.966 m**; nhỏ nhất 56,7 m, lớn nhất 29.073,7 m.
Có **4.238** tin chọn trường khác trường gần nhất Haversine;
**8.456** tin chọn trường cách chim bay trên 3 km. Những tin này chứng minh
vòng 3 km không giới hạn kết quả cuối.

Phạm vi chính có **23.026** tin phòng trọ/căn hộ; **8.007** đủ điều kiện câu
hỏi 1 và **22.899** đủ điều kiện câu hỏi 2. Hai tập điều kiện độc lập.
Tệp `data/processed/tin_dang_phan_tich.csv` có 14.312.301 byte, được Git bỏ
qua theo `.gitignore`. Kết quả này đáp ứng quy mô hơn 20.000 dòng sau hợp nhất
và có phép ghép nguồn trường bằng khóa. Dữ liệu có thời gian đăng; quyền dùng
trong bài tập được giảng viên cho phép. Điều kiện mục 3.11 về ít nhất ba trong
bốn loại khuyết tật tự nhiên **chưa được chứng minh**: mới thấy giá trị thiếu
và danh mục cần chuẩn hóa, chưa thấy trùng hoặc sai kiểu trên nguồn thật.

Nguồn tham khảo hợp nhất: `project_mau/MTH10605_Final_Project-main/src/
gia_thue_tro_tien_ich/nap.py` (left merge, kiểm tra khóa và số dòng). Đã thay
phép ghép theo quận của mẫu bằng ghép một mã trường đã chọn cho mỗi tin; không
sao chép quy tắc điền 0 cho nguồn thiếu của mẫu.

## 11. Bảng kết quả phân tích — giai đoạn 10

Nguồn duy nhất của bước này là `data/processed/tin_dang_phan_tich.csv`; không
nạp lại GraphML. Q1 hỏi mức chênh giá thuê/m² theo điểm tiện ích **đã xác
nhận** trong từng loại hình; Q2 hỏi liên hệ giữa khoảng cách đường đi và giá
thuê/m². Phương thức `BoPhanTich.tao_cac_bang()` trả tám DataFrame, không tự
ghi tệp. Các tệp dưới `ket_qua/bang/` được xuất riêng để nghiệm thu:

| Bảng | Khóa nhóm và nội dung chính | Đơn vị/giới hạn |
|---|---|---|
| `b1_tong_quan_du_lieu.csv` | Toàn bộ và từng loại hình: tổng tin, phạm vi, đủ Q1/Q2 | Số tin. |
| `b2_gia_theo_tien_ich.csv` | Loại hình × điểm/nhóm tiện ích: số tin, giá thuê TB, giá/m² TB, trung vị, độ lệch chuẩn, Q1, Q3, IQR | VND/tháng; VND/m²/tháng. Cờ nhóm dưới 30 tin. |
| `b2b_tieu_chi_tien_ich.csv` | Loại hình × từng tiêu chí A/B/C × trạng thái 0/1 đã xác nhận | Trạng thái thiếu không tự coi là 0. |
| `b3_gia_theo_khoang_cach.csv` | Loại hình × năm khoảng Dijkstra: trung vị khoảng cách và thống kê giá/m² | Khoảng cách m, biên trái thuộc nhóm mới. |
| `b4_tuong_quan.csv` | Pearson/Spearman toàn mẫu, theo loại hình, theo quận đủ mẫu; Dijkstra và Haversine tới cùng trường | Hệ số từ −1 đến 1; thiếu khi mẫu quá nhỏ/biến không đổi. |
| `b5_so_sanh_haversine_dijkstra.csv` | Trường chọn khác, chọn ngoài 3 km, chênh và tỷ số đường/chim bay, phân vị ba loại khoảng cách | Tỷ số chỉ có mẫu số Haversine tới cùng trường dương. |
| `b6_phan_tich_do_nhay.csv` | Q1 chênh trung vị điểm 3−2 và Q2 tương quan: toàn bộ so với tạm bỏ cờ ngoại lệ | Không thay đổi bảng processed. |
| `b7_do_phu_thong_tin_tien_ich.csv` | Theo loại hình: tỷ lệ đủ Q1, nhóm chưa rõ, trung vị giá/m² hai tập | Dùng đánh giá khả năng sai lệch lựa chọn. |

`tong_hop(df, theo)` cho phép nhóm theo danh sách cột bất kỳ, đếm dòng bằng
`size`; độ lệch chuẩn nhóm một dòng giữ thiếu. `tra_loi_cau_hoi(df)` trả các
giá trị vô hướng có thể ghi JSON, `None` và trạng thái rõ ràng khi thiếu dữ
liệu. Quy ước **dưới 30 tin** chỉ dùng cảnh báo khi trình bày, không phải kiểm
định thống kê. Q1 có 8.007 tin; nhóm điểm 1 của căn hộ chỉ có 2 tin và cần
đọc cùng cờ mẫu nhỏ. Không có nhóm điểm 0 được xác nhận, không tạo nhóm giả.

Kết quả Q1: phòng trọ điểm 3 có trung vị **157.500 VND/m²/tháng**, điểm 2
**140.000**, chênh **17.500 (12,5%)**. Căn hộ/chung cư điểm 3 có trung vị
**172.783**, điểm 2 **153.846**, chênh **18.937 (12,3%)**. Tỷ lệ đủ Q1 là
**33,7%** phòng trọ và **35,9%** căn hộ. Trung vị giá/m² của tập đủ và tập
chưa rõ tiện ích khác nhau; đây là dấu hiệu cần lưu ý về lựa chọn mẫu.

Kết quả Q2: 22.899 tin đủ điều kiện, Pearson giữa Dijkstra và giá/m²
**−0,0158**, Spearman **−0,2605**. Pearson riêng phòng trọ **−0,0151**,
căn hộ/chung cư **−0,0169**; Spearman tương ứng **−0,2296** và **−0,2739**.
Trung vị giá/m² của nhóm dưới 1 km cao hơn nhóm từ 5 km trở lên khoảng
**26.472 VND/m² (21,2%)** ở phòng trọ và **39.643 VND/m² (27,8%)** ở căn hộ.
Đây là liên hệ quan sát, không xác lập nguyên nhân.

Trên 31.423 tin định tuyến thành công, **4.238** tin chọn trường khác khi
so Haversine với Dijkstra; **8.456** tin chọn trường ngoài 3 km chim bay.
Trung vị tỷ số đường đi/Haversine **tới cùng trường** là **1,313**. Pearson
Haversine cùng trường trong tập Q2 là **−0,0163**, chênh **−0,0005** so với
Dijkstra; không dùng khoảng Haversine tới trường khác làm mẫu số của tỷ số.

Độ nhạy: tạm bỏ cờ ngoại lệ làm Q1 chênh trung vị phòng trọ giữ **17.500**,
căn hộ từ **18.937** thành **18.881 VND/m²**. Pearson Q2 toàn mẫu đổi từ
**−0,0158** sang **−0,2265**, Spearman từ **−0,2605** sang **−0,2670**.
Chênh Pearson lớn cho thấy kết quả tuyến tính nhạy với ngoại lệ; không suy ra
mọi điểm gắn cờ đều sai. Phân tích chỉ là thống kê mô tả và tương quan.

Nguồn mã tham khảo: `project_mau/MTH10605_Final_Project-main/src/
gia_thue_tro_tien_ich/phan_tich.py` (groupby, mean/median, phân vị và tổng
hợp theo nhóm) cùng cấu hình phân nhóm trong `cau_hinh.yaml` của project mẫu.
Đã thay tên biến và nhóm theo lược đồ processed thật, dùng hai cờ Q1/Q2 độc
lập, mốc khoảng cách 1/2/3/5 km và không tự tái tạo đặc trưng trong bước phân
tích. Các bảng hiện chỉ là số liệu tổng hợp trong phạm vi bài tập; quyền công
bố rộng từ chủ nguồn tin đăng chưa xác nhận.

## 12. Bộ biểu đồ phân tích — giai đoạn 11

Nguồn: `data/processed/tin_dang_phan_tich.csv`. Năm ảnh PNG dưới
`ket_qua/hinh/` được tạo bằng `BoVeBieuDo`, DPI và tên file lấy từ
`cau_hinh.yaml`. Hình không chứa mã tin, địa chỉ hoặc tọa độ của tin đăng.

| Hình | Biến và tập dùng | Đơn vị và cách đọc |
|---|---|---|
| `h1_gia_theo_tien_ich.png` | Q1: `loai_hinh`, `diem_tich_hop_tien_ich`, `gia_thue_m2`; số nhóm và trung vị từ `BoPhanTich.phan_tich_tien_ich` | Nghìn VND/m²/tháng; `n` là số tin mỗi nhóm. Dấu `*` cảnh báo dưới 30 tin. Chỉ hiện các điểm đã xác nhận; chênh điểm 3 so với 2 từ `tra_loi_cau_hoi`. |
| `h2_gia_theo_khoang_cach.png` | Q2: `kc_dai_hoc_duong_di_m`, `gia_thue_m2`, `loai_hinh`; mốc từ YAML | Khoảng cách km, giá nghìn VND/m²/tháng. Boxplot chỉ ẩn dấu ngoại lệ trên hình; số tin và phân vị vẫn dùng toàn bộ Q2. |
| `h3_tuong_quan_khoang_cach_gia.png` | Q2: Dijkstra và `gia_thue_m2`; Pearson/Spearman từ `BoPhanTich.tuong_quan` | Hexbin theo km và nghìn VND/m²/tháng. Trục giá hiển thị đến P99 để thấy cụm chính; ghi số tin ngoài khung và vẫn dùng toàn bộ Q2 để tính tương quan. |
| `h4_so_sanh_haversine_dijkstra.png` | Tin định tuyến thành công: `kc_dai_hoc_haversine_m` tới trường **được Dijkstra chọn** và `kc_dai_hoc_duong_di_m` tới **cùng trường** | Hai trục km; đường `y=x` để đối chiếu. Ghi tỷ lệ mã trường được chọn khác so với trường gần nhất theo Haversine. Không dùng `kc_dai_hoc_haversine_gan_nhat_m` trên trục so sánh cùng trường. |
| `h5_do_phu_tien_ich.png` | Tin trong phạm vi: nội thất, cửa sổ/ban công, chợ/cửa hàng và cờ Q1; quy tắc ba trạng thái theo `BoPhanTich` | Cột chồng 100%; mẫu số từng cột là toàn bộ tin trong phạm vi của loại hình, kể cả chưa xác định. Ghi tỷ lệ đủ Q1 riêng mỗi loại hình. |

Màu, kích thước, DPI, font dự phòng, giới hạn P99 hiển thị H3 và tên ảnh
được khai báo trong nhóm `bieu_do` của YAML. P99 ở đây **chỉ giới hạn khung
nhìn**, không lọc số liệu phân tích. Biểu đồ thể hiện liên hệ quan sát,
không chứng minh tác động nhân quả.

Nguồn tham khảo mã: `project_mau/MTH10605_Final_Project-main/src/
gia_thue_tro_tien_ich/bieu_do.py` (cách tổ chức lớp, dùng Matplotlib, nhãn
số quan sát, lưu PNG và giải phóng figure) cùng `cau_hinh.yaml` của mẫu
(DPI, kích thước và tên tệp). Lược đồ, tập Q1/Q2 và ý nghĩa các khoảng cách
đã được thay bằng định nghĩa của đồ án hiện tại.
