"""Đọc và kiểm tra cấu hình YAML của dự án."""

from math import isfinite
from pathlib import Path
from typing import Any

import yaml

from .lop_co_so import LoiDuLieu


class CauHinh:
    """Quản lý cấu hình theo thư mục gốc repository."""

    def __init__(self, duong_dan: str | Path = "cau_hinh.yaml") -> None:
        """Đọc YAML mà không kiểm tra sự tồn tại của dữ liệu nguồn.

        Tham so:
            duong_dan: tệp YAML tương đối từ gốc repo hoặc đường dẫn tuyệt đối.

        Ngoai le:
            LoiDuLieu: khi thiếu tệp, sai cú pháp hoặc giá trị cấu hình.
        """
        self._thu_muc_goc = Path(__file__).resolve().parents[2]
        tep = Path(duong_dan)
        self._duong_dan = tep if tep.is_absolute() else self._thu_muc_goc / tep
        try:
            with self._duong_dan.open(encoding="utf-8") as tep_yaml:
                self._noi_dung = yaml.safe_load(tep_yaml)
        except (OSError, UnicodeError, yaml.YAMLError) as loi:
            raise LoiDuLieu(f"Không đọc được cấu hình {self._duong_dan}: {loi}") from loi
        self.kiem_tra()

    def lay(self, *cac_khoa: str) -> Any:
        """Lấy giá trị cấu hình theo chuỗi khóa lồng nhau.

        Tham so:
            cac_khoa: khóa từ ngoài vào trong.

        Tra ve:
            Giá trị tại chuỗi khóa được chỉ định.

        Ngoai le:
            LoiDuLieu: khi thiếu khóa hoặc đi qua giá trị không phải bảng.
        """
        gia_tri: Any = self._noi_dung
        for khoa in cac_khoa:
            if not isinstance(gia_tri, dict) or khoa not in gia_tri:
                raise LoiDuLieu(f"Thiếu khóa cấu hình: {'.'.join(cac_khoa)}")
            gia_tri = gia_tri[khoa]
        return gia_tri

    def lay_duong_dan(self, ten: str) -> Path:
        """Chuyển đường dẫn tương đối trong YAML thành đường dẫn tuyệt đối.

        Tham so:
            ten: tên khóa trong nhóm ``duong_dan``.

        Tra ve:
            Đường dẫn tuyệt đối tính từ gốc repository.

        Ngoai le:
            LoiDuLieu: khi thiếu khóa hoặc đường dẫn không hợp lệ.
        """
        gia_tri = self.lay("duong_dan", ten)
        if not isinstance(gia_tri, str) or not gia_tri.strip():
            raise LoiDuLieu(f"duong_dan.{ten} phải là chuỗi không rỗng")
        duong_dan = Path(gia_tri)
        if duong_dan.is_absolute() or ".." in duong_dan.parts:
            raise LoiDuLieu(f"duong_dan.{ten} phải tương đối từ gốc repo")
        return (self._thu_muc_goc / duong_dan).resolve()

    @property
    def seed(self) -> int:
        """Trả seed cố định từ cấu hình."""
        return self.lay("du_an", "seed")

    def kiem_tra(self) -> None:
        """Kiểm tra cấu trúc và các tham số đã chốt.

        Tham so:
            Không có.

        Tra ve:
            Không có.

        Ngoai le:
            LoiDuLieu: khi thiếu nhóm hoặc tham số sai kiểu, sai miền.
        """
        nhom_bat_buoc = (
            "du_an", "duong_dan", "luoc_do", "lam_sach", "chuan_hoa",
            "tien_ich", "khoang_cach", "phan_tich", "bieu_do", "nhat_ky",
        )
        if not isinstance(self._noi_dung, dict):
            raise LoiDuLieu(f"Cấu hình {self._duong_dan} phải là bảng YAML")
        for nhom in nhom_bat_buoc:
            if not isinstance(self._noi_dung.get(nhom), dict):
                raise LoiDuLieu(f"Thiếu nhóm cấu hình hoặc sai kiểu: {nhom}")

        if type(self.seed) is not int or self.seed < 0:
            raise LoiDuLieu("du_an.seed phải là số nguyên không âm")
        ten_du_an = self.lay("du_an", "ten")
        if not isinstance(ten_du_an, str) or not ten_du_an.strip():
            raise LoiDuLieu("du_an.ten phải là chuỗi không rỗng")
        for ten in self.lay("duong_dan"):
            self.lay_duong_dan(ten)

        luoc_do = self.lay("luoc_do", "nguon_tin_dang")
        if not isinstance(luoc_do, dict):
            raise LoiDuLieu("luoc_do.nguon_tin_dang phải là bảng")
        for ten in ("cot", "cot_bat_buoc_du_kien", "truong_can_kiem_tra_truoc_nghiem_thu"):
            cac_cot = self.lay("luoc_do", "nguon_tin_dang", ten)
            if not isinstance(cac_cot, list) or not all(isinstance(cot, str) for cot in cac_cot):
                raise LoiDuLieu(f"luoc_do.nguon_tin_dang.{ten} phải là danh sách tên cột")
        if not isinstance(self.lay("luoc_do", "nguon_tin_dang", "kieu_du_kien"), dict):
            raise LoiDuLieu("luoc_do.nguon_tin_dang.kieu_du_kien phải là bảng")

        for ten_cot in ("gia_thue_vnd", "dien_tich_m2"):
            nguong = self.lay("lam_sach", ten_cot)
            if not isinstance(nguong, dict):
                raise LoiDuLieu(f"lam_sach.{ten_cot} phải là bảng")
            for ten_moc in ("min", "max"):
                gia_tri = self.lay("lam_sach", ten_cot, ten_moc)
                if gia_tri is not None and (
                    type(gia_tri) not in (int, float) or not isfinite(gia_tri)
                    or gia_tri < 0
                ):
                    raise LoiDuLieu(f"lam_sach.{ten_cot}.{ten_moc} phải không âm hoặc null")
            moc_nho, moc_lon = nguong["min"], nguong["max"]
            if moc_nho is not None and moc_lon is not None and moc_nho > moc_lon:
                raise LoiDuLieu(f"lam_sach.{ten_cot}.min vượt max")

        ban_kinh = self.lay("khoang_cach", "ban_kinh_haversine_ban_dau_m")
        if type(ban_kinh) not in (int, float) or not isfinite(ban_kinh) or ban_kinh <= 0:
            raise LoiDuLieu("khoang_cach.ban_kinh_haversine_ban_dau_m phải dương")
        for ten in ("trong_so_dijkstra", "loai_mang"):
            if not isinstance(self.lay("khoang_cach", ten), str):
                raise LoiDuLieu(f"khoang_cach.{ten} phải là chuỗi")
        if self.lay("bieu_do", "dinh_dang") != "png":
            raise LoiDuLieu("bieu_do.dinh_dang phải là png")
        dpi = self.lay("bieu_do", "dpi")
        if type(dpi) is not int or dpi < 150:
            raise LoiDuLieu("bieu_do.dpi phải là số nguyên từ 150")
        if not isinstance(self.lay("nhat_ky", "muc"), str):
            raise LoiDuLieu("nhat_ky.muc phải là chuỗi")

    def __repr__(self) -> str:
        """Hiển thị tệp cấu hình đang dùng."""
        return f"CauHinh(duong_dan={str(self._duong_dan)!r})"
