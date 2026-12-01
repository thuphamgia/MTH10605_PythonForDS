"""Kiểm thử đặc trưng tiện ích với tin và điểm OSM mẫu, hoàn toàn offline."""

import pandas as pd
import pytest

from campus_rent.lam_sach import BoTinhTienIchXungQuanh, BoTrichXuatTienIch


def tin_mau(mo_ta: str | None, noi_that: object = None) -> pd.DataFrame:
    """Tạo một tin tại tọa độ giả định trong khung nghiên cứu."""
    return pd.DataFrame({
        "ma_tin": ["mau-1"], "tieu_de_tin": [""], "mo_ta": [mo_ta],
        "co_noi_that": [noi_that], "latitude": [10.8], "longitude": [106.7],
    })


def osm_mau() -> pd.DataFrame:
    """Một chợ gần, một cửa hàng xa và một mã tiện ích bị lặp."""
    return pd.DataFrame({
        "ma_tien_ich": ["cho-1", "cho-1", "cua-hang-1", "thuoc-1"],
        "loai_tien_ich": ["cho", "cho", "cua_hang_tien_loi", "nha_thuoc"],
        "latitude": [10.8009, 10.8009, 10.805, 10.8005],
        "longitude": [106.7, 106.7, 106.7, 106.7],
        "trong_tphcm": [True, True, True, False],
    })


def test_tu_khoa_thong_thuong_va_tu_dong_nghia() -> None:
    bo = BoTrichXuatTienIch()
    goc = tin_mau("FULL ĐỒ, điều hòa, MÁY GIẶT, tủ lạnh, cửa sổ, lô gia, WC riêng, gác")
    ban_sao = goc.copy(deep=True)
    ket_qua = bo.bo_sung_dac_trung(goc)
    pd.testing.assert_frame_equal(goc, ban_sao)
    for cot in ("co_noi_that_co_ban", "co_may_lanh", "co_may_giat", "co_tu_lanh",
                "co_cua_so", "co_ban_cong", "co_wc_rieng", "co_gac"):
        assert ket_qua.loc[0, cot] == 1
    assert ket_qua.loc[0, "so_tien_ich_noi_that"] == 7


def test_phu_dinh_va_ba_trang_thai() -> None:
    bo = BoTrichXuatTienIch()
    goc = tin_mau("Không nội thất, chưa có máy lạnh, không có ban công")
    ket_qua = bo.bo_sung_dac_trung(goc)
    assert ket_qua.loc[0, "co_noi_that_co_ban"] == 0
    assert ket_qua.loc[0, "co_may_lanh"] == 0
    assert ket_qua.loc[0, "co_ban_cong"] == 0
    assert pd.isna(ket_qua.loc[0, "co_cua_so"])
    assert pd.isna(bo.bo_sung_dac_trung(tin_mau(None)).loc[0, "co_may_lanh"])
    chung = bo.bo_sung_dac_trung(tin_mau("không có cửa sổ và ban công"))
    assert chung.loc[0, "co_cua_so"] == 0
    assert chung.loc[0, "co_ban_cong"] == 0


def test_mau_thuan_nhan_va_van_ban() -> None:
    bo = BoTrichXuatTienIch()
    assert pd.isna(bo.bo_sung_dac_trung(
        tin_mau("không nội thất", 1)
    ).loc[0, "co_noi_that_co_ban"])
    assert pd.isna(bo.bo_sung_dac_trung(
        tin_mau("có máy lạnh nhưng không có máy lạnh")
    ).loc[0, "co_may_lanh"])
    assert bo.bo_sung_dac_trung(tin_mau(None, 3)).loc[0, "co_noi_that_co_ban"] == 0


def test_khoang_cach_dem_va_khong_dem_trung() -> None:
    goc = tin_mau(None)
    ban_sao_tin = goc.copy(deep=True)
    osm = osm_mau()
    ban_sao = osm.copy(deep=True)
    ket_qua = BoTinhTienIchXungQuanh(osm).bo_sung_dac_trung(goc)
    pd.testing.assert_frame_equal(goc, ban_sao_tin)
    pd.testing.assert_frame_equal(osm, ban_sao)
    assert len(ket_qua) == 1
    assert ket_qua.loc[0, "khoang_cach_cho_m"] == pytest.approx(100.1, abs=1)
    assert ket_qua.loc[0, "so_cho_trong_ban_kinh"] == 1
    assert ket_qua.loc[0, "so_tien_ich_trong_ban_kinh"] == 1
    assert ket_qua.loc[0, "so_nhom_tien_ich_trong_ban_kinh"] == 1
    assert ket_qua.loc[0, "so_cua_hang_tien_loi_trong_ban_kinh"] == 0


def test_toa_do_sai_va_ngoai_pham_vi_chua_ro() -> None:
    goc = pd.concat([tin_mau(None)] * 3, ignore_index=True)
    goc["ma_tin"] = ["a", "b", "c"]
    goc.loc[1, "latitude"] = 95
    goc.loc[2, "longitude"] = 23
    ket_qua = BoTinhTienIchXungQuanh(osm_mau()).bo_sung_dac_trung(goc)
    assert len(ket_qua) == len(goc)
    assert ket_qua.ma_tin.is_unique
    assert ket_qua.loc[[1, 2], "so_tien_ich_trong_ban_kinh"].isna().all()
    assert ket_qua.loc[[1, 2], "khoang_cach_cho_m"].isna().all()


def test_quan_ngoai_vung_osm_chua_ro() -> None:
    osm = osm_mau()
    osm["quan_huyen"] = "Quan 1"
    goc = tin_mau(None)
    goc["quan_huyen"] = "Ngoai vung"
    ket_qua = BoTinhTienIchXungQuanh(osm).bo_sung_dac_trung(goc)
    assert pd.isna(ket_qua.loc[0, "so_tien_ich_trong_ban_kinh"])


@pytest.mark.parametrize("a,b,c,diem,nhom", [
    (0, 0, 0, 0, "toi_thieu"), (1, 0, 0, 1, "thap"),
    (1, 1, 0, 2, "trung_binh"), (1, 1, 1, 3, "day_du"),
])
def test_diem_du_ba_tieu_chi(
    a: int, b: int, c: int, diem: int, nhom: str
) -> None:
    bo = BoTrichXuatTienIch()
    goc = pd.DataFrame({
        "co_noi_that_co_ban": pd.array([a], dtype="Int8"),
        "co_cua_so": pd.array([b], dtype="Int8"),
        "co_ban_cong": pd.array([0], dtype="Int8"),
        "khoang_cach_cho_m": [100.0 if c else 1000.0],
        "khoang_cach_cua_hang_tien_loi_m": [1000.0],
    })
    ban_sao = goc.copy(deep=True)
    ket_qua = bo.tinh_diem(goc)
    pd.testing.assert_frame_equal(goc, ban_sao)
    assert ket_qua.loc[0, "diem_tich_hop_tien_ich"] == diem
    assert ket_qua.loc[0, "nhom_tien_ich"] == nhom
    assert ket_qua.loc[0, "so_tieu_chi_chua_xac_dinh"] == 0


def test_diem_chua_du_thong_tin() -> None:
    bo = BoTrichXuatTienIch()
    goc = bo.bo_sung_dac_trung(tin_mau("Có cửa sổ"))
    ket_qua = bo.tinh_diem(goc)
    assert pd.isna(ket_qua.loc[0, "diem_tich_hop_tien_ich"])
    assert ket_qua.loc[0, "nhom_tien_ich"] == "chua_xac_dinh"
    assert ket_qua.loc[0, "diem_tich_hop_can_duoi"] == 1
    assert ket_qua.loc[0, "diem_tich_hop_can_tren"] == 3
    assert ket_qua.loc[0, "so_tieu_chi_chua_xac_dinh"] == 2
