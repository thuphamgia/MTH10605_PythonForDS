"""Kiểm tra đọc YAML và giải quyết đường dẫn độc lập thư mục làm việc."""

from pathlib import Path

import pytest
import yaml

from src.campus_rent.cau_hinh import CauHinh
from src.campus_rent.lop_co_so import LoiDuLieu


def tao_cau_hinh_mau(tmp_path: Path) -> Path:
    """Tạo YAML nhỏ với đúng các nhóm cấu hình bắt buộc."""
    mau = {
        "du_an": {"ten": "Mau", "seed": 20262},
        "duong_dan": {"tin_dang": "data/raw/tin_dang.csv"},
        "luoc_do": {"nguon_tin_dang": {
            "cot": ["ma_tin"], "cot_bat_buoc_du_kien": ["ma_tin"],
            "truong_can_kiem_tra_truoc_nghiem_thu": [],
            "kieu_du_kien": {"ma_tin": "chuoi"},
        }},
        "lam_sach": {
            "gia_thue_vnd": {"min": None, "max": None},
            "dien_tich_m2": {"min": None, "max": None},
        },
        "chuan_hoa": {}, "tien_ich": {},
        "khoang_cach": {
            "ban_kinh_haversine_ban_dau_m": 3000,
            "trong_so_dijkstra": "length", "loai_mang": "walk",
        },
        "phan_tich": {}, "bieu_do": {"dinh_dang": "png", "dpi": 150},
        "nhat_ky": {"muc": "INFO"},
    }
    tep = tmp_path / "cau_hinh_mau.yaml"
    tep.write_text(yaml.safe_dump(mau, allow_unicode=True), encoding="utf-8")
    return tep


def test_yaml_hop_le_va_duong_dan(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Cấu hình đọc được và đường dẫn nguồn không phụ thuộc cwd."""
    tep = tao_cau_hinh_mau(tmp_path)
    monkeypatch.chdir(tmp_path)
    cau_hinh = CauHinh(tep)
    assert cau_hinh.seed == 20262
    assert cau_hinh.lay("du_an", "ten") == "Mau"
    assert cau_hinh.lay_duong_dan("tin_dang").name == "tin_dang.csv"
    assert "CauHinh" in repr(cau_hinh)


def test_yaml_thieu_hoac_sai_cu_phap(tmp_path: Path) -> None:
    """Báo LoiDuLieu cho tệp không tồn tại và YAML sai."""
    with pytest.raises(LoiDuLieu):
        CauHinh(tmp_path / "khong_co.yaml")
    tep = tmp_path / "sai.yaml"
    tep.write_text("du_an: [", encoding="utf-8")
    with pytest.raises(LoiDuLieu):
        CauHinh(tep)


def test_khoa_khong_ton_tai(tmp_path: Path) -> None:
    """Khóa lồng nhau không có được báo bằng ngoại lệ riêng."""
    cau_hinh = CauHinh(tao_cau_hinh_mau(tmp_path))
    with pytest.raises(LoiDuLieu, match="khong_co"):
        cau_hinh.lay("du_an", "khong_co")


@pytest.mark.parametrize("seed", [True, "20262", -1])
def test_seed_sai_kieu_hoac_mien(tmp_path: Path, seed: object) -> None:
    """Seed phải là số nguyên không âm và không phải bool."""
    tep = tao_cau_hinh_mau(tmp_path)
    mau = yaml.safe_load(tep.read_text(encoding="utf-8"))
    mau["du_an"]["seed"] = seed
    tep.write_text(yaml.safe_dump(mau), encoding="utf-8")
    with pytest.raises(LoiDuLieu, match="seed"):
        CauHinh(tep)


def test_tham_so_khong_hop_le(tmp_path: Path) -> None:
    """Bán kính không dương bị từ chối."""
    tep = tao_cau_hinh_mau(tmp_path)
    mau = yaml.safe_load(tep.read_text(encoding="utf-8"))
    mau["khoang_cach"]["ban_kinh_haversine_ban_dau_m"] = 0
    tep.write_text(yaml.safe_dump(mau), encoding="utf-8")
    with pytest.raises(LoiDuLieu, match="ban_kinh"):
        CauHinh(tep)
