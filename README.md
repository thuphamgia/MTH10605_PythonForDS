# Giá thuê gần tiện ích và đại học tại TP.HCM — Nhóm 27

## Cau hoi phan tich

Đồ án phân tích giá thuê phòng trọ và căn hộ/chung cư tại TP.HCM. Đơn giá VND/m² giúp so sánh tin có diện tích khác nhau. Hai câu hỏi đã chốt:

1. Giá thuê/m² thay đổi thế nào theo mức tích hợp tiện ích được xác nhận, xét riêng phòng trọ và căn hộ/chung cư?
2. Khoảng cách đường đi tới cơ sở đại học gần nhất liên hệ thế nào với giá thuê/m²?

Mức tiện ích xét nội thất cơ bản, cửa sổ/ban công và chợ/cửa hàng gần tin. Khoảng cách đường đi lấy trên mạng đi bộ OSM; Haversine dùng để đối chiếu. Kết quả là mô tả/tương quan, không chứng minh nhân quả.

## Nguon du lieu

Số liệu lấy từ tệp hiện có, báo cáo crawl, `cau_hinh.yaml` và `ket_qua/tom_tat.json`; MB là 1.000.000 byte.

| Nguồn | URL và thời điểm có bằng chứng | Định dạng, dung lượng, quy mô | Đường dẫn tương đối và vai trò |
|---|---|---|---|
| Tin đăng Nhà Tốt/Chợ Tốt | [API danh sách tin](https://gateway.chotot.com/v1/public/ad-listing); tên tệp ghi 2026-12-01 07:07:52, múi giờ chưa xác nhận | CSV, 24,85 MB; 31.494 dòng × 21 cột | `data/raw/gia_tro/tin_dang_thue_tro_20261201_070752.csv`; giá, diện tích, loại hình, mô tả và vị trí |
| 25 cơ sở đại học | [OpenStreetMap](https://www.openstreetmap.org/) qua [Overpass](https://overpass-api.de/api/interpreter); OSM base 2026-11-30 18:47:06 UTC | JSON, 5.440 byte; 25 dòng × 6 trường | `data/external/truong_dai_hoc_toa_do.json`; đích đến của bài toán khoảng cách |
| Tiện ích | OSM qua Overpass; OSM base 2026-11-30 18:46:03 UTC | JSON, 1,32 MB; 3.294 điểm × 12 trường | `data/external/tien_ich_xung_quanh.json`; tiện ích quanh tin bán kính 500 m |
| Ranh giới hành chính | OSM qua Overpass; truy vấn lịch sử 2025-05-01 00:00 UTC | JSON dạng `elements`, 9,38 MB; notebook crawl dùng phạm vi 22 quận/huyện | `data/external/ranh_gioi_quan_2025.json`; đối chiếu EDA, không nạp trực tiếp trong pipeline chính |
| Mạng đường đi bộ | OSM qua OSMnx; metadata ghi tải 2026-11-30 19:12:49 UTC | GraphML, 521,17 MB; 487.172 node, 1.179.338 cạnh; EPSG:4326 | `data/external/mang_luoi_duong.graphml`; định tuyến theo `length` |

Đặt các nguồn vào đúng đường dẫn `duong_dan` trong YAML. Quy trình lấy nguồn được ghi tại notebook `0.1`, `0.2` và `0.3`; pipeline chính chỉ đọc tệp cục bộ và không crawl lại. `data/external/thong_tin_quan_huyen.csv` đang thiếu nhưng là nguồn tùy chọn. Không tạo bảng giả để thay thế.

Giảng viên cho phép dùng tin đăng **trong bài tập**; chưa có bằng chứng về quyền công bố/tái phân phối dữ liệu Nhà Tốt/Chợ Tốt. Dữ liệu nguồn và kết quả chi tiết được Git bỏ qua; không công bố tiêu đề, mô tả, địa chỉ, mã tin nguồn hay tọa độ từng phòng. Dữ liệu OSM cần ghi công tác giả và tuân thủ [ODbL](https://www.openstreetmap.org/copyright). Nhóm tham khảo cách trình bày README, khảo sát, từ khóa tiện ích và quy tắc xử lý từ project mẫu của môn học, rồi điều chỉnh cho lược đồ và kết quả hiện tại. Xem [từ điển dữ liệu](tai_lieu/tu_dien_du_lieu.md).

Điều kiện mục 3.11 của đề bài:

| Điều kiện | Trạng thái, căn cứ |
|---|---|
| Nhiều nguồn độc lập | Đạt: tin đăng, OSM tiện ích, trường và mạng đường. |
| Tệp nguồn ≥ 5 MB | Đạt: CSV 24,85 MB. |
| ≥ 20.000 dòng sau hợp nhất | Đạt: processed 31.494 dòng. |
| Ít nhất 3 trong 4 khuyết tật tự nhiên | **Chưa chứng minh**: đã thấy thiếu và danh mục chưa thống nhất; không có mã tin trùng, chưa thấy lỗi chuyển kiểu số. Epoch mili giây là biểu diễn nguồn, không tự tính là lỗi. |
| Không lộ thông tin định danh trong đầu ra | Đã kiểm tra đầu ra tổng hợp/notebook; quyền công bố dữ liệu nguồn vẫn chưa xác nhận. |

## Cach chay

Lệnh PowerShell dùng Python 3.14.5, phiên bản đã kiểm thử. Sau khi clone, đặt dữ liệu nguồn theo bảng trên rồi chạy:

```powershell
git clone https://github.com/thuphamgia/MTH10605_PythonForDS.git
cd MTH10605_PythonForDS
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:PYTHONPATH = 'src'
python -m pytest -q
python chay.py --giai-doan tat-ca --cau-hinh cau_hinh.yaml
```

Nếu PowerShell chặn kích hoạt môi trường, dùng `.\.venv\Scripts\python.exe` thay `python`. Chạy riêng từng giai đoạn; `phan-tich` và `bieu-do` cần bảng processed do `lam-sach` tạo:

```powershell
python chay.py --giai-doan nap --cau-hinh cau_hinh.yaml
python chay.py --giai-doan lam-sach --cau-hinh cau_hinh.yaml
python chay.py --giai-doan phan-tich --cau-hinh cau_hinh.yaml
python chay.py --giai-doan bieu-do --cau-hinh cau_hinh.yaml
```

## Cau truc thu muc

```text
MTH10605_PythonForDS/
├── cau_hinh.yaml                 # Nguồn và quy tắc
├── chay.py                       # CLI điều phối
├── requirements.txt
├── README.md
├── PHAN_CONG.md
├── data/
│   ├── raw/gia_tro/             # Tin đăng nguồn
│   ├── external/                # OSM: trường, tiện ích, ranh giới, GraphML
│   ├── interim/                 # Kết quả trung gian
│   └── processed/               # tin_dang_phan_tich.csv
├── src/campus_rent/             # Các mô-đun OOP
├── notebooks/                   # Crawl và EDA 1.0
├── tests/                       # Kiểm thử pytest
├── ket_qua/
│   ├── bang/                    # Tám bảng CSV
│   ├── hinh/                    # Năm PNG
│   ├── tom_tat.json
│   └── nhat_ky.log
└── tai_lieu/                   # Từ điển dữ liệu
```

`raw` và `external` là đầu vào; `interim` và `processed` là sản phẩm tiền xử lý. `ket_qua/` chứa kết quả do pipeline tạo, được Git bỏ qua. Chạy pipeline để tạo và xem năm biểu đồ trên máy của mình.

## Danh sach lop

| Tên lớp | Tệp chứa lớp | Trách nhiệm |
|---|---|---|
| `LoiDuLieu`, `NguonDuLieu`, `BoTinhKhoangCach` | `src/campus_rent/lop_co_so.py` | Ngoại lệ và hai giao diện trừu tượng. |
| `CauHinh` | `src/campus_rent/cau_hinh.py` | Đọc, kiểm tra và cung cấp cấu hình YAML. |
| `DieuPhoiDuongOng` | `chay.py` | Điều phối lệnh nạp, làm sạch, phân tích và biểu đồ; ghi tóm tắt, nhật ký. |
| `NguonCSV`, `NguonJSON`, `NguonGraphML`, `BoNapDuLieu` | `src/campus_rent/nap.py` | Nạp từng nguồn và điều phối nguồn qua composition. |
| `BoLamSach`, `KhoangCachHaversine`, `KhoangCachDijkstra` | `src/campus_rent/lam_sach.py` | Chuẩn hóa tin và tính hai loại khoảng cách. |
| `BoTimTruongGanNhat`, `BoTrichXuatTienIch`, `BoTinhTienIchXungQuanh`, `BoHopNhatDuLieu` | `src/campus_rent/lam_sach.py` | Tạo đặc trưng và hợp nhất một dòng/mã tin. |
| `BoPhanTich` | `src/campus_rent/phan_tich.py` | Tổng hợp Q1, Q2, độ nhạy và độ phủ. |
| `BoVeBieuDo` | `src/campus_rent/bieu_do.py` | Tạo năm biểu đồ. |

Ba lớp nguồn kế thừa `NguonDuLieu`; Haversine/Dijkstra kế thừa `BoTinhKhoangCach`. Hai lớp cơ sở dùng `ABC` và `abstractmethod`; đa hình qua `nap()` và `tinh()`. `BoNapDuLieu` nhận các đối tượng nguồn qua constructor. Mã còn dùng `property`, `staticmethod`, `__repr__` và `__len__`.

```mermaid
flowchart LR
    A[CSV + JSON + GraphML] --> B[Nạp]
    B --> C[Làm sạch và tạo đặc trưng]
    C --> D[Processed: một dòng / mã tin]
    D --> E[Phân tích Q1, Q2]
    E --> F[Tám bảng + năm biểu đồ + tóm tắt]
```

## Quyet dinh lam sach du lieu

Quy tắc lấy từ EDA 1.0, YAML và `BoLamSach`; kiểm tra dự phòng không được tính là lỗi đã quan sát.

| Khuyết tật gặp phải | Cách xử lý | Lý do chọn cách xử lý |
|---|---|---|
| 37.927 ô thiếu/rỗng ở CSV nguồn | Loại dòng thiếu `ma_tin`; cột khác giữ thiếu và ghi trạng thái dùng được theo câu hỏi. Không điền trung bình cho giá, diện tích, tọa độ. | Tránh bỏ tin vì thiếu thuộc tính phụ hoặc tạo giá trị giả. |
| Không có `ma_tin` trùng hiện tại | Dự phòng: giữ bản đầu tiên theo `ma_tin`, báo cáo trùng toàn dòng. | Giữ khóa duy nhất nếu nguồn thay đổi. |
| Không thấy ô số không chuyển được; `ngay_dang` là epoch ms | Chuyển số có kiểm tra; đổi epoch ms sang datetime UTC. | Epoch ms là định dạng nguồn, không là lỗi kiểu. |
| 22 địa danh cần thống nhất | Ánh xạ nhãn đã đối chiếu trong YAML; nhãn lạ giữ để rà soát. Chuẩn hóa loại hình theo bảng ánh xạ. | Tránh ghép sai hoặc tự đặt nhãn. |
| Giá/diện tích ≤ 0 hoặc ngoài phân phối | Chỉ tính giá/m² khi cả hai dương; đánh dấu P01–P99/IQR theo loại hình, không tự xóa. | Chưa có trần nghiệp vụ chung; phân phối khác theo loại hình. |
| Tọa độ thiếu/ngoài miền | Kiểm tra miền vĩ/kinh độ; giữ thiếu và trạng thái, đánh dấu ngoài TP.HCM. | Không suy diễn vị trí hoặc thay bằng trung bình. |
| Nội thất/mô tả chưa đủ bằng chứng | Chỉ xác nhận tiện ích khi mã/văn bản phù hợp; phủ định/mâu thuẫn là `chưa xác định`. | Thiếu thông tin không có nghĩa là không có tiện ích. |

## Ket qua chinh

Lần chạy từ nguồn cục bộ tạo processed **31.494 × 53**, tám CSV thống kê, năm PNG 200 DPI, `tom_tat.json` và `nhat_ky.log`. Phạm vi hai loại hình chính có **23.026** tin; Q1 dùng **8.007**, Q2 dùng **22.899**. Hai tập điều kiện được xét riêng.

| Kết quả | Số liệu hiện tại |
|---|---|
| Q1: mức tiện ích 3/3 so với 2/3 | Chênh trung vị **17.500 VND/m² (12,5%)** ở phòng trọ; **18.937 VND/m² (12,31%)** ở căn hộ. |
| Q2: đường đi và giá/m² | Pearson **−0,0158**, Spearman **−0,2605** trên 22.899 tin; không suy diễn nhân quả. |
| Haversine và Dijkstra | **4.238/31.423 (13,49%)** tin chọn trường khác; **8.456 (26,91%)** chọn trường ngoài bán kính Haversine khảo sát 3 km; tỷ số trung vị đường đi/chim bay cùng trường **1,313**. |
| Độ phủ tiện ích Q1 | Đủ xác nhận **3.885/11.537 (33,67%)** phòng trọ và **4.122/11.489 (35,88%)** căn hộ. Phần còn lại chưa đủ thông tin. |
| Độ nhạy khi bỏ cờ ngoại lệ | Chênh Q1 phòng trọ vẫn **17.500 VND/m²**, căn hộ **18.881 VND/m²**; Pearson Q2 đổi từ **−0,0158** thành **−0,2265**. |
| Định tuyến | **31.423/31.494** tin có kết quả đường đi; 71 tin còn lại không có kết quả trong lượt chạy. |

GraphML được đọc bằng XML streaming; **Multi-source Dijkstra trên đồ thị đảo** tìm trường gần nhất trên toàn mạng. Lần chạy hoàn chỉnh mất **92,533 giây**, RSS cực đại ghi nhận **1,33 GB**; 109/109 pytest đạt. Lần đọc cũ bị dừng ở RSS **6,17 GB**; đây không phải hai benchmark hoàn chỉnh tương đương. Kết quả phụ thuộc độ đầy đủ của mô tả, độ chính xác tọa độ, mạng OSM và thời điểm thu thập.

## Moi truong

Đã thử trên **Windows 11**, **Python 3.14.5**. Thư viện chính theo `requirements.txt`: pandas 3.1.1, NumPy 2.5.5, OSMnx 2.2.0, NetworkX 3.7, Matplotlib 3.11.2, PyYAML 6.0.4, pytest 9.2.0 và psutil 7.2.2. Lần chạy đo trên môi trường hiện tại: **92,533 giây**, RSS cực đại **1,33 GB**. Chưa xác lập mức RAM tối thiểu cho máy khác.
