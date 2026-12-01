"""Kiểm thử nạp nguồn cục bộ bằng tệp mẫu nhỏ trong tmp_path."""

import json
import gc
from pathlib import Path

import networkx as nx
import numpy as np
import osmnx as ox
import pandas as pd
import pytest

from src.campus_rent.lop_co_so import LoiDuLieu
from src.campus_rent.lam_sach import (
    BoTimTruongGanNhat, KhoangCachDijkstra, KhoangCachHaversine,
)
from src.campus_rent.nap import (
    BoNapDuLieu, NguonCSV, NguonGraphML, NguonJSON, nap_du_lieu,
)


def test_csv_hop_le_giu_ma_va_trang_thai(tmp_path: Path) -> None:
    """Mã có số 0 đầu không mất và nguồn chỉ đổi trạng thái sau khi nạp."""
    tep = tmp_path / "tin.csv"
    tep.write_text(
        "ma_tin,ad_id,gia\n001,9007199254740993,100\n002,NA,200\n",
        encoding="utf-8",
    )
    nguon = NguonCSV(tep, ["ma_tin", "gia"])
    assert not nguon.da_nap and len(nguon) == 0
    bang = nguon.nap()
    assert nguon.da_nap and len(nguon) == 2
    assert bang["ma_tin"].tolist() == ["001", "002"]
    assert bang["ad_id"].tolist() == ["9007199254740993", "NA"]


def test_csv_giu_thieu_va_trung(tmp_path: Path) -> None:
    """Dòng trùng và giá trị thiếu được giữ để làm sạch về sau."""
    tep = tmp_path / "tin.csv"
    tep.write_text("ma_tin,gia\n001,\n001,\n", encoding="utf-8")
    bang = NguonCSV(tep).nap()
    assert len(bang) == 2 and bang["gia"].isna().all()
    assert bang["ma_tin"].duplicated().sum() == 1


@pytest.mark.parametrize("noi_dung", ["", "ma_tin,gia\n"])
def test_csv_rong(tmp_path: Path, noi_dung: str) -> None:
    """CSV không có bản ghi phát sinh ngoại lệ riêng."""
    tep = tmp_path / "rong.csv"
    tep.write_text(noi_dung, encoding="utf-8")
    with pytest.raises(LoiDuLieu, match="rong.csv"):
        NguonCSV(tep).nap()


def test_csv_thieu_tep_hoac_cot(tmp_path: Path) -> None:
    """Tệp mất và cột bắt buộc thiếu đều có thông báo tên nguồn."""
    with pytest.raises(LoiDuLieu, match="mat.csv"):
        NguonCSV(tmp_path / "mat.csv").nap()
    tep = tmp_path / "thieu.csv"
    tep.write_text("ma_tin\n001\n", encoding="utf-8")
    with pytest.raises(LoiDuLieu, match="gia"):
        NguonCSV(tep, ["ma_tin", "gia"]).nap()


def test_csv_sai_dinh_dang(tmp_path: Path) -> None:
    """CSV có số trường không khớp với header bị từ chối."""
    tep = tmp_path / "hong.csv"
    tep.write_text("ma_tin,gia\n001,100,du\n", encoding="utf-8")
    with pytest.raises(LoiDuLieu, match="hong.csv"):
        NguonCSV(tep).nap()


def test_json_danh_sach_va_osm(tmp_path: Path) -> None:
    """Danh sách và elements giữ cấu trúc lồng, metadata được tách riêng."""
    tep = tmp_path / "tien_ich.json"
    tep.write_text(
        json.dumps([{"id": "001", "tags": {"amenity": "school"}}]),
        encoding="utf-8",
    )
    nguon = NguonJSON(tep)
    bang = nguon.nap()
    assert len(nguon) == 1 and bang.loc[0, "tags"] == {"amenity": "school"}
    tep.write_text(
        json.dumps({"version": 0.6, "elements": [{"id": 1,
                    "bounds": {"minlat": 10.7}, "members": [{"ref": 2}]}]}),
        encoding="utf-8",
    )
    bang = nguon.nap()
    assert nguon.metadata == {"version": 0.6}
    assert bang.loc[0, "members"] == [{"ref": 2}]
    assert bang.loc[0, "bounds"] == {"minlat": 10.7}
    assert len(nguon) == 1


def test_json_luoc_do_tien_ich_va_dai_hoc(tmp_path: Path) -> None:
    """Hai danh sách bản ghi thực tế vẫn là bảng độc lập, giữ tọa độ."""
    for ten, ban_ghi in (
        ("tien_ich", {"ma_tien_ich": "way_1", "quan_huyen": "Q1",
                      "latitude": 10.7, "longitude": 106.7}),
        ("dai_hoc", {"ma_truong": "DH1", "quan_huyen": "Q1",
                    "latitude": 10.8, "longitude": 106.8}),
    ):
        tep = tmp_path / f"{ten}.json"
        tep.write_text(json.dumps([ban_ghi]), encoding="utf-8")
        nguon = NguonJSON(tep)
        bang = nguon.nap()
        assert len(nguon) == 1
        assert bang.loc[0, "latitude"] == ban_ghi["latitude"]
        assert bang.loc[0, "longitude"] == ban_ghi["longitude"]


@pytest.mark.parametrize("noi_dung", ["{", "{}", "[]", '[1, 2]',
                                      '{"elements": {}}', '{"elements": []}'])
def test_json_loi(tmp_path: Path, noi_dung: str) -> None:
    """JSON sai cú pháp, sai dạng hoặc rỗng đều bị từ chối."""
    tep = tmp_path / "sai.json"
    tep.write_text(noi_dung, encoding="utf-8")
    with pytest.raises(LoiDuLieu, match="sai.json"):
        NguonJSON(tep).nap()


def test_json_thieu_tep(tmp_path: Path) -> None:
    """JSON không tồn tại được báo qua LoiDuLieu."""
    with pytest.raises(LoiDuLieu, match="mat.json"):
        NguonJSON(tmp_path / "mat.json").nap()


def tao_graphml_mau(
    tep: Path, *, co_length: bool = True, co_x: bool = True, co_crs: bool = True
) -> None:
    """Ghi đồ thị nhỏ để kiểm tra nạp offline."""
    do_thi = nx.MultiDiGraph()
    if co_crs:
        do_thi.graph["crs"] = "epsg:4326"
    do_thi.add_node(1, **({"x": 106.7} if co_x else {}), y=10.8)
    do_thi.add_node(2, x=106.8, y=10.9)
    do_thi.add_edge(1, 2, **({"length": 120.0} if co_length else {}))
    ox.save_graphml(do_thi, tep)


def test_graphml_doc_offline(tmp_path: Path) -> None:
    """GraphML nhỏ nạp lại được, len là số node."""
    tep = tmp_path / "duong.graphml"
    tao_graphml_mau(tep)
    nguon = NguonGraphML(tep)
    assert not nguon.da_nap and len(nguon) == 0
    do_thi = nguon.nap()
    assert len(nguon) == 2 and do_thi.number_of_edges() == 1
    assert next(iter(do_thi.edges(data=True)))[2]["length"] == 120.0


def test_graphml_thieu_length(tmp_path: Path) -> None:
    """Cạnh thiếu trọng số length được báo rõ."""
    tep = tmp_path / "thieu.graphml"
    tao_graphml_mau(tep, co_length=False)
    with pytest.raises(LoiDuLieu, match="length"):
        NguonGraphML(tep).nap()


@pytest.mark.parametrize("thuoc_tinh", ["x", "crs"])
def test_graphml_thieu_toa_do_hoac_crs(tmp_path: Path, thuoc_tinh: str) -> None:
    """Node thiếu tọa độ hoặc đồ thị thiếu CRS bị từ chối."""
    tep = tmp_path / "thieu.graphml"
    tao_graphml_mau(tep, co_x=thuoc_tinh != "x", co_crs=thuoc_tinh != "crs")
    with pytest.raises(LoiDuLieu, match=thuoc_tinh.upper() if thuoc_tinh == "crs"
                       else thuoc_tinh):
        NguonGraphML(tep).nap()


def test_graphml_sai_dinh_dang(tmp_path: Path) -> None:
    """GraphML hỏng được báo bằng LoiDuLieu với tên tệp."""
    tep = tmp_path / "hong.graphml"
    tep.write_text("<graphml>", encoding="utf-8")
    with pytest.raises(LoiDuLieu, match="hong.graphml"):
        NguonGraphML(tep).nap()


def test_graphml_tu_networkx_cung_hop_le(tmp_path: Path) -> None:
    """Bộ đọc tối ưu chấp nhận GraphML hợp lệ không do OSMnx ghi."""
    tep = tmp_path / "kieu_la.graphml"
    do_thi = nx.MultiDiGraph(crs="epsg:4326")
    do_thi.add_node(1, x=106.7, y=10.8)
    do_thi.add_node(2, x=106.8, y=10.9)
    do_thi.add_edge(1, 2, length=120.0)
    nx.write_graphml(do_thi, tep)
    bang = NguonGraphML(tep).nap()
    assert bang.number_of_nodes() == 2 and bang.number_of_edges() == 1
    assert bang[1][2][0]["length"] == 120.0


def test_streaming_tuong_duong_osmnx_va_dinh_tuyen(tmp_path: Path) -> None:
    """Đối chiếu topology, node gần nhất, Dijkstra và trạng thái thất bại."""
    tep = tmp_path / "nhieu_canh.graphml"
    do_thi = nx.MultiDiGraph(crs="epsg:4326")
    for node, lon in ((1, 106.700), (2, 106.705), (3, 106.710),
                      (4, 106.720), (5, 106.725)):
        do_thi.add_node(node, x=lon, y=10.8, street_count=2)
    do_thi.add_edge(1, 2, key=3, length=100.0, name="bỏ qua")
    do_thi.add_edge(1, 2, key=7, length=120.0, geometry="LINESTRING EMPTY")
    do_thi.add_edge(2, 3, key=0, length=200.0)
    do_thi.add_edge(2, 2, key=1, length=1.0)
    do_thi.add_edge(4, 5, key=0, length=300.0)
    ox.save_graphml(do_thi, tep)
    truong = pd.DataFrame({
        "ma_truong": ["S"], "ten_truong": ["Trường S"],
        "latitude": [10.8], "longitude": [106.710],
    })
    tin = pd.DataFrame({"latitude": [10.8, 10.8],
                        "longitude": [106.700, 106.720]})

    def do_dinh_tuyen(g: nx.MultiDiGraph) -> tuple[object, object, object]:
        bo = KhoangCachDijkstra(g)
        nodes, noi = bo.gan_node_mang(np.array([10.8]), np.array([106.700]))
        ket_qua = BoTimTruongGanNhat(
            truong, KhoangCachHaversine(), bo
        ).bo_sung_dac_trung(tin)
        return nodes, noi, ket_qua[["ma_truong_gan_nhat",
                                     "kc_dai_hoc_duong_di_m",
                                     "trang_thai_dinh_tuyen"]]

    cu = ox.load_graphml(tep)
    ma = set(cu.nodes)
    canh = {(u, v, k): d["length"] for u, v, k, d in cu.edges(keys=True, data=True)}
    toa_do = {n: (d["x"], d["y"]) for n, d in cu.nodes(data=True)}
    ket_qua_cu = do_dinh_tuyen(cu)
    del cu
    gc.collect()
    moi = NguonGraphML(tep).nap()
    assert moi.number_of_nodes() == len(ma) == 5
    assert moi.number_of_edges() == len(canh) == 5
    assert set(moi.nodes) == ma
    assert {(u, v, k): d["length"] for u, v, k, d in
            moi.edges(keys=True, data=True)} == canh
    assert {n: (d["x"], d["y"]) for n, d in moi.nodes(data=True)} == toa_do
    assert moi.graph["crs"] == "epsg:4326"
    assert set(moi.nodes[1]) == {"x", "y"}
    assert set(moi[1][2][3]) == {"length"}
    ket_qua_moi = do_dinh_tuyen(moi)
    assert ket_qua_moi[0] == ket_qua_cu[0]
    np.testing.assert_allclose(ket_qua_moi[1], ket_qua_cu[1])
    pd.testing.assert_frame_equal(ket_qua_moi[2], ket_qua_cu[2])
    assert ket_qua_moi[2]["trang_thai_dinh_tuyen"].tolist() == [
        "thanh_cong", "khong_co_duong_di"
    ]


def test_graphml_default_va_namespace(tmp_path: Path) -> None:
    """GraphML có namespace và default thực sự cấp x/y/length."""
    tep = tmp_path / "mac_dinh.graphml"
    tep.write_text(
        '<graphml xmlns="http://graphml.graphdrawing.org/xmlns">'
        '<key id="c" for="graph" attr.name="crs" attr.type="string"/>'
        '<key id="x" for="node" attr.name="x" attr.type="double">'
        '<default>106.7</default></key>'
        '<key id="y" for="node" attr.name="y" attr.type="double">'
        '<default>10.8</default></key>'
        '<key id="l" for="edge" attr.name="length" attr.type="double">'
        '<default>5</default></key>'
        '<graph edgedefault="directed"><data key="c">epsg:4326</data>'
        '<node id="1"/><node id="2"/>'
        '<edge source="1" target="2" id="4"/></graph></graphml>',
        encoding="utf-8",
    )
    g = NguonGraphML(tep).nap()
    assert g.nodes[1] == {"x": 106.7, "y": 10.8}
    assert g[1][2][4]["length"] == 5.0


@pytest.mark.parametrize("length", ["-1", "NaN", "abc"])
def test_graphml_length_khong_hop_le(tmp_path: Path, length: str) -> None:
    """Trọng số không hợp lệ phải bị từ chối, không tự sửa."""
    tep = tmp_path / "sai_length.graphml"
    tep.write_text(
        '<graphml><key id="c" for="graph" attr.name="crs"/>'
        '<key id="x" for="node" attr.name="x"/>'
        '<key id="y" for="node" attr.name="y"/>'
        '<key id="l" for="edge" attr.name="length"/>'
        '<graph edgedefault="directed"><data key="c">epsg:4326</data>'
        '<node id="1"><data key="x">106.7</data><data key="y">10.8</data></node>'
        '<node id="2"><data key="x">106.8</data><data key="y">10.9</data></node>'
        f'<edge source="1" target="2"><data key="l">{length}</data></edge>'
        '</graph></graphml>', encoding="utf-8",
    )
    with pytest.raises(LoiDuLieu, match="length"):
        NguonGraphML(tep).nap()


def test_graphml_thieu_tep(tmp_path: Path) -> None:
    """GraphML không tồn tại có tên nguồn trong lỗi."""
    with pytest.raises(LoiDuLieu, match="mat.graphml"):
        NguonGraphML(tmp_path / "mat.graphml").nap()


def test_bo_nap_chi_nap_nguon_duoc_goi(tmp_path: Path) -> None:
    """Nguồn đồ thị không bị nạp khi chỉ chọn bảng CSV."""
    tep = tmp_path / "tin.csv"
    tep.write_text("ma_tin\n001\n", encoding="utf-8")
    tep_json = tmp_path / "dai_hoc.json"
    tep_json.write_text('[{"ma_truong": "DH1"}]', encoding="utf-8")
    csv = NguonCSV(tep)
    json_nguon = NguonJSON(tep_json)
    graph = NguonGraphML(tmp_path / "chua_co.graphml")
    bo_nap = BoNapDuLieu({"tin": csv, "dai_hoc": json_nguon, "duong": graph})
    assert not csv.da_nap and not json_nguon.da_nap and not graph.da_nap
    assert isinstance(bo_nap.nap("tin"), pd.DataFrame)
    assert csv.da_nap and not json_nguon.da_nap and not graph.da_nap
    assert bo_nap.nap("dai_hoc").loc[0, "ma_truong"] == "DH1"
    assert json_nguon.da_nap and not graph.da_nap
    with pytest.raises(LoiDuLieu, match="khong_co"):
        bo_nap.nap("khong_co")


def test_ham_cong_khai_voi_tep_mau(tmp_path: Path) -> None:
    """Wrapper trả DataFrame cho CSV và JSON, từ chối GraphML."""
    tep_csv = tmp_path / "khac.csv"
    tep_csv.write_text("ma_tin,gia\n001,100\n", encoding="utf-8")
    tep_json = tmp_path / "khac.json"
    tep_json.write_text('[{"ma_tin": "001"}]', encoding="utf-8")
    assert nap_du_lieu(tep_csv).loc[0, "ma_tin"] == "001"
    assert nap_du_lieu(tep_json).loc[0, "ma_tin"] == "001"
    with pytest.raises(LoiDuLieu, match="graphml"):
        nap_du_lieu(tmp_path / "duong.graphml")
