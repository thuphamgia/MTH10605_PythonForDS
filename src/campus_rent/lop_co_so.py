"""Lớp trừu tượng và ngoại lệ dùng chung của dự án."""

from abc import ABC, abstractmethod
from math import isfinite
from numbers import Real
from pathlib import Path
from typing import Sized


class LoiDuLieu(Exception):
    """Lỗi dữ liệu hoặc cấu hình kèm ngữ cảnh xử lý."""


class NguonDuLieu(ABC):
    """Nguồn dữ liệu chỉ lưu đường dẫn khi khởi tạo."""

    def __init__(self, duong_dan: str | Path) -> None:
        """Khởi tạo nguồn ở trạng thái chưa nạp.

        Tham so:
            duong_dan: đường dẫn nguồn dữ liệu.
        """
        self._duong_dan = Path(duong_dan)
        self._du_lieu: Sized | None = None

    @property
    def duong_dan(self) -> Path:
        """Trả về đường dẫn nguồn."""
        return self._duong_dan

    @property
    def da_nap(self) -> bool:
        """Cho biết dữ liệu đã được nạp hay chưa."""
        return self._du_lieu is not None

    @abstractmethod
    def nap(self) -> Sized:
        """Nạp nguồn và gán kết quả vào ``_du_lieu``.

        Tham so:
            Không có.

        Tra ve:
            Bảng dữ liệu hoặc đồ thị đã nạp.
        """

    def __repr__(self) -> str:
        """Hiển thị tên lớp và đường dẫn nguồn."""
        return f"{type(self).__name__}(duong_dan={str(self.duong_dan)!r})"

    def __len__(self) -> int:
        """Trả số bản ghi hoặc node; trước khi nạp trả 0."""
        return len(self._du_lieu) if self._du_lieu is not None else 0


class BoTinhKhoangCach(ABC):
    """Giao diện tính khoảng cách giữa hai tọa độ theo mét."""

    @abstractmethod
    def tinh(
        self, diem_dau: tuple[float, float], diem_cuoi: tuple[float, float]
    ) -> float:
        """Tính khoảng cách giữa hai cặp (vĩ độ, kinh độ).

        Tham so:
            diem_dau: tọa độ điểm đầu.
            diem_cuoi: tọa độ điểm cuối.

        Tra ve:
            Khoảng cách tính bằng mét.
        """

    @staticmethod
    def kiem_tra_toa_do(toa_do: object) -> bool:
        """Kiểm tra tọa độ hữu hạn và trong miền hợp lệ.

        Tham so:
            toa_do: cặp (vĩ độ, kinh độ).

        Tra ve:
            True khi cả hai giá trị hợp lệ, ngược lại False.
        """
        if not isinstance(toa_do, (tuple, list)) or len(toa_do) != 2:
            return False
        vi_do, kinh_do = toa_do
        if any(isinstance(gia_tri, bool) or not isinstance(gia_tri, Real)
               for gia_tri in (vi_do, kinh_do)):
            return False
        return (isfinite(vi_do) and isfinite(kinh_do)
                and -90 <= vi_do <= 90 and -180 <= kinh_do <= 180)
