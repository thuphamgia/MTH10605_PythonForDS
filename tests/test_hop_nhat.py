"""Kiểm thử hợp nhất tin, tiện ích, trường và đồ thị nhỏ hoàn toàn offline."""

import networkx as nx
import pandas as pd
import pytest

from campus_rent.lam_sach import (
    BoHopNhatDuLieu, BoLamSach, BoTimTruongGanNhat, BoTinhTienIchXungQuanh,
    BoTrichXuatTienIch, KhoangCachDijkstra, KhoangCachHaversine,
)
from campus_rent.lop_co_so import LoiDuLieu


def tao_bo(truong_ghép: pd.DataFrame | None = None) -> BoHopNhatDuLieu:
    """Một trường reachable từ node 1, một node 4 không có đường tới trường."""
    g = nx.MultiDiGraph(crs="EPSG:4326")
    for node, lon in ((1, 106.700), (2, 106.705), (4, 106.710)):
        g.add_node(node, x=lon, y=10.8)
    g.add_edge(1, 2, length=600)
    truong = pd.DataFrame({
        "ma_truong": ["S"], "ten_truong": ["Trường S"],
        "quan_huyen": ["Quan 1"], "so_truong_dai_hoc": [1],
        "latitude": [10.8], "longitude": [106.705],
    })
    tien_ich = pd.DataFrame({
        "ma_tien_ich": ["C1", "C2"], "loai_tien_ich": ["cho", "cho"],
        "latitude": [10.8, 10.8], "longitude": [106.700, 106.710],
        "trong_tphcm": [True, True], "quan_huyen": ["Quan 1", "Quan 1"],
    })
    h, d = KhoangCachHaversine(), KhoangCachDijkstra(g)
    return BoHopNhatDuLieu(
        BoLamSach(), BoTrichXuatTienIch(), BoTinhTienIchXungQuanh(tien_ich),
        BoTimTruongGanNhat(truong, h, d),
        truong if truong_ghép is None else truong_ghép,
    )


def tin_mau() -> pd.DataFrame:
    """Hai tin đủ tiện ích, một tin chỉ đủ tuyến và một nhà ngoài phạm vi chính."""
    return pd.DataFrame({
        "ma_tin": ["goc-1", "goc-2", "goc-3", "goc-4"],
        "ad_id": ["a1", "a2", "a3", "a4"],
        "ngay_dang": [1_700_000_000_000] * 4,
        "loai_hinh": ["Phòng trọ", "Phòng trọ", "Căn hộ/Chung cư", "Nhà ở"],
        "quan_huyen": ["Quận 1"] * 4,
        "gia_thue_vnd": [2_000_000] * 4,
        "dien_tich_m2": [20] * 4,
        "co_noi_that": [1, None, 1, 1],
        "tieu_de_tin": ["Có cửa sổ", None, "Có cửa sổ", "Có cửa sổ"],
        "mo_ta": ["", None, "", ""],
        "latitude": [10.8] * 4,
        "longitude": [106.700, 106.700, 106.710, 106.700],
    })


def test_hop_nhat_nhieu_nguon_va_hai_cau_hoi_doc_lap() -> None:
    bo = tao_bo()
    goc = tin_mau()
    ban_sao = goc.copy(deep=True)
    ket_qua = bo.hop_nhat(goc)
    pd.testing.assert_frame_equal(goc, ban_sao)
    assert len(ket_qua) == 4
    assert ket_qua.ma_tin.is_unique
    assert ket_qua.ma_tin.str.startswith("TIN").all()
    assert set(goc.ma_tin).isdisjoint(set(ket_qua.ma_tin))
    assert ket_qua.gia_thue_m2.eq(100_000).all()
    assert ket_qua.du_dieu_kien_cau_hoi_1.tolist() == [True, False, True, False]
    assert ket_qua.du_dieu_kien_cau_hoi_2.tolist() == [True, True, False, False]
    assert pd.isna(ket_qua.loc[2, "ma_truong_gan_nhat"])
    assert pd.isna(ket_qua.loc[2, "kc_dai_hoc_duong_di_m"])
    assert pd.isna(ket_qua.loc[1, "diem_tich_hop_tien_ich"])
    assert ket_qua.loc[0, "quan_huyen_truong"] == "Quan 1"
    assert bo.bao_cao["so_dong_cau_hoi_1"] == 2
    assert bo.bao_cao["so_dong_cau_hoi_2"] == 2


def test_bang_tra_ve_khong_chua_du_lieu_nhay_cam() -> None:
    ket_qua = tao_bo().hop_nhat(tin_mau())
    for cot in ("ad_id", "tieu_de_tin", "mo_ta", "latitude", "longitude"):
        assert cot not in ket_qua
    assert not any(cot.endswith(("_x", "_y")) for cot in ket_qua.columns)


def test_khoa_truong_khong_duy_nhat() -> None:
    truong = tao_bo().truong
    trung = pd.concat([truong, truong], ignore_index=True)
    with pytest.raises(LoiDuLieu, match="ma_truong"):
        tao_bo(trung).hop_nhat(tin_mau())


def test_khoa_truong_khong_khop() -> None:
    truong = tao_bo().truong.copy()
    truong["ma_truong"] = "KHAC"
    with pytest.raises(LoiDuLieu, match="không khớp"):
        tao_bo(truong).hop_nhat(tin_mau())


def test_tin_trung_theo_quy_tac_lam_sach() -> None:
    goc = pd.concat([tin_mau(), tin_mau().iloc[[0]]], ignore_index=True)
    ket_qua = tao_bo().hop_nhat(goc)
    assert len(ket_qua) == 4
    assert ket_qua.ma_tin.is_unique


def test_bang_rong_va_thieu_cot() -> None:
    assert tao_bo().hop_nhat(tin_mau().iloc[0:0]).empty
    with pytest.raises(LoiDuLieu, match="dien_tich_m2"):
        tao_bo().hop_nhat(tin_mau().drop(columns="dien_tich_m2"))


def test_bo_xu_ly_nhan_ban_dong_bi_chan() -> None:
    class BoTrichXuatLoi(BoTrichXuatTienIch):
        def bo_sung_dac_trung(self, df: pd.DataFrame) -> pd.DataFrame:
            return pd.concat([df, df.iloc[[0]]], ignore_index=True)

    bo = tao_bo()
    bo.bo_trich_xuat = BoTrichXuatLoi()
    with pytest.raises(LoiDuLieu, match="ma_tin không duy nhất"):
        bo.hop_nhat(tin_mau())
