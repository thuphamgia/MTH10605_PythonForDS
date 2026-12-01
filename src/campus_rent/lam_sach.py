"""Làm sạch tin đăng theo EDA và YAML; tham khảo lam_sach.py của project mẫu."""

import heapq
import re
import time
import unicodedata
from collections.abc import Hashable
from math import cos, inf, isfinite, radians

import networkx as nx
import numpy as np
import pandas as pd
from pyproj import CRS, Transformer
from pyproj.exceptions import CRSError
from scipy.spatial import cKDTree

from .cau_hinh import CauHinh
from .lop_co_so import BoTinhKhoangCach, LoiDuLieu


class BoLamSach:
    """Làm sạch bản sao tin đăng, giữ báo cáo số dòng theo từng nguyên nhân."""

    def __init__(self, cau_hinh: CauHinh | None = None) -> None:
        """Nhận cấu hình mà không nạp dữ liệu nguồn."""
        self.cau_hinh = cau_hinh if cau_hinh is not None else CauHinh()
        self.bao_cao: dict[str, int] = {}

    def kiem_tra_cot(self, df: pd.DataFrame) -> None:
        """Kiểm tra kiểu bảng và các cột tối thiểu để làm sạch."""
        if not isinstance(df, pd.DataFrame):
            raise LoiDuLieu("Làm sạch tin đăng cần pandas DataFrame")
        thieu = set(self.cau_hinh.lay("lam_sach", "cot_bat_buoc")) - set(df.columns)
        if thieu:
            raise LoiDuLieu(f"Tin đăng thiếu cột bắt buộc: {', '.join(sorted(thieu))}")

    @staticmethod
    def xu_ly_gia_tri_thieu(df: pd.DataFrame) -> pd.DataFrame:
        """Đổi chuỗi trắng thành NA, giữ NA của các thuộc tính phụ."""
        ket_qua = df.copy(deep=True)
        for cot in ket_qua.select_dtypes(include=["object", "string"]).columns:
            ket_qua[cot] = ket_qua[cot].replace(r"^\s*$", pd.NA, regex=True)
        return ket_qua

    def xu_ly_ban_ghi_trung(self, df: pd.DataFrame) -> pd.DataFrame:
        """Giữ dòng đầu cho mỗi mã tin; báo cáo trùng toàn dòng riêng."""
        self.bao_cao["trung_toan_dong"] = int(df.duplicated().sum())
        trung = df["ma_tin"].duplicated(keep="first")
        self.bao_cao["loai_trung_ma"] = int(trung.sum())
        return df.loc[~trung].copy()

    def chuan_hoa_kieu_so(self, df: pd.DataFrame) -> pd.DataFrame:
        """Đổi số theo lược đồ, đếm ô không chuyển được; không suy đoán đơn vị."""
        ket_qua = df.copy(deep=True)
        so_sai = 0
        for cot in self.cau_hinh.lay("lam_sach", "kieu_so"):
            if cot not in ket_qua:
                continue
            goc = ket_qua[cot]
            so = pd.to_numeric(goc, errors="coerce")
            so_sai += int((goc.notna() & so.isna()).sum())
            ket_qua[cot] = so.replace([np.inf, -np.inf], np.nan)
        self.bao_cao["o_so_sai_kieu"] = so_sai
        return ket_qua

    def chuan_hoa_ngay_dang(self, df: pd.DataFrame) -> pd.DataFrame:
        """Đổi epoch mili giây thành datetime UTC; epoch hợp lệ không là lỗi kiểu."""
        ket_qua = df.copy(deep=True)
        goc = ket_qua["ngay_dang"]
        ngay = pd.to_datetime(pd.to_numeric(goc, errors="coerce"), unit="ms",
                              utc=True, errors="coerce")
        self.bao_cao["ngay_khong_chuyen_duoc"] = int((goc.notna() & ngay.isna()).sum())
        ket_qua["ngay_dang"] = ngay
        return ket_qua

    def chuan_hoa_danh_muc(self, df: pd.DataFrame) -> pd.DataFrame:
        """Ánh xạ nhãn đã đối chiếu; giữ nhãn chưa biết để rà soát."""
        ket_qua = df.copy(deep=True)
        so_doi = 0
        for cot in ("quan_huyen", "loai_hinh"):
            goc = ket_qua[cot]
            moi = goc.map(self.cau_hinh.lay("chuan_hoa", cot)).fillna(goc)
            so_doi += int((goc.notna() & moi.ne(goc)).sum())
            ket_qua[cot] = moi
        self.bao_cao["o_danh_muc_doi"] = so_doi
        return ket_qua

    def kiem_tra_gia_dien_tich(self, df: pd.DataFrame) -> pd.DataFrame:
        """Đặt NA cho số không dương; chỉ đánh dấu ngoài P01–P99 theo loại hình."""
        ket_qua = df.copy(deep=True)
        phan_vi = self.cau_hinh.lay("lam_sach", "ngoai_le")
        for cot in ("gia_thue_vnd", "dien_tich_m2"):
            moc = self.cau_hinh.lay("lam_sach", cot)
            so = ket_qua[cot]
            sai = so.notna() & ((so <= moc["min"]) | ~np.isfinite(so))
            if moc["max"] is not None:
                sai |= so.notna() & so.gt(moc["max"])
            self.bao_cao[f"{cot}_khong_hop_le"] = int(sai.sum())
            ket_qua.loc[sai, cot] = np.nan
            nhom = ket_qua.groupby("loai_hinh", dropna=False)[cot]
            duoi = nhom.transform(lambda s: s.quantile(phan_vi["phan_vi_duoi"]))
            tren = nhom.transform(lambda s: s.quantile(phan_vi["phan_vi_tren"]))
            ket_qua[f"{cot}_ngoai_le_p01_p99"] = (
                ket_qua[cot].notna() & ((ket_qua[cot] < duoi) | (ket_qua[cot] > tren))
            )
        return ket_qua

    def kiem_tra_toa_do(self, df: pd.DataFrame) -> pd.DataFrame:
        """Đặt NA cho cặp sai miền lat/lon; không tự điền vị trí."""
        ket_qua = df.copy(deep=True)
        if not {"latitude", "longitude"}.issubset(ket_qua.columns):
            self.bao_cao["cap_toa_do_khong_hop_le"] = 0
            return ket_qua
        lat, lon = ket_qua["latitude"], ket_qua["longitude"]
        sai = (lat.notna() & ~lat.between(-90, 90)) | (
            lon.notna() & ~lon.between(-180, 180)
        )
        self.bao_cao["cap_toa_do_khong_hop_le"] = int(sai.sum())
        ket_qua.loc[sai, ["latitude", "longitude"]] = np.nan
        return ket_qua

    @staticmethod
    def tao_gia_thue_m2(df: pd.DataFrame) -> pd.DataFrame:
        """Tạo đơn giá VND/m²/tháng khi giá và diện tích hợp lệ."""
        ket_qua = df.copy(deep=True)
        ket_qua["gia_thue_m2"] = ket_qua["gia_thue_vnd"] / ket_qua["dien_tich_m2"]
        return ket_qua

    def lam_sach(self, df: pd.DataFrame) -> pd.DataFrame:
        """Chạy tuần tự các bước trên bản sao, lưu số dòng bị loại theo nguyên nhân."""
        self.kiem_tra_cot(df)
        self.bao_cao = {"so_dong_truoc": len(df)}
        ket_qua = self.xu_ly_gia_tri_thieu(df)
        thieu_ma = ket_qua["ma_tin"].isna()
        self.bao_cao["loai_thieu_ma_tin"] = int(thieu_ma.sum())
        ket_qua = ket_qua.loc[~thieu_ma].copy()
        ket_qua = self.xu_ly_ban_ghi_trung(ket_qua)
        ket_qua = self.chuan_hoa_kieu_so(ket_qua)
        ket_qua = self.chuan_hoa_ngay_dang(ket_qua)
        ket_qua = self.chuan_hoa_danh_muc(ket_qua)
        ket_qua = self.kiem_tra_gia_dien_tich(ket_qua)
        ket_qua = self.kiem_tra_toa_do(ket_qua)
        ket_qua = self.tao_gia_thue_m2(ket_qua)
        self.bao_cao["so_dong_sau"] = len(ket_qua)
        self.bao_cao["khong_dung_duoc_gia_m2"] = int(ket_qua["gia_thue_m2"].isna().sum())
        self.bao_cao["khong_dung_duoc_theo_quan"] = int(ket_qua["quan_huyen"].isna().sum())
        self.bao_cao["khong_dung_duoc_theo_ngay"] = int(ket_qua["ngay_dang"].isna().sum())
        if "mo_ta" in ket_qua:
            self.bao_cao["khong_dung_duoc_mo_ta"] = int(ket_qua["mo_ta"].isna().sum())
        if {"latitude", "longitude"}.issubset(ket_qua.columns):
            self.bao_cao["khong_dung_duoc_khoang_cach"] = int(
                ket_qua[["latitude", "longitude"]].isna().any(axis=1).sum()
            )
        return ket_qua

    def thong_ke(self, truoc: pd.DataFrame, sau: pd.DataFrame) -> dict[str, int]:
        """Đếm lỗi nguồn: ô thiếu, dòng trùng, ô sai kiểu, ô danh mục cần đổi.

        Bỏ dòng trùng/thiếu mã khỏi ba phép đếm theo ô để không tính lặp.
        ``sau`` được kiểm tra lược đồ; đây là số lỗi đã gặp, không phải chênh
        lệch số NA vì NA hợp lệ của thuộc tính phụ vẫn được giữ lại.
        """
        self.kiem_tra_cot(truoc)
        self.kiem_tra_cot(sau)
        goc = self.xu_ly_gia_tri_thieu(truoc)
        hop_le = goc["ma_tin"].notna() & ~goc["ma_tin"].duplicated()
        giu = goc.loc[hop_le]
        so_thieu = int(giu.isna().sum().sum()) + int(goc["ma_tin"].isna().sum())
        so_trung = int((goc["ma_tin"].notna() & goc["ma_tin"].duplicated()).sum())
        so_kieu = 0
        for cot in self.cau_hinh.lay("lam_sach", "kieu_so"):
            if cot in giu:
                chuyen = pd.to_numeric(giu[cot], errors="coerce")
                so_kieu += int((giu[cot].notna() & chuyen.isna()).sum())
        ngay = pd.to_datetime(pd.to_numeric(giu["ngay_dang"], errors="coerce"),
                              unit="ms", utc=True, errors="coerce")
        so_kieu += int((giu["ngay_dang"].notna() & ngay.isna()).sum())
        so_danh_muc = 0
        for cot in ("quan_huyen", "loai_hinh"):
            moi = giu[cot].map(self.cau_hinh.lay("chuan_hoa", cot))
            so_danh_muc += int((giu[cot].notna() & moi.notna() & giu[cot].ne(moi)).sum())
        return {"gia_tri_thieu": so_thieu, "ban_ghi_trung": so_trung,
                "kieu_sai": so_kieu, "danh_muc_chuan_hoa": so_danh_muc}


class KhoangCachHaversine(BoTinhKhoangCach):
    """Khoảng cách đường chim bay, mét, theo công thức từ project mẫu/nap.py."""

    @staticmethod
    def tinh_mang(
        lat1: np.ndarray, lon1: np.ndarray, lat2: np.ndarray, lon2: np.ndarray
    ) -> np.ndarray:
        """Tính Haversine theo broadcasting NumPy cho các cặp tọa độ hợp lệ."""
        if any(np.asarray(x).dtype.kind == "b" for x in (lat1, lon1, lat2, lon2)):
            raise LoiDuLieu("Haversine: tọa độ kiểu boolean không hợp lệ")
        a1, o1, a2, o2 = (np.asarray(x, dtype=float) for x in (lat1, lon1, lat2, lon2))
        if (not all(np.isfinite(x).all() for x in (a1, o1, a2, o2))
                or np.any(np.abs(a1) > 90) or np.any(np.abs(a2) > 90)
                or np.any(np.abs(o1) > 180) or np.any(np.abs(o2) > 180)):
            raise LoiDuLieu("Haversine: tọa độ thiếu hoặc ngoài miền hợp lệ")
        phi1, lam1, phi2, lam2 = map(np.radians, (a1, o1, a2, o2))
        delta_phi = phi2 - phi1
        delta_lam = lam2 - lam1
        a = (np.sin(delta_phi / 2) ** 2
             + np.cos(phi1) * np.cos(phi2) * np.sin(delta_lam / 2) ** 2)
        return 2 * 6_371_000 * np.arcsin(np.sqrt(np.clip(a, 0, 1)))

    def tinh(
        self, diem_dau: tuple[float, float], diem_cuoi: tuple[float, float]
    ) -> float:
        """Trả khoảng cách mét giữa hai cặp (vĩ độ, kinh độ); sai tọa độ báo lỗi."""
        if not self.kiem_tra_toa_do(diem_dau) or not self.kiem_tra_toa_do(diem_cuoi):
            raise LoiDuLieu("Haversine: tọa độ đầu hoặc cuối không hợp lệ")
        return float(self.tinh_mang(*diem_dau, *diem_cuoi))


class KhoangCachDijkstra(BoTinhKhoangCach):
    """Định tuyến offline trên đồ thị đã nạp, có tính khoảng cách nối node."""

    def __init__(self, do_thi: nx.Graph, cau_hinh: CauHinh | None = None) -> None:
        """Lập chỉ mục node theo CRS; không đọc GraphML trong constructor."""
        if not isinstance(do_thi, nx.Graph) or not do_thi.number_of_nodes():
            raise LoiDuLieu("Dijkstra: đồ thị cần node và thuộc giao diện NetworkX")
        self.do_thi = do_thi
        self.cau_hinh = cau_hinh if cau_hinh is not None else CauHinh()
        self.haversine = KhoangCachHaversine()
        try:
            self.crs = CRS.from_user_input(do_thi.graph["crs"])
        except (KeyError, ValueError, TypeError, CRSError) as loi:
            raise LoiDuLieu(f"Dijkstra: CRS đồ thị không hợp lệ: {loi}") from loi
        self._ma_node = list(do_thi.nodes)
        try:
            x = np.array([do_thi.nodes[n]["x"] for n in self._ma_node], dtype=float)
            y = np.array([do_thi.nodes[n]["y"] for n in self._ma_node], dtype=float)
        except (KeyError, ValueError, TypeError) as loi:
            raise LoiDuLieu(f"Dijkstra: node thiếu x/y hợp lệ: {loi}") from loi
        if not (np.isfinite(x).all() and np.isfinite(y).all()):
            raise LoiDuLieu("Dijkstra: tọa độ node không hữu hạn")
        if self.crs.is_geographic:
            self._lon, self._lat = x, y
            self._xy_projected = False
            self._tree = cKDTree(self._diem_cau(y, x))
        else:
            self._lon, self._lat = Transformer.from_crs(
                self.crs, "EPSG:4326", always_xy=True
            ).transform(x, y)
            self._xy_projected = True
            self._tree = cKDTree(np.column_stack((x, y)))
            self._transformer = Transformer.from_crs(
                "EPSG:4326", self.crs, always_xy=True
            )
        if (not np.isfinite(self._lat).all() or not np.isfinite(self._lon).all()
                or np.any(np.abs(self._lat) > 90) or np.any(np.abs(self._lon) > 180)):
            raise LoiDuLieu("Dijkstra: tọa độ node ngoài miền WGS84")
        self._lat_min, self._lat_max = float(min(self._lat)), float(max(self._lat))
        self._lon_min, self._lon_max = float(min(self._lon)), float(max(self._lon))
        self._ket_qua_da_nguon: dict[Hashable, tuple[float, str]] = {}
        self._noi_truong: dict[str, float] = {}

    @staticmethod
    def _diem_cau(lat: np.ndarray, lon: np.ndarray) -> np.ndarray:
        """Đổi WGS84 sang mặt cầu đơn vị để tìm node gần nhất bằng cKDTree."""
        phi, lam = np.radians(lat), np.radians(lon)
        return np.column_stack((np.cos(phi) * np.cos(lam),
                                np.cos(phi) * np.sin(lam), np.sin(phi)))

    def trong_pham_vi(self, diem: tuple[float, float]) -> bool:
        """Kiểm tra hộp bao node cộng biên nối tối đa; không phải kiểm tra đa giác."""
        if not self.kiem_tra_toa_do(diem):
            return False
        lat, lon = diem
        bien = self.cau_hinh.lay("khoang_cach", "nguong_noi_node_m")
        bien_lat = bien / 111_000
        bien_lon = bien / (111_000 * max(cos(radians(lat)), 0.01))
        return (self._lat_min - bien_lat <= lat <= self._lat_max + bien_lat
                and self._lon_min - bien_lon <= lon <= self._lon_max + bien_lon)

    def gan_node_mang(
        self, lat: np.ndarray, lon: np.ndarray
    ) -> tuple[list[Hashable], np.ndarray]:
        """Ánh xạ nhiều tọa độ sang node gần nhất và khoảng nối mét theo CRS."""
        if any(np.asarray(x).dtype.kind == "b" for x in (lat, lon)):
            raise LoiDuLieu("Dijkstra: tọa độ kiểu boolean không hợp lệ")
        a, o = np.asarray(lat, dtype=float), np.asarray(lon, dtype=float)
        if a.ndim != 1 or o.ndim != 1 or len(a) != len(o):
            raise LoiDuLieu("Dijkstra: mảng lat/lon phải một chiều và cùng độ dài")
        if not len(a):
            return [], np.array([], dtype=float)
        if (not np.isfinite(a).all() or not np.isfinite(o).all()
                or np.any(np.abs(a) > 90) or np.any(np.abs(o) > 180)):
            raise LoiDuLieu("Dijkstra: tọa độ đầu vào không hợp lệ")
        if self._xy_projected:
            x, y = self._transformer.transform(o, a)
            diem_tree = np.column_stack((x, y))
        else:
            diem_tree = self._diem_cau(a, o)
        _, vi_tri = self._tree.query(diem_tree, k=1)
        vi_tri = np.asarray(vi_tri, dtype=int)
        noi = self.haversine.tinh_mang(a, o, self._lat[vi_tri], self._lon[vi_tri])
        return [self._ma_node[i] for i in vi_tri], np.asarray(noi, dtype=float)

    @staticmethod
    def _do_dai_canh(canh: dict, da_canh: bool) -> float:
        """Lấy length nhỏ nhất giữa các cạnh song song, báo lỗi khi thiếu/sai."""
        try:
            do_dai = (min(float(data["length"]) for data in canh.values())
                      if da_canh else float(canh["length"]))
        except (KeyError, ValueError, TypeError) as loi:
            raise LoiDuLieu(f"Dijkstra: cạnh thiếu hoặc sai length: {loi}") from loi
        if not isfinite(do_dai) or do_dai < 0:
            raise LoiDuLieu("Dijkstra: cạnh có length không hữu hạn hoặc âm")
        return do_dai

    def tinh(
        self, diem_dau: tuple[float, float], diem_cuoi: tuple[float, float]
    ) -> float:
        """Trả đường đi + hai đoạn nối; không có đường đi trả vô cực."""
        if not self.kiem_tra_toa_do(diem_dau) or not self.kiem_tra_toa_do(diem_cuoi):
            raise LoiDuLieu("Dijkstra: tọa độ đầu hoặc cuối không hợp lệ")
        if not self.trong_pham_vi(diem_dau) or not self.trong_pham_vi(diem_cuoi):
            return inf
        nodes, noi = self.gan_node_mang(
            np.array([diem_dau[0], diem_cuoi[0]]),
            np.array([diem_dau[1], diem_cuoi[1]]),
        )
        if np.any(noi > self.cau_hinh.lay("khoang_cach", "nguong_noi_node_m")):
            return inf
        try:
            duong = nx.shortest_path_length(
                self.do_thi, nodes[0], nodes[1],
                weight=lambda _u, _v, canh: self._do_dai_canh(
                    canh, self.do_thi.is_multigraph()
                ),
                method="dijkstra",
            )
        except nx.NetworkXNoPath:
            return inf
        return float(noi[0] + duong + noi[1])

    def tinh_da_nguon(
        self, truong: dict[str, tuple[float, float]]
    ) -> dict[Hashable, tuple[float, str]]:
        """Đảo chiều đồ thị có hướng; lưu khoảng cách và mã trường, không lưu đường."""
        nguong = self.cau_hinh.lay("khoang_cach", "nguong_noi_node_m")
        heap: list[tuple[float, str, int, Hashable]] = []
        ket_qua: dict[Hashable, tuple[float, str]] = {}
        self._noi_truong = {}
        so_thu_tu = 0
        for ma in sorted(truong):
            diem = truong[ma]
            if not self.trong_pham_vi(diem):
                continue
            nodes, noi = self.gan_node_mang(np.array([diem[0]]), np.array([diem[1]]))
            if noi[0] > nguong:
                continue
            self._noi_truong[ma] = float(noi[0])
            gia_tri = (float(noi[0]), ma)
            if nodes[0] not in ket_qua or gia_tri < ket_qua[nodes[0]]:
                ket_qua[nodes[0]] = gia_tri
                heapq.heappush(heap, (*gia_tri, so_thu_tu, nodes[0]))
                so_thu_tu += 1
        do_thi_dao = self.do_thi.reverse(copy=False) if self.do_thi.is_directed() else self.do_thi
        while heap:
            kc, ma, _, node = heapq.heappop(heap)
            if ket_qua.get(node) != (kc, ma):
                continue
            for node_ke, canh in do_thi_dao.adj[node].items():
                do_dai = self._do_dai_canh(canh, do_thi_dao.is_multigraph())
                gia_tri = (kc + do_dai, ma)
                if node_ke not in ket_qua or gia_tri < ket_qua[node_ke]:
                    ket_qua[node_ke] = gia_tri
                    heapq.heappush(heap, (*gia_tri, so_thu_tu, node_ke))
                    so_thu_tu += 1
        self._ket_qua_da_nguon = ket_qua
        return ket_qua


class BoTimTruongGanNhat:
    """Ghép đặc trưng trường gần nhất bằng Haversine và Dijkstra đa nguồn."""

    def __init__(
        self, truong: pd.DataFrame, haversine: KhoangCachHaversine,
        dijkstra: KhoangCachDijkstra, cau_hinh: CauHinh | None = None,
    ) -> None:
        """Nhận bảng trường và hai bộ tính khoảng cách; chưa chạy định tuyến."""
        can = {"ma_truong", "ten_truong", "latitude", "longitude"}
        if not isinstance(truong, pd.DataFrame) or not can.issubset(truong.columns):
            raise LoiDuLieu(f"Bảng trường thiếu cột: {', '.join(sorted(can))}")
        if not isinstance(haversine, KhoangCachHaversine):
            raise LoiDuLieu("Cần KhoangCachHaversine")
        if not isinstance(dijkstra, KhoangCachDijkstra):
            raise LoiDuLieu("Cần KhoangCachDijkstra")
        self.cau_hinh = cau_hinh if cau_hinh is not None else CauHinh()
        self.haversine = haversine
        self.dijkstra = dijkstra
        bang = truong.copy(deep=True)
        if bang["ma_truong"].isna().any() or bang["ma_truong"].duplicated().any():
            raise LoiDuLieu("Bảng trường thiếu hoặc trùng ma_truong")
        bang["latitude"] = pd.to_numeric(bang["latitude"], errors="coerce")
        bang["longitude"] = pd.to_numeric(bang["longitude"], errors="coerce")
        hop_le = (bang["latitude"].between(-90, 90)
                  & bang["longitude"].between(-180, 180))
        self.so_truong_toa_do_sai = int((~hop_le).sum())
        self._truong = bang.loc[hop_le].sort_values("ma_truong").reset_index(drop=True)
        if self._truong.empty:
            raise LoiDuLieu("Bảng trường không có tọa độ hợp lệ")
        self._ma = self._truong["ma_truong"].astype(str).to_numpy()
        self._ten = dict(zip(self._ma, self._truong["ten_truong"]))
        self._toa_do = dict(zip(
            self._ma, zip(self._truong["latitude"], self._truong["longitude"])
        ))
        self._vi_tri_ma = {ma: i for i, ma in enumerate(self._ma)}
        self._da_chay_da_nguon = False

    def bo_sung_dac_trung(self, df: pd.DataFrame) -> pd.DataFrame:
        """Tạo một dòng/tin, tìm trường gần nhất trên toàn đồ thị có hướng.

        Haversine 3 km chỉ dùng đếm ứng viên và đối chiếu. Khoảng cách đường đi
        gồm hai đoạn nối tọa độ tới node và đường ngắn nhất giữa hai node.
        """
        if not {"latitude", "longitude"}.issubset(df.columns):
            raise LoiDuLieu("Tin đăng thiếu latitude hoặc longitude")
        ket_qua = df.copy(deep=True)
        n = len(ket_qua)
        goc_lat, goc_lon = ket_qua["latitude"], ket_qua["longitude"]
        lat = pd.to_numeric(goc_lat, errors="coerce").to_numpy(
            dtype=float, na_value=np.nan
        )
        lon = pd.to_numeric(goc_lon, errors="coerce").to_numpy(
            dtype=float, na_value=np.nan
        )
        thieu = (goc_lat.isna() | goc_lon.isna()).to_numpy(dtype=bool)
        hop_le = (np.isfinite(lat) & np.isfinite(lon)
                  & (np.abs(lat) <= 90) & (np.abs(lon) <= 180))
        trang_thai = np.full(n, "toa_do_khong_hop_le", dtype=object)
        trang_thai[thieu] = "thieu_toa_do"
        ma_duong_di = np.full(n, None, dtype=object)
        ten_duong_di = np.full(n, None, dtype=object)
        ma_haversine = np.full(n, None, dtype=object)
        kc_haversine_min = np.full(n, np.nan)
        kc_haversine_chon = np.full(n, np.nan)
        kc_duong_di = np.full(n, np.nan)
        kc_noi_tin = np.full(n, np.nan)
        kc_noi_truong = np.full(n, np.nan)
        so_3km = np.full(n, np.nan)
        ban_kinh = self.cau_hinh.lay("khoang_cach", "ban_kinh_haversine_ban_dau_m")
        vi_tri = np.flatnonzero(hop_le)
        # Ma trận chỉ 2.048 x số cơ sở, không giữ đường đi cho từng cặp.
        khoang_cach_hv = np.full((n, len(self._ma)), np.nan)
        truong_lat = self._truong["latitude"].to_numpy(dtype=float)
        truong_lon = self._truong["longitude"].to_numpy(dtype=float)
        for dau in range(0, len(vi_tri), 2048):
            chi_so = vi_tri[dau:dau + 2048]
            ma_tran = self.haversine.tinh_mang(
                lat[chi_so, None], lon[chi_so, None],
                truong_lat[None, :], truong_lon[None, :],
            )
            khoang_cach_hv[chi_so] = ma_tran
            gan_nhat = ma_tran.argmin(axis=1)
            kc_haversine_min[chi_so] = ma_tran[np.arange(len(chi_so)), gan_nhat]
            ma_haversine[chi_so] = self._ma[gan_nhat]
            so_3km[chi_so] = (ma_tran <= ban_kinh).sum(axis=1)
        if not self._da_chay_da_nguon:
            self.dijkstra.tinh_da_nguon(self._toa_do)
            self._da_chay_da_nguon = True
        trong_do_thi = np.array([
            self.dijkstra.trong_pham_vi((float(lat[i]), float(lon[i])))
            for i in vi_tri
        ], dtype=bool)
        trang_thai[vi_tri[~trong_do_thi]] = "ngoai_pham_vi_do_thi"
        vi_tri = vi_tri[trong_do_thi]
        if len(vi_tri):
            nodes, noi = self.dijkstra.gan_node_mang(lat[vi_tri], lon[vi_tri])
            kc_noi_tin[vi_tri] = noi
            nguong = self.cau_hinh.lay("khoang_cach", "nguong_noi_node_m")
            for i, node, ket_noi in zip(vi_tri, nodes, noi):
                if ket_noi > nguong:
                    trang_thai[i] = "node_qua_xa"
                    continue
                duong = self.dijkstra._ket_qua_da_nguon.get(node)
                if duong is None:
                    trang_thai[i] = "khong_co_duong_di"
                    continue
                kc_node, ma = duong
                ma_duong_di[i] = ma
                ten_duong_di[i] = self._ten[ma]
                kc_duong_di[i] = ket_noi + kc_node
                kc_noi_truong[i] = self.dijkstra._noi_truong[ma]
                kc_haversine_chon[i] = khoang_cach_hv[i, self._vi_tri_ma[ma]]
                trang_thai[i] = "thanh_cong"
        ket_qua["ma_truong_gan_nhat"] = ma_duong_di
        ket_qua["ten_truong_gan_nhat"] = ten_duong_di
        ket_qua["ma_truong_haversine_gan_nhat"] = ma_haversine
        ket_qua["kc_dai_hoc_haversine_gan_nhat_m"] = kc_haversine_min
        ket_qua["kc_dai_hoc_haversine_m"] = kc_haversine_chon
        ket_qua["kc_dai_hoc_duong_di_m"] = kc_duong_di
        ket_qua["so_truong_trong_3km"] = pd.array(so_3km, dtype="Int8")
        ket_qua["kc_noi_node_tin_m"] = kc_noi_tin
        ket_qua["kc_noi_node_truong_m"] = kc_noi_truong
        ket_qua["trang_thai_dinh_tuyen"] = trang_thai
        return ket_qua


class BoTrichXuatTienIch:
    """Rút đặc trưng nội thất từ văn bản và tính ba tiêu chí tích hợp."""

    def __init__(self, cau_hinh: CauHinh | None = None) -> None:
        """Nhận từ khóa và quy tắc phủ định từ cấu hình, không đọc dữ liệu."""
        self.cau_hinh = cau_hinh if cau_hinh is not None else CauHinh()
        muc = self.cau_hinh.lay("tien_ich")
        self._mau: dict[str, re.Pattern[str]] = {}
        for ten, danh_sach in muc["tu_khoa"].items():
            cac_tu = [re.escape(self._chuan_chuoi(tu)) for tu in danh_sach]
            bieu_thuc = r"(?<![a-z0-9])(?:" + "|".join(cac_tu) + r")(?![a-z0-9])"
            self._mau[ten] = re.compile(bieu_thuc)
        phu_dinh = "|".join(re.escape(self._chuan_chuoi(tu)) for tu in muc["phu_dinh"])
        self._phu_dinh = re.compile(
            rf"(?:^|\s)(?:{phu_dinh})(?:\s+(?:co|san|trang|bi|kem|duoc)){{0,3}}\s*$"
        )
        self._phu_dinh_chung = re.compile(
            rf"(?:^|\s)(?:{phu_dinh})(?:\s+[a-z0-9]+){{1,5}}\s+(?:va|hoac)\s*$"
        )
        self._nhan_noi_that = muc["nhan_noi_that"]

    @staticmethod
    def _chuan_chuoi(gia_tri: object) -> str:
        """Gấp chữ hoa và dấu tiếng Việt để so khớp từ đồng nghĩa ổn định."""
        if gia_tri is None or gia_tri is pd.NA or pd.isna(gia_tri):
            return ""
        chuoi = str(gia_tri).casefold().replace("đ", "d")
        chuoi = unicodedata.normalize("NFKD", chuoi)
        chuoi = "".join(ky_tu for ky_tu in chuoi if not unicodedata.combining(ky_tu))
        return re.sub(r"[^a-z0-9]+", " ", chuoi).strip()

    def _trang_thai_van_ban(self, van_ban: str, ten: str) -> int | None:
        """Trả 1 nếu khẳng định, 0 nếu phủ định, None nếu thiếu hay mâu thuẫn."""
        co, khong = False, False
        for khop in self._mau[ten].finditer(van_ban):
            doan_truoc = van_ban[max(0, khop.start() - 36):khop.start()]
            if self._phu_dinh.search(doan_truoc) or self._phu_dinh_chung.search(
                doan_truoc
            ):
                khong = True
            else:
                co = True
        if co and khong:
            return -1
        if not co and not khong:
            return None
        return 1 if co else 0

    def _nhan_co_noi_that(self, gia_tri: object) -> int | None:
        """Đổi mã furnishing_rent đã đối chiếu trong project mẫu thành 0/1."""
        if pd.isna(gia_tri):
            return None
        if isinstance(gia_tri, (int, float, np.number)) and float(gia_tri).is_integer():
            khoa = str(int(gia_tri))
        else:
            khoa = str(gia_tri).strip().casefold()
        return self._nhan_noi_that.get(khoa)

    def bo_sung_dac_trung(self, df: pd.DataFrame) -> pd.DataFrame:
        """Thêm cờ 0/1/NA cho nội thất, giữ nguyên số dòng.

        Tham so:
            df: bảng tin đăng đã làm sạch, không bị thay đổi.

        Tra ve:
            Bản sao có tám cờ tiện ích và hai cột đếm.
        """
        ket_qua = df.copy(deep=True)
        ten_cot = {
            "noi_that_co_ban": "co_noi_that_co_ban", "may_lanh": "co_may_lanh",
            "may_giat": "co_may_giat", "tu_lanh": "co_tu_lanh",
            "cua_so": "co_cua_so", "ban_cong": "co_ban_cong",
            "wc_rieng": "co_wc_rieng", "gac": "co_gac",
        }
        gia_tri: dict[str, list[int | None]] = {ten: [] for ten in ten_cot.values()}
        tieu_de = ket_qua.get("tieu_de_tin", pd.Series("", index=ket_qua.index))
        mo_ta = ket_qua.get("mo_ta", pd.Series("", index=ket_qua.index))
        noi_that = ket_qua.get("co_noi_that", pd.Series(pd.NA, index=ket_qua.index))
        for nhan, tieu_de_dong, mo_ta_dong in zip(noi_that, tieu_de, mo_ta):
            van_ban = self._chuan_chuoi(tieu_de_dong) + " " + self._chuan_chuoi(mo_ta_dong)
            for ten, cot in ten_cot.items():
                trang_thai = self._trang_thai_van_ban(van_ban, ten)
                if ten == "noi_that_co_ban":
                    tu_nhan = self._nhan_co_noi_that(nhan)
                    if tu_nhan is not None:
                        trang_thai = tu_nhan if trang_thai in (None, tu_nhan) else None
                if trang_thai == -1:
                    trang_thai = None
                gia_tri[cot].append(trang_thai)
        for cot, danh_sach in gia_tri.items():
            ket_qua[cot] = pd.array(danh_sach, dtype="Int8")
        cac_cot = [cot for cot in gia_tri if cot != "co_noi_that_co_ban"]
        so_biet = ket_qua[cac_cot].notna().sum(axis=1)
        ket_qua["so_tien_ich_noi_that"] = ket_qua[cac_cot].eq(1).sum(axis=1).where(
            so_biet.gt(0)
        ).astype("Int8")
        ket_qua["so_tien_ich_noi_that_chua_ro"] = (len(cac_cot) - so_biet).astype("Int8")
        return ket_qua

    @staticmethod
    def _hoac_ba_trang_thai(a: pd.Series, b: pd.Series) -> pd.Series:
        """OR ba trạng thái: một cờ có là có, cả hai không mới là không."""
        ket_qua = pd.Series(pd.NA, index=a.index, dtype="Int8")
        ket_qua.loc[a.eq(1).fillna(False) | b.eq(1).fillna(False)] = 1
        ket_qua.loc[a.eq(0).fillna(False) & b.eq(0).fillna(False)] = 0
        return ket_qua

    def tinh_diem(self, df: pd.DataFrame) -> pd.DataFrame:
        """Tính điểm A/B/C, cận điểm và nhóm từ bảng đã tạo đặc trưng.

        Tham so:
            df: bảng có cờ nội thất và, nếu có, khoảng cách tiện ích OSM.

        Tra ve:
            Bản sao có điểm và nhóm; thiếu tiêu chí giữ chưa xác định.
        """
        ket_qua = df.copy(deep=True)
        if "co_noi_that_co_ban" not in ket_qua:
            raise LoiDuLieu("Thiếu co_noi_that_co_ban; hãy trích xuất văn bản trước")
        if not {"co_cua_so", "co_ban_cong"}.issubset(ket_qua.columns):
            raise LoiDuLieu("Thiếu cờ cửa sổ hoặc ban công")
        ban_kinh = self.cau_hinh.lay("tien_ich", "ban_kinh_m")
        a = ket_qua["co_noi_that_co_ban"].astype("Int8")
        b = self._hoac_ba_trang_thai(ket_qua["co_cua_so"], ket_qua["co_ban_cong"])
        if {"khoang_cach_cho_m", "khoang_cach_cua_hang_tien_loi_m"}.issubset(
            ket_qua.columns
        ):
            cho = pd.to_numeric(ket_qua["khoang_cach_cho_m"], errors="coerce")
            cua_hang = pd.to_numeric(
                ket_qua["khoang_cach_cua_hang_tien_loi_m"], errors="coerce"
            )
            c = self._hoac_ba_trang_thai(
                cho.le(ban_kinh).where(cho.notna()).astype("Int8"),
                cua_hang.le(ban_kinh).where(cua_hang.notna()).astype("Int8"),
            )
        else:
            c = pd.Series(pd.NA, index=ket_qua.index, dtype="Int8")
        tieu_chi = pd.DataFrame({"a": a, "b": b, "c": c}, index=ket_qua.index)
        chua_ro = tieu_chi.isna().sum(axis=1).astype("Int8")
        can_duoi = tieu_chi.eq(1).sum(axis=1).astype("Int8")
        ket_qua["so_tieu_chi_chua_xac_dinh"] = chua_ro
        ket_qua["diem_tich_hop_can_duoi"] = can_duoi
        ket_qua["diem_tich_hop_can_tren"] = (can_duoi + chua_ro).astype("Int8")
        ket_qua["diem_tich_hop_tien_ich"] = can_duoi.where(chua_ro.eq(0)).astype("Int8")
        nhom = self.cau_hinh.lay("tien_ich", "diem_tich_hop", "nhom")
        ket_qua["nhom_tien_ich"] = ket_qua["diem_tich_hop_tien_ich"].map(nhom).fillna(
            self.cau_hinh.lay("tien_ich", "diem_tich_hop", "thieu_thong_tin")
        )
        return ket_qua


class BoTinhTienIchXungQuanh:
    """Tính đặc trưng OSM bằng Haversine vector hóa theo từng lô có giới hạn RAM."""

    def __init__(self, tien_ich: pd.DataFrame, cau_hinh: CauHinh | None = None) -> None:
        """Nhận bảng OSM đã nạp từ bên ngoài; không đọc tệp hoặc gọi mạng."""
        self.cau_hinh = cau_hinh if cau_hinh is not None else CauHinh()
        can = {"ma_tien_ich", "loai_tien_ich", "latitude", "longitude", "trong_tphcm"}
        if not isinstance(tien_ich, pd.DataFrame) or not can.issubset(tien_ich.columns):
            raise LoiDuLieu(f"Bảng tiện ích OSM thiếu cột: {', '.join(sorted(can))}")
        bang = tien_ich.drop_duplicates(subset="ma_tien_ich").copy(deep=True)
        lat = pd.to_numeric(bang["latitude"], errors="coerce")
        lon = pd.to_numeric(bang["longitude"], errors="coerce")
        hop_le = (bang["trong_tphcm"].eq(True) & lat.between(-90, 90)
                  & lon.between(-180, 180))
        bang = bang.loc[hop_le].copy()
        self._quan_huyen = (
            set(bang["quan_huyen"].dropna()) if "quan_huyen" in bang else None
        )
        self._lat = pd.to_numeric(bang["latitude"]).to_numpy(dtype=float)
        self._lon = pd.to_numeric(bang["longitude"]).to_numpy(dtype=float)
        self._nhom = bang["loai_tien_ich"].astype(str).to_numpy()

    def bo_sung_dac_trung(self, df: pd.DataFrame) -> pd.DataFrame:
        """Thêm khoảng cách đường chim bay và số điểm OSM trong bán kính.

        Tham so:
            df: bảng tin đăng có latitude và longitude, không bị thay đổi.

        Tra ve:
            Bản sao giữ nguyên số dòng, có khoảng cách mét và số đếm.
        """
        if not {"latitude", "longitude"}.issubset(df.columns):
            raise LoiDuLieu("Tin đăng thiếu latitude hoặc longitude")
        ket_qua = df.copy(deep=True)
        so_dong = len(ket_qua)
        ban_kinh = self.cau_hinh.lay("tien_ich", "ban_kinh_m")
        trai_dat = self.cau_hinh.lay("tien_ich", "ban_kinh_trai_dat_m")
        pham_vi = self.cau_hinh.lay("tien_ich", "pham_vi_tphcm_xap_xi")
        nhom_osm = self.cau_hinh.lay("tien_ich", "nhom_osm")
        lat = pd.to_numeric(ket_qua["latitude"], errors="coerce").to_numpy(
            dtype=float, na_value=np.nan
        )
        lon = pd.to_numeric(ket_qua["longitude"], errors="coerce").to_numpy(
            dtype=float, na_value=np.nan
        )
        hop_le = (np.isfinite(lat) & np.isfinite(lon)
                  & (lat >= pham_vi["lat_min"]) & (lat <= pham_vi["lat_max"])
                  & (lon >= pham_vi["lon_min"]) & (lon <= pham_vi["lon_max"]))
        if self._quan_huyen is not None and "quan_huyen" in ket_qua:
            hop_le &= ket_qua["quan_huyen"].isin(self._quan_huyen).to_numpy(dtype=bool)
        tong = np.full(so_dong, np.nan)
        so_nhom = np.full(so_dong, np.nan)
        gan_nhat = {nhom: np.full(so_dong, np.nan) for nhom in nhom_osm}
        so_theo_nhom = {nhom: np.full(so_dong, np.nan) for nhom in nhom_osm}
        vi_tri = np.flatnonzero(hop_le)
        if len(self._lat) and len(vi_tri):
            cac_nhom = {nhom: self._nhom == nhom for nhom in nhom_osm}
            for dau in range(0, len(vi_tri), 512):
                chi_so = vi_tri[dau:dau + 512]
                khoang_cach = KhoangCachHaversine.tinh_mang(
                    lat[chi_so, None], lon[chi_so, None],
                    self._lat[None, :], self._lon[None, :],
                ) * (trai_dat / 6_371_000)
                tong[chi_so] = (khoang_cach <= ban_kinh).sum(axis=1)
                dem_nhom = np.zeros(len(chi_so), dtype=int)
                for nhom, mat_na in cac_nhom.items():
                    if not mat_na.any():
                        continue
                    khoang_cach_nhom = khoang_cach[:, mat_na]
                    gan_nhat[nhom][chi_so] = khoang_cach_nhom.min(axis=1)
                    so_theo_nhom[nhom][chi_so] = (
                        khoang_cach_nhom <= ban_kinh
                    ).sum(axis=1)
                    dem_nhom += (so_theo_nhom[nhom][chi_so] > 0).astype(int)
                so_nhom[chi_so] = dem_nhom
        ket_qua["so_tien_ich_trong_ban_kinh"] = pd.array(tong, dtype="Int64")
        ket_qua["so_nhom_tien_ich_trong_ban_kinh"] = pd.array(so_nhom, dtype="Int8")
        for nhom in nhom_osm:
            ket_qua[f"khoang_cach_{nhom}_m"] = gan_nhat[nhom]
            ket_qua[f"so_{nhom}_trong_ban_kinh"] = pd.array(
                so_theo_nhom[nhom], dtype="Int64"
            )
        return ket_qua


class BoHopNhatDuLieu:
    """Điều phối bốn bộ xử lý và ghép metadata trường theo khóa duy nhất.

    Tham khảo kiểm tra khóa và left merge trong project mẫu/nap.py; bước này
    dùng khóa trường thay cho phép ghép nhiều-nhiều theo quận của project mẫu.
    """

    def __init__(
        self, bo_lam_sach: BoLamSach, bo_trich_xuat: BoTrichXuatTienIch,
        bo_tinh_xung_quanh: BoTinhTienIchXungQuanh,
        bo_tim_truong: BoTimTruongGanNhat, truong: pd.DataFrame,
        cau_hinh: CauHinh | None = None,
    ) -> None:
        """Nhận bảng trường và các đối tượng đã cấu hình, không tự đọc tệp."""
        if not isinstance(bo_lam_sach, BoLamSach):
            raise LoiDuLieu("Hợp nhất cần BoLamSach")
        if not isinstance(bo_trich_xuat, BoTrichXuatTienIch):
            raise LoiDuLieu("Hợp nhất cần BoTrichXuatTienIch")
        if not isinstance(bo_tinh_xung_quanh, BoTinhTienIchXungQuanh):
            raise LoiDuLieu("Hợp nhất cần BoTinhTienIchXungQuanh")
        if not isinstance(bo_tim_truong, BoTimTruongGanNhat):
            raise LoiDuLieu("Hợp nhất cần BoTimTruongGanNhat")
        if not isinstance(truong, pd.DataFrame):
            raise LoiDuLieu("Hợp nhất cần bảng cơ sở đại học")
        self.bo_lam_sach = bo_lam_sach
        self.bo_trich_xuat = bo_trich_xuat
        self.bo_tinh_xung_quanh = bo_tinh_xung_quanh
        self.bo_tim_truong = bo_tim_truong
        self.truong = truong.copy(deep=True)
        self.cau_hinh = cau_hinh if cau_hinh is not None else bo_lam_sach.cau_hinh
        self.bao_cao: dict[str, float | int] = {}

    @staticmethod
    def _kiem_tra_ma_tin(df: pd.DataFrame, so_dong: int | None = None) -> None:
        """Xác nhận một dòng/mã tin và đúng số dòng dự kiến."""
        if "ma_tin" not in df or df["ma_tin"].isna().any():
            raise LoiDuLieu("Hợp nhất: ma_tin thiếu")
        if df["ma_tin"].duplicated().any():
            raise LoiDuLieu("Hợp nhất: ma_tin không duy nhất")
        if so_dong is not None and len(df) != so_dong:
            raise LoiDuLieu("Hợp nhất: số dòng thay đổi ngoài bước làm sạch")

    def _ghep_truong(self, df: pd.DataFrame) -> pd.DataFrame:
        """Left merge metadata trường, kiểm tra khóa nhiều-một và tên nguồn."""
        can = {"ma_truong", "ten_truong"}
        if not can.issubset(self.truong.columns):
            raise LoiDuLieu("Hợp nhất: bảng trường thiếu ma_truong hoặc ten_truong")
        if self.truong["ma_truong"].isna().any() or self.truong["ma_truong"].duplicated().any():
            raise LoiDuLieu("Hợp nhất: ma_truong nguồn thiếu hoặc không duy nhất")
        cot = ["ma_truong", "ten_truong"]
        cot += [c for c in ("quan_huyen", "so_truong_dai_hoc") if c in self.truong]
        doi_ten = {"ten_truong": "ten_truong_nguon", "quan_huyen": "quan_huyen_truong"}
        bang_truong = self.truong[cot].rename(columns=doi_ten)
        try:
            ket_qua = df.merge(
                bang_truong, how="left", left_on="ma_truong_gan_nhat",
                right_on="ma_truong", validate="many_to_one", sort=False,
            )
        except pd.errors.MergeError as loi:
            raise LoiDuLieu(f"Hợp nhất: khóa trường không duy nhất: {loi}") from loi
        mat_khoa = ket_qua["ma_truong_gan_nhat"].notna() & ket_qua["ma_truong"].isna()
        if mat_khoa.any():
            raise LoiDuLieu(f"Hợp nhất: {int(mat_khoa.sum())} mã trường không khớp")
        lech_ten = (ket_qua["ma_truong_gan_nhat"].notna()
                    & ket_qua["ten_truong_gan_nhat"].ne(ket_qua["ten_truong_nguon"]))
        if lech_ten.any():
            raise LoiDuLieu("Hợp nhất: tên trường không khớp mã trường nguồn")
        return ket_qua.drop(columns=["ma_truong", "ten_truong_nguon"])

    def _cot_an_toan(self, df: pd.DataFrame) -> list[str]:
        """Lập danh sách trắng; không mang văn bản, mã quảng cáo hay tọa độ thô."""
        cot = [
            "ma_tin", "ngay_dang", "loai_hinh", "quan_huyen", "gia_thue_vnd",
            "dien_tich_m2", "gia_thue_m2", "gia_thue_vnd_ngoai_le_p01_p99",
            "dien_tich_m2_ngoai_le_p01_p99", "co_noi_that_co_ban",
            "co_may_lanh", "co_may_giat", "co_tu_lanh", "co_cua_so",
            "co_ban_cong", "co_wc_rieng", "co_gac", "so_tien_ich_noi_that",
            "so_tien_ich_noi_that_chua_ro", "so_tien_ich_trong_ban_kinh",
            "so_nhom_tien_ich_trong_ban_kinh", "diem_tich_hop_tien_ich",
            "nhom_tien_ich", "so_tieu_chi_chua_xac_dinh",
            "diem_tich_hop_can_duoi", "diem_tich_hop_can_tren",
            "ma_truong_gan_nhat", "ten_truong_gan_nhat",
            "ma_truong_haversine_gan_nhat", "kc_dai_hoc_haversine_m",
            "kc_dai_hoc_haversine_gan_nhat_m", "kc_dai_hoc_duong_di_m",
            "so_truong_trong_3km", "trang_thai_dinh_tuyen",
            "kc_noi_node_tin_m", "kc_noi_node_truong_m", "quan_huyen_truong",
            "so_truong_dai_hoc", "trong_pham_vi_nghien_cuu",
            "du_dieu_kien_cau_hoi_1", "du_dieu_kien_cau_hoi_2",
        ]
        for nhom in self.cau_hinh.lay("tien_ich", "nhom_osm"):
            cot.extend((f"khoang_cach_{nhom}_m", f"so_{nhom}_trong_ban_kinh"))
        return [ten for ten in cot if ten in df.columns]

    def hop_nhat(self, tin_dang: pd.DataFrame) -> pd.DataFrame:
        """Trả bảng phân tích một dòng/tin, không ghi dữ liệu ra đĩa.

        Tham so:
            tin_dang: bảng tin thô; các nguồn phụ đã được truyền vào constructor.

        Tra ve:
            DataFrame chỉ gồm cột an toàn và cờ đủ điều kiện từng câu hỏi.
        """
        if not isinstance(tin_dang, pd.DataFrame):
            raise LoiDuLieu("Hợp nhất cần bảng tin đăng DataFrame")
        self.bao_cao = {"so_dong_vao": len(tin_dang)}
        bat_dau = time.perf_counter()
        sach = self.bo_lam_sach.lam_sach(tin_dang)
        self.bao_cao["giay_lam_sach"] = time.perf_counter() - bat_dau
        self._kiem_tra_ma_tin(sach)
        so_dong = len(sach)
        self.bao_cao["so_dong_sau_lam_sach"] = so_dong

        bat_dau = time.perf_counter()
        trong_phong = self.bo_trich_xuat.bo_sung_dac_trung(sach)
        self._kiem_tra_ma_tin(trong_phong, so_dong)
        self.bao_cao["giay_tien_ich_trong_phong"] = time.perf_counter() - bat_dau

        bat_dau = time.perf_counter()
        xung_quanh = self.bo_tinh_xung_quanh.bo_sung_dac_trung(trong_phong)
        xung_quanh = self.bo_trich_xuat.tinh_diem(xung_quanh)
        self._kiem_tra_ma_tin(xung_quanh, so_dong)
        self.bao_cao["giay_tien_ich_osm_va_diem"] = time.perf_counter() - bat_dau

        bat_dau = time.perf_counter()
        dinh_tuyen = self.bo_tim_truong.bo_sung_dac_trung(xung_quanh)
        self._kiem_tra_ma_tin(dinh_tuyen, so_dong)
        self.bao_cao["giay_dinh_tuyen"] = time.perf_counter() - bat_dau

        bat_dau = time.perf_counter()
        ket_qua = self._ghep_truong(dinh_tuyen)
        self._kiem_tra_ma_tin(ket_qua, so_dong)
        if any(cot.endswith(("_x", "_y")) for cot in ket_qua.columns):
            raise LoiDuLieu("Hợp nhất: phát sinh cột _x hoặc _y ngoài ý muốn")
        pham_vi = ket_qua["loai_hinh"].isin(
            self.cau_hinh.lay("hop_nhat", "loai_hinh_nghien_cuu")
        )
        gia_hop_le = (pd.to_numeric(ket_qua["gia_thue_m2"], errors="coerce")
                       .gt(0).fillna(False))
        ket_qua["trong_pham_vi_nghien_cuu"] = pham_vi
        ket_qua["du_dieu_kien_cau_hoi_1"] = (
            pham_vi & gia_hop_le & ket_qua["diem_tich_hop_tien_ich"].notna()
        )
        ket_qua["du_dieu_kien_cau_hoi_2"] = (
            pham_vi & gia_hop_le & ket_qua["trang_thai_dinh_tuyen"].eq("thanh_cong")
            & pd.to_numeric(ket_qua["kc_dai_hoc_duong_di_m"], errors="coerce").notna()
        )
        ket_qua = ket_qua.loc[:, self._cot_an_toan(ket_qua)].copy()
        # Mã tuần tự nội bộ chỉ liên kết trong bảng trả về, không xuất mã nguồn.
        tien_to = self.cau_hinh.lay("hop_nhat", "ma_tin_noi_bo_tien_to")
        ket_qua["ma_tin"] = [f"{tien_to}{i:08d}" for i in range(1, so_dong + 1)]
        self._kiem_tra_ma_tin(ket_qua, so_dong)
        self.bao_cao["giay_ghep_va_kiem_tra"] = time.perf_counter() - bat_dau
        self.bao_cao["so_dong_cau_hoi_1"] = int(ket_qua["du_dieu_kien_cau_hoi_1"].sum())
        self.bao_cao["so_dong_cau_hoi_2"] = int(ket_qua["du_dieu_kien_cau_hoi_2"].sum())
        self.bao_cao["so_dong_processed"] = len(ket_qua)
        return ket_qua


def lam_sach(df: pd.DataFrame) -> pd.DataFrame:
    """Làm sạch tin đăng bằng BoLamSach mặc định, không sửa đầu vào."""
    return BoLamSach().lam_sach(df)


def thong_ke_lam_sach(truoc: pd.DataFrame, sau: pd.DataFrame) -> dict[str, int]:
    """Trả đúng bốn số khuyết tật nguồn, xem BoLamSach.thong_ke."""
    return BoLamSach().thong_ke(truoc, sau)
