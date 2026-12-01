"""Kiểm thử PNG offline bằng dữ liệu mẫu cùng lược đồ processed."""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from PIL import Image
import pytest

from campus_rent.bieu_do import BoVeBieuDo, ve_bieu_do
from campus_rent.lop_co_so import LoiDuLieu


def mau() -> pd.DataFrame:
    """Mẫu đủ cả năm hình; không có điểm tiện ích 0."""
    return pd.DataFrame({
        "loai_hinh": ["Phòng trọ"] * 3 + ["Căn hộ/Chung cư"] * 3,
        "quan_huyen": ["Quan 1"] * 6,
        "gia_thue_vnd": [2000, 3000, 4000, 5000, 6000, 7000],
        "gia_thue_m2": [100, 150, 200, 250, 300, 350],
        "diem_tich_hop_tien_ich": pd.array([2, 3, 1, 2, 3, None], dtype="Int8"),
        "nhom_tien_ich": ["trung_binh", "day_du", "thap", "trung_binh",
                            "day_du", "chua_xac_dinh"],
        "trong_pham_vi_nghien_cuu": [True] * 6,
        "du_dieu_kien_cau_hoi_1": [True] * 5 + [False],
        "du_dieu_kien_cau_hoi_2": [True] * 6,
        "trang_thai_dinh_tuyen": ["thanh_cong"] * 6,
        "kc_dai_hoc_duong_di_m": [500, 1000, 2000, 3000, 5000, 6000],
        "kc_dai_hoc_haversine_m": [400, 800, 1500, 2500, 4000, 5000],
        "kc_dai_hoc_haversine_gan_nhat_m": [400, 800, 1500, 2500, 4000, 5000],
        "ma_truong_gan_nhat": ["A"] * 6,
        "ma_truong_haversine_gan_nhat": ["A"] * 5 + ["B"],
        "co_noi_that_co_ban": pd.array([1, 0, None, 1, 0, None], dtype="Int8"),
        "co_cua_so": pd.array([1, 0, None, 1, 0, None], dtype="Int8"),
        "co_ban_cong": pd.array([0, 0, None, 0, 0, None], dtype="Int8"),
        "khoang_cach_cho_m": [100, 500, np.nan, 100, 500, np.nan],
        "khoang_cach_cua_hang_tien_loi_m": [100, 500, np.nan, 100, 500, np.nan],
    })


def test_xuat_nam_anh_png_dung_thu_muc_dpi_va_khong_sua_dau_vao(
    tmp_path: Path,
) -> None:
    goc = mau()
    ban_sao = goc.copy(deep=True)
    thu_muc = tmp_path / "hinh"
    truoc = plt.get_fignums()
    tep = ve_bieu_do(goc, thu_muc)
    assert len(tep) == 5
    assert set(tep) == set(thu_muc.glob("*.png"))
    assert all(duong_dan.parent == thu_muc for duong_dan in tep)
    assert plt.get_fignums() == truoc
    pd.testing.assert_frame_equal(goc, ban_sao)
    for duong_dan in tep:
        with Image.open(duong_dan) as anh:
            anh.verify()
        with Image.open(duong_dan) as anh:
            assert anh.size[0] >= 1000 and anh.size[1] >= 700
            assert float(anh.info["dpi"][0]) >= 150


def test_nhom_nho_khong_co_diem_0_va_co_trang_thai_chua_ro(
    tmp_path: Path,
) -> None:
    bo = BoVeBieuDo(tmp_path)
    bang = mau()
    assert not bo.phan_tich.phan_tich_tien_ich(bang)[
        "diem_tich_hop_tien_ich"].eq(0).any()
    assert bo.phan_tich.phan_tich_tien_ich(bang)["canh_bao_mau_nho"].all()
    assert bo.ve_h5(bang) == tmp_path / "h5_do_phu_tien_ich.png"


def test_rong_thieu_cot_va_toan_thieu(tmp_path: Path) -> None:
    with pytest.raises(LoiDuLieu, match="rỗng"):
        ve_bieu_do(mau().iloc[:0], tmp_path)
    with pytest.raises(LoiDuLieu, match="gia_thue_m2"):
        ve_bieu_do(mau().drop(columns="gia_thue_m2"), tmp_path)
    bang = mau()
    bang["gia_thue_m2"] = np.nan
    with pytest.warns(UserWarning, match="không đủ dữ liệu"):
        tep = ve_bieu_do(bang, tmp_path)
    assert {p.name for p in tep} == {
        "h4_so_sanh_haversine_dijkstra.png", "h5_do_phu_tien_ich.png"
    }
