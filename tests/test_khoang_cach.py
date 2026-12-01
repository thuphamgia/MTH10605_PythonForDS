"""Kiểm thử Haversine, Dijkstra và tìm trường trên đồ thị tự tạo offline."""

from math import isinf

import networkx as nx
import numpy as np
import pandas as pd
import pytest
from pyproj import Transformer

from campus_rent.lam_sach import (
    BoTimTruongGanNhat, KhoangCachDijkstra, KhoangCachHaversine,
)
from campus_rent.lop_co_so import BoTinhKhoangCach, LoiDuLieu


def do_thi() -> nx.MultiDiGraph:
    """Phòng ở node 1; trường A gần chim bay, trường B gần đường đi."""
    g = nx.MultiDiGraph(crs="EPSG:4326")
    for node, lon in ((1, 106.70), (2, 106.71), (3, 106.74), (4, 106.75)):
        g.add_node(node, x=lon, y=10.8)
    g.add_edge(1, 2, length=10_000)
    g.add_edge(1, 3, length=5_000)
    return g


def truong() -> pd.DataFrame:
    """Hai cơ sở ở hai node và mã ổn định để thử hòa."""
    return pd.DataFrame({
        "ma_truong": ["A", "B"], "ten_truong": ["Trường A", "Trường B"],
        "latitude": [10.8, 10.8], "longitude": [106.71, 106.74],
    })


def test_haversine_co_ban_va_mang() -> None:
    h = KhoangCachHaversine()
    assert isinstance(h, BoTinhKhoangCach)
    assert h.tinh((0, 0), (0, 0)) == pytest.approx(0)
    assert h.tinh((0, 0), (0, 1)) == pytest.approx(111_195, abs=1)
    mang = h.tinh_mang(np.array([0, 0])[:, None], np.array([0, 1])[:, None],
                       np.array([0])[None, :], np.array([0])[None, :])
    assert mang.shape == (2, 1)
    assert mang[1, 0] == pytest.approx(111_195, abs=1)


def test_haversine_toa_do_sai() -> None:
    h = KhoangCachHaversine()
    with pytest.raises(LoiDuLieu, match="tọa độ"):
        h.tinh((95, 106), (10, 106))
    with pytest.raises(LoiDuLieu, match="tọa độ"):
        h.tinh_mang(np.array([np.nan]), np.array([1]), np.array([0]), np.array([0]))
    with pytest.raises(LoiDuLieu, match="boolean"):
        h.tinh_mang(np.array([True]), np.array([1]), np.array([0]), np.array([0]))


def test_dijkstra_huong_va_khong_co_duong() -> None:
    d = KhoangCachDijkstra(do_thi())
    assert isinstance(d, BoTinhKhoangCach)
    assert d.tinh((10.8, 106.7), (10.8, 106.74)) == pytest.approx(5_000)
    assert isinf(d.tinh((10.8, 106.74), (10.8, 106.7)))
    assert isinf(d.tinh((10.8, 106.75), (10.8, 106.7)))


def test_canh_song_song_lay_trong_so_nho_nhat() -> None:
    g = do_thi()
    g.add_edge(1, 2, length=200)
    d = KhoangCachDijkstra(g)
    assert d.tinh((10.8, 106.7), (10.8, 106.71)) == pytest.approx(200)
    assert d.tinh_da_nguon({"A": (10.8, 106.71)})[1] == (200, "A")


def test_canh_thieu_length_bao_loi() -> None:
    g = do_thi()
    g.add_edge(1, 2)
    d = KhoangCachDijkstra(g)
    with pytest.raises(LoiDuLieu, match="length"):
        d.tinh((10.8, 106.7), (10.8, 106.71))
    with pytest.raises(LoiDuLieu, match="length"):
        d.tinh_da_nguon({"A": (10.8, 106.71)})


def test_truong_ngoai_3km_nhung_gan_hon_duong_di() -> None:
    g = do_thi()
    h, d = KhoangCachHaversine(), KhoangCachDijkstra(g)
    bo = BoTimTruongGanNhat(truong(), h, d)
    tin = pd.DataFrame({"ma_tin": ["tin-1"], "latitude": [10.8],
                        "longitude": [106.7]})
    ban_sao = tin.copy(deep=True)
    ket_qua = bo.bo_sung_dac_trung(tin)
    pd.testing.assert_frame_equal(tin, ban_sao)
    assert len(ket_qua) == 1
    assert ket_qua.loc[0, "so_truong_trong_3km"] == 1
    assert ket_qua.loc[0, "ma_truong_haversine_gan_nhat"] == "A"
    assert ket_qua.loc[0, "ma_truong_gan_nhat"] == "B"
    assert ket_qua.loc[0, "kc_dai_hoc_duong_di_m"] == pytest.approx(5_000)
    assert ket_qua.loc[0, "kc_dai_hoc_haversine_m"] > 3_000


def test_da_nguon_bang_tung_truong_tren_mang_nho() -> None:
    g = do_thi()
    d = KhoangCachDijkstra(g)
    kq = d.tinh_da_nguon({"A": (10.8, 106.71), "B": (10.8, 106.74)})
    for node in (1, 2, 3):
        rieng = []
        for ma, dich in (("A", 2), ("B", 3)):
            try:
                rieng.append((nx.shortest_path_length(g, node, dich,
                                                    weight="length"), ma))
            except nx.NetworkXNoPath:
                pass
        assert kq[node] == min(rieng)
    assert 4 not in kq


def test_nhieu_truong_cung_node_va_hoa_ma() -> None:
    g = do_thi()
    d = KhoangCachDijkstra(g)
    cung_node = d.tinh_da_nguon({"A": (10.8009, 106.71), "B": (10.8, 106.71)})
    assert cung_node[1][1] == "B"
    g.add_edge(1, 2, length=5_000)
    d = KhoangCachDijkstra(g)
    hoa = d.tinh_da_nguon({"A": (10.8, 106.71), "B": (10.8, 106.74)})
    assert hoa[1] == (5_000, "A")


def test_khoang_noi_node_duoc_cong_vao_duong_di() -> None:
    d = KhoangCachDijkstra(do_thi())
    diem = (10.8009, 106.7)
    noi = KhoangCachHaversine().tinh(diem, (10.8, 106.7))
    assert d.tinh(diem, (10.8, 106.71)) == pytest.approx(10_000 + noi)
    ket_qua = d.tinh_da_nguon({"A": (10.8009, 106.71)})
    assert ket_qua[1][0] == pytest.approx(10_000 + noi)


def test_trang_thai_that_bai_khong_gan_0() -> None:
    h, d = KhoangCachHaversine(), KhoangCachDijkstra(do_thi())
    bo = BoTimTruongGanNhat(truong(), h, d)
    tin = pd.DataFrame({
        "ma_tin": ["ok", "missing", "invalid", "outside", "no_path", "far"],
        "latitude": [10.8, None, 95, 10.8, 10.8, 10.8],
        "longitude": [106.7, 106.7, 106.7, 120, 106.75, 106.725],
    })
    ket_qua = bo.bo_sung_dac_trung(tin)
    assert len(ket_qua) == len(tin)
    assert ket_qua.ma_tin.is_unique
    assert ket_qua.trang_thai_dinh_tuyen.tolist() == [
        "thanh_cong", "thieu_toa_do", "toa_do_khong_hop_le",
        "ngoai_pham_vi_do_thi", "khong_co_duong_di", "node_qua_xa",
    ]
    assert ket_qua.loc[1:, "kc_dai_hoc_duong_di_m"].isna().all()


def test_crs_chieu_phang_tim_node_dung() -> None:
    to_xy = Transformer.from_crs("EPSG:4326", "EPSG:32648", always_xy=True)
    g = nx.DiGraph(crs="EPSG:32648")
    for node, lon in ((1, 106.7), (2, 106.71)):
        x, y = to_xy.transform(lon, 10.8)
        g.add_node(node, x=x, y=y)
    g.add_edge(1, 2, length=2_000)
    d = KhoangCachDijkstra(g)
    nodes, noi = d.gan_node_mang(np.array([10.8]), np.array([106.7]))
    assert nodes == [1]
    assert noi[0] == pytest.approx(0, abs=0.01)
    assert d.tinh((10.8, 106.7), (10.8, 106.71)) == pytest.approx(2_000)
