"""Kiểm thử thống kê mô tả Q1/Q2 với đáp số tính tay, không dùng dữ liệu thật."""

import json

import numpy as np
import pandas as pd
import pytest

from campus_rent.lop_co_so import LoiDuLieu
from campus_rent.phan_tich import BoPhanTich, tong_hop, tra_loi_cau_hoi


def mau() -> pd.DataFrame:
    """Mẫu nhỏ có Q1/Q2 độc lập, các mốc khoảng cách và một ô chưa rõ."""
    return pd.DataFrame({
        "loai_hinh": ["Phòng trọ"] * 5 + ["Căn hộ/Chung cư"] * 3 + ["Phòng trọ"],
        "quan_huyen": ["Quan 1"] * 9,
        "gia_thue_vnd": [v * 20 for v in (100, 200, 300, 500, 50, 80, 120, 200, 150)],
        "gia_thue_m2": [100, 200, 300, 500, 50, 80, 120, 200, 150],
        "diem_tich_hop_tien_ich": pd.array([2, 2, 3, 3, 1, 2, 2, 3, None],
                                               dtype="Int8"),
        "nhom_tien_ich": ["trung_binh", "trung_binh", "day_du", "day_du",
                            "thap", "trung_binh", "trung_binh", "day_du",
                            "chua_xac_dinh"],
        "trong_pham_vi_nghien_cuu": [True] * 9,
        "du_dieu_kien_cau_hoi_1": [True] * 8 + [False],
        "du_dieu_kien_cau_hoi_2": [True, True, False, True, True, True,
                                    True, True, True],
        "trang_thai_dinh_tuyen": ["thanh_cong", "thanh_cong",
                                   "khong_co_duong_di"] + ["thanh_cong"] * 6,
        "kc_dai_hoc_duong_di_m": [500, 1000, np.nan, 5000, 6000,
                                    999, 3000, 7000, 1500],
        "kc_dai_hoc_haversine_m": [400, 800, np.nan, 4000, 5500,
                                     800, 2500, 6500, 1200],
        "kc_dai_hoc_haversine_gan_nhat_m": [400, 800, np.nan, 4000,
                                               5500, 800, 2500, 6500, 1200],
        "ma_truong_gan_nhat": ["A", "A", None, "A", "A", "A", "A", "A", "A"],
        "ma_truong_haversine_gan_nhat": ["A", "A", None, "B", "A", "A",
                                            "A", "A", "A"],
        "co_noi_that_co_ban": pd.array([1, 1, 1, 1, 0, 1, 1, 1, None],
                                         dtype="Int8"),
        "co_cua_so": pd.array([1, 1, 1, 1, 0, 1, 1, 1, None], dtype="Int8"),
        "co_ban_cong": pd.array([0] * 8 + [None], dtype="Int8"),
        "khoang_cach_cho_m": [100] * 8 + [np.nan],
        "khoang_cach_cua_hang_tien_loi_m": [100] * 8 + [np.nan],
        "gia_thue_vnd_ngoai_le_p01_p99": [False] * 3 + [True] + [False] * 5,
        "dien_tich_m2_ngoai_le_p01_p99": [False] * 9,
    })


def test_tong_hop_mot_va_nhieu_cot() -> None:
    bang = pd.DataFrame({"quan": ["A", "A", "B"], "loai": ["x", "y", "x"],
                         "gia_thue_vnd": [100, 300, 500],
                         "gia_thue_m2": [10, 30, 50]})
    g1 = tong_hop(bang, ["quan"])
    assert g1.loc[g1.quan.eq("A"), "gia_m2_trung_vi"].iloc[0] == 20
    assert g1.loc[g1.quan.eq("A"), "gia_thue_trung_binh"].iloc[0] == 200
    g2 = tong_hop(bang, ["quan", "loai"])
    assert len(g2) == 3
    assert g2.so_tin.eq(1).all()
    assert g2.gia_m2_do_lech_chuan.isna().all()


def test_q1_chenh_3_so_voi_2_va_khong_tao_nhom_0() -> None:
    bo = BoPhanTich()
    bang = bo.phan_tich_tien_ich(mau())
    assert not bang.diem_tich_hop_tien_ich.eq(0).any()
    room = bang.loc[bang.loai_hinh.eq("Phòng trọ")]
    assert room.loc[room.diem_tich_hop_tien_ich.eq(2), "gia_m2_trung_vi"].iloc[0] == 150
    assert room.loc[room.diem_tich_hop_tien_ich.eq(3), "gia_m2_trung_vi"].iloc[0] == 400
    answer = bo.tra_loi_cau_hoi(mau())
    assert answer["q1_phong_tro_chenh_trung_vi_vnd_m2"] == 250
    assert answer["q1_phong_tro_chenh_pct"] == pytest.approx(166.6667, abs=.0001)
    assert answer["q1_can_ho_chenh_trung_vi_vnd_m2"] == 100


def test_moc_khoang_cach_bien_trai() -> None:
    bang = BoPhanTich().phan_tich_khoang_cach(mau())
    assert bang.loc[bang.nhom_khoang_cach.eq("duoi_1km"), "so_tin"].sum() == 2
    assert bang.loc[bang.nhom_khoang_cach.eq("tu_1_den_duoi_2km"), "so_tin"].sum() == 2
    assert bang.loc[bang.nhom_khoang_cach.eq("tu_3_den_duoi_5km"), "so_tin"].sum() == 1
    assert bang.loc[bang.nhom_khoang_cach.eq("tu_5km_tro_len"), "so_tin"].sum() == 3


def test_doi_chieu_khoang_cach_co_du_mau_va_mau_nho() -> None:
    bo = BoPhanTich()
    ket_qua = bo.tra_loi_cau_hoi(mau())
    assert ket_qua["q2_phong_tro_chenh_duoi_1km_so_voi_5km_vnd_m2"] is None
    assert ket_qua["q2_phong_tro_doi_chieu_khoang_cach_trang_thai"] == (
        "khong_du_mau_hai_nhom"
    )
    bo.muc = {**bo.muc, "mau_nho_can_canh_bao": 1}
    ket_qua = bo.tra_loi_cau_hoi(mau())
    assert ket_qua["q2_phong_tro_chenh_duoi_1km_so_voi_5km_vnd_m2"] == -175
    assert ket_qua["q2_phong_tro_chenh_duoi_1km_so_voi_5km_pct"] == pytest.approx(
        -63.6364, abs=.0001
    )


def test_tuong_quan_pearson_spearman_va_bien_khong_doi() -> None:
    bang = mau().iloc[[0, 1, 3]].copy()
    bang["kc_dai_hoc_duong_di_m"] = [1000, 2000, 3000]
    bang["kc_dai_hoc_haversine_m"] = [800, 1600, 2400]
    bang["gia_thue_m2"] = [10, 20, 30]
    kq = BoPhanTich().tuong_quan(bang)
    overall = kq.loc[kq.cap_nhom.eq("toan_bo") & kq.phuong_phap.eq("dijkstra")]
    assert overall.pearson.iloc[0] == pytest.approx(1)
    assert overall.spearman.iloc[0] == pytest.approx(1)
    bang["gia_thue_m2"] = 10
    assert BoPhanTich().tuong_quan(bang).loc[0, "trang_thai"] == "bien_khong_doi"


def test_so_sanh_cung_truong_va_ti_so_mau_duong() -> None:
    bang = BoPhanTich().so_sanh_haversine_dijkstra(mau())
    overall = bang.loc[bang.loai_hinh.eq("tat_ca")].iloc[0]
    assert overall["so_tin"] == 8
    assert overall["so_chon_truong_khac"] == 1
    assert overall["so_truong_chon_ngoai_3km"] == 3
    assert overall["ty_so_duong_chim_bay_trung_vi"] > 1


def test_do_phu_va_cau_hoi_doc_lap() -> None:
    bo = BoPhanTich()
    bang = mau()
    assert len(bo.loc_cau_hoi(bang, 1)) == 8
    assert len(bo.loc_cau_hoi(bang, 2)) == 8
    assert 2 in bo.loc_cau_hoi(bang, 1).index
    assert 2 not in bo.loc_cau_hoi(bang, 2).index
    assert 8 not in bo.loc_cau_hoi(bang, 1).index
    assert 8 in bo.loc_cau_hoi(bang, 2).index
    phu = bo.do_phu_tien_ich(bang)
    assert phu.loc[phu.loai_hinh.eq("Phòng trọ"), "so_tin_chua_ro_tien_ich"].iloc[0] == 1


def test_ngoai_le_chi_loai_tam_trong_do_nhay() -> None:
    goc = mau()
    ban_sao = goc.copy(deep=True)
    kq = BoPhanTich().phan_tich_do_nhay(goc)
    pd.testing.assert_frame_equal(goc, ban_sao)
    room = kq.loc[kq.cau_hoi.eq("Q1") & kq.loai_hinh.eq("Phòng trọ")]
    assert room.loc[room.phuong_an.eq("tat_ca"),
                    "chenh_trung_vi_diem_3_tru_2"].iloc[0] == 250
    assert room.loc[room.phuong_an.eq("bo_co_ngoai_le"),
                    "chenh_trung_vi_diem_3_tru_2"].iloc[0] == 150


def test_rong_thieu_cot_toan_thieu_va_json() -> None:
    bo = BoPhanTich()
    rong = mau().iloc[:0]
    assert bo.phan_tich_tien_ich(rong).empty
    assert bo.phan_tich_khoang_cach(rong).empty
    assert json.dumps(tra_loi_cau_hoi(rong), allow_nan=False)
    with pytest.raises(LoiDuLieu, match="gia_thue_vnd"):
        bo.phan_tich_tien_ich(mau().drop(columns="gia_thue_vnd"))
    toan_thieu = mau().copy()
    toan_thieu["gia_thue_m2"] = np.nan
    assert bo.loc_cau_hoi(toan_thieu, 1).empty
    assert bo.loc_cau_hoi(toan_thieu, 2).empty
    assert json.dumps(tra_loi_cau_hoi(toan_thieu), allow_nan=False)


def test_tao_bang_khong_sua_dau_vao() -> None:
    goc = mau()
    ban_sao = goc.copy(deep=True)
    bang = BoPhanTich().tao_cac_bang(goc)
    pd.testing.assert_frame_equal(goc, ban_sao)
    assert set(bang) == {"b1", "b2", "b2b", "b3", "b4", "b5", "b6", "b7"}
