"""Kiểm thử làm sạch trên mẫu nhỏ, không phụ thuộc dữ liệu nguồn."""

import pandas as pd
import pytest

from campus_rent.lam_sach import BoLamSach, lam_sach, thong_ke_lam_sach
from campus_rent.lop_co_so import LoiDuLieu


def mau() -> pd.DataFrame:
    """Một tin hợp lệ, đơn giá tính tay bằng 100.000 VND/m²/tháng."""
    return pd.DataFrame({
        "ma_tin": ["a"], "ngay_dang": [1_700_000_000_000],
        "loai_hinh": ["Phòng trọ"], "quan_huyen": ["Quận 1"],
        "gia_thue_vnd": [2_000_000], "dien_tich_m2": [20],
        "latitude": [10.8], "longitude": [106.7], "co_noi_that": [None],
    })


def test_hop_le_va_khong_sua_dau_vao() -> None:
    goc = mau()
    ban_sao = goc.copy(deep=True)
    sach = lam_sach(goc)
    pd.testing.assert_frame_equal(goc, ban_sao)
    assert sach.loc[0, "gia_thue_m2"] == 100_000
    assert sach.loc[0, "quan_huyen"] == "Quan 1"
    assert sach.loc[0, "loai_hinh"] == "Phòng trọ"
    assert str(sach["ngay_dang"].dt.tz) == "UTC"
    assert pd.isna(sach.loc[0, "co_noi_that"])


def test_thieu_va_trung_ma() -> None:
    goc = pd.concat([mau(), mau(), mau()], ignore_index=True)
    goc.loc[1, "co_noi_that"] = ""
    goc.loc[2, "ma_tin"] = "  "
    bo = BoLamSach()
    sach = bo.lam_sach(goc)
    assert len(sach) == 1
    assert bo.bao_cao["loai_trung_ma"] == 1
    assert bo.bao_cao["loai_thieu_ma_tin"] == 1
    assert pd.isna(sach.iloc[0]["co_noi_that"])


def test_trung_toan_dong_chi_loai_mot_lan() -> None:
    goc = pd.concat([mau(), mau()], ignore_index=True)
    bo = BoLamSach()
    sach = bo.lam_sach(goc)
    assert len(sach) == 1
    assert bo.bao_cao["trung_toan_dong"] == 1
    assert bo.bao_cao["loai_trung_ma"] == 1
    assert bo.thong_ke(goc, sach)["ban_ghi_trung"] == 1


def test_sai_kieu_va_ngay_khong_hop_le() -> None:
    goc = mau()
    goc["gia_thue_vnd"] = goc["gia_thue_vnd"].astype(object)
    goc["ngay_dang"] = goc["ngay_dang"].astype(object)
    goc.loc[0, "gia_thue_vnd"] = "không rõ"
    goc.loc[0, "ngay_dang"] = "sai ngày"
    bo = BoLamSach()
    sach = bo.lam_sach(goc)
    assert pd.isna(sach.loc[0, "gia_thue_m2"])
    assert pd.isna(sach.loc[0, "ngay_dang"])
    assert thong_ke_lam_sach(goc, sach)["kieu_sai"] == 2


@pytest.mark.parametrize("cot", ["gia_thue_vnd", "dien_tich_m2"])
@pytest.mark.parametrize("gia_tri", [0, -1])
def test_gia_dien_tich_khong_duong(cot: str, gia_tri: int) -> None:
    goc = mau()
    goc.loc[0, cot] = gia_tri
    bo = BoLamSach()
    sach = bo.lam_sach(goc)
    assert pd.isna(sach.loc[0, cot])
    assert pd.isna(sach.loc[0, "gia_thue_m2"])
    assert bo.bao_cao[f"{cot}_khong_hop_le"] == 1


def test_toa_do_sai_mien() -> None:
    goc = mau()
    goc.loc[0, "latitude"] = 95
    bo = BoLamSach()
    sach = bo.lam_sach(goc)
    assert pd.isna(sach.loc[0, "latitude"])
    assert pd.isna(sach.loc[0, "longitude"])
    assert bo.bao_cao["khong_dung_duoc_khoang_cach"] == 1


def test_rong_va_thieu_cot() -> None:
    assert lam_sach(mau().iloc[0:0]).empty
    with pytest.raises(LoiDuLieu, match="dien_tich_m2"):
        lam_sach(mau().drop(columns="dien_tich_m2"))


def test_cot_toan_thieu_va_thong_ke_bon_khoa() -> None:
    goc = mau()
    goc["dien_tich_m2"] = None
    sach = lam_sach(goc)
    assert len(sach) == 1
    assert sach["gia_thue_m2"].isna().all()
    ket_qua = thong_ke_lam_sach(goc, sach)
    assert set(ket_qua) == {
        "gia_tri_thieu", "ban_ghi_trung", "kieu_sai", "danh_muc_chuan_hoa"
    }
    assert ket_qua["gia_tri_thieu"] == 2
    assert ket_qua["danh_muc_chuan_hoa"] == 1


def test_ngoai_le_chi_danh_dau() -> None:
    goc = pd.concat([mau()] * 100, ignore_index=True)
    goc["ma_tin"] = [str(i) for i in range(100)]
    goc.loc[99, "gia_thue_vnd"] = 100_000_000
    sach = lam_sach(goc)
    assert len(sach) == 100
    assert sach.loc[99, "gia_thue_vnd_ngoai_le_p01_p99"]
    assert sach.loc[99, "gia_thue_vnd"] == 100_000_000
