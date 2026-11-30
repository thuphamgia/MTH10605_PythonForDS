"""Kiểm tra giao diện lớp cơ sở với dữ liệu nhỏ trong bộ nhớ."""

from pathlib import Path

import pytest

from src.campus_rent.lop_co_so import BoTinhKhoangCach, NguonDuLieu


class NguonMau(NguonDuLieu):
    """Nguồn minh họa nạp danh sách thay cho tệp."""

    def nap(self) -> list[int]:
        """Nạp hai bản ghi minh họa."""
        self._du_lieu = [1, 2]
        return self._du_lieu


class KhoangCachMau(BoTinhKhoangCach):
    """Bộ tính minh họa chỉ kiểm tra khả năng cài đè."""

    def tinh(
        self, diem_dau: tuple[float, float], diem_cuoi: tuple[float, float]
    ) -> float:
        """Trả khoảng cách minh họa bằng mét."""
        return 0.0 if diem_dau == diem_cuoi else 1.0


def test_lop_truu_tuong_khong_khoi_tao() -> None:
    """Hai lớp ABC không khởi tạo trực tiếp."""
    with pytest.raises(TypeError):
        NguonDuLieu("nguon.csv")
    with pytest.raises(TypeError):
        BoTinhKhoangCach()


def test_lop_con_va_phuong_thuc_dac_biet() -> None:
    """Lớp con nạp được, property và len phản ánh trạng thái."""
    nguon = NguonMau(Path("nguon.csv"))
    assert nguon.duong_dan == Path("nguon.csv")
    assert not nguon.da_nap
    assert len(nguon) == 0
    assert "NguonMau" in repr(nguon) and "nguon.csv" in repr(nguon)
    assert nguon.nap() == [1, 2]
    assert nguon.da_nap and len(nguon) == 2
    assert KhoangCachMau().tinh((10.0, 106.0), (10.0, 106.0)) == 0.0


@pytest.mark.parametrize("toa_do", [
    (None, 106.0), (float("nan"), 106.0), (10.0, float("inf")),
    (91.0, 106.0), (10.0, -181.0), (True, 106.0), ("10", 106.0),
    (10.0,), None,
])
def test_toa_do_khong_hop_le(toa_do: object) -> None:
    """Tọa độ thiếu, vô hạn hoặc ngoài phạm vi bị từ chối."""
    assert not BoTinhKhoangCach.kiem_tra_toa_do(toa_do)


def test_toa_do_hop_le() -> None:
    """Tọa độ biên hợp lệ được chấp nhận."""
    assert BoTinhKhoangCach.kiem_tra_toa_do((10.8, 106.7))
    assert BoTinhKhoangCach.kiem_tra_toa_do((-90, 180))
