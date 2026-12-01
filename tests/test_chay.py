"""Kiểm thử CLI và điều phối bằng tệp mẫu, không dùng data/ thật hoặc mạng."""

import json
import os
from pathlib import Path
import subprocess
import sys

import networkx as nx
import pandas as pd
import pytest
import yaml

import chay
from src.campus_rent.cau_hinh import CauHinh as CauHinhThat


@pytest.fixture
def cau_hinh_tam(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> CauHinhThat:
    """Sao chép cấu hình thật nhưng chuyển tất cả tệp vào tmp_path."""
    tep_goc = Path(chay.__file__).parent / "cau_hinh.yaml"
    noi_dung = yaml.safe_load(tep_goc.read_text(encoding="utf-8"))
    noi_dung["duong_dan"].update({
        "tin_dang": "nguon/tin.csv", "truong_dai_hoc": "nguon/truong.json",
        "tien_ich": "nguon/tien_ich.json", "thong_tin_quan_huyen": "nguon/quan.csv",
        "mang_luoi_duong": "nguon/duong.graphml",
        "tin_dang_phan_tich": "ra/processed.csv", "hinh": "ra/hinh",
        "bang": "ra/bang", "tom_tat": "ra/tom_tat.json",
        "nhat_ky": "ra/nhat_ky.log",
    })
    noi_dung["phan_tich"]["bang_ket_qua"] = {
        ma: f"ra/bang/{ma}.csv" for ma in noi_dung["phan_tich"]["bang_ket_qua"]
    }
    tep = tmp_path / "cau_hinh_khac.yaml"
    tep.write_text(yaml.safe_dump(noi_dung, allow_unicode=True), encoding="utf-8")
    cau_hinh = CauHinhThat(tep)
    cau_hinh._thu_muc_goc = tmp_path
    monkeypatch.setattr(chay, "CauHinh", lambda _: cau_hinh)
    monkeypatch.setattr(chay, "THU_MUC_GOC", tmp_path)
    return cau_hinh


def test_import_khong_chay_pipeline(tmp_path: Path) -> None:
    env = {**os.environ, "PYTHONPATH": str(Path(chay.__file__).parent)}
    ket_qua = subprocess.run([sys.executable, "-c", "import chay"], cwd=tmp_path,
                             env=env, capture_output=True, text=True, check=False)
    assert ket_qua.returncode == 0
    assert ket_qua.stdout == "" and ket_qua.stderr == ""
    assert not list(tmp_path.iterdir())


def test_argparse_nam_giai_doan_va_sai_tham_so() -> None:
    for ten in chay.CAC_GIAI_DOAN:
        assert chay.phan_tich_tham_so_dong_lenh(["--giai-doan", ten]).giai_doan == ten
    with pytest.raises(SystemExit) as loi:
        chay.phan_tich_tham_so_dong_lenh(["--giai-doan", "khac"])
    assert loi.value.code != 0


def test_nap_nguon_mau_giu_thieu_va_quan_tuy_chon(
    tmp_path: Path, cau_hinh_tam: CauHinhThat, capsys: pytest.CaptureFixture[str],
) -> None:
    nguon = tmp_path / "nguon"
    nguon.mkdir()
    pd.DataFrame({"ma_tin": ["x", "y"], "gia_thue_vnd": [1, None]}).to_csv(
        nguon / "tin.csv", index=False)
    (nguon / "truong.json").write_text('[{"ma_truong":"A"}]', encoding="utf-8")
    (nguon / "tien_ich.json").write_text('[{"ma_tien_ich":"B"}]', encoding="utf-8")
    cau_hinh_tam._noi_dung["luoc_do"]["nguon_tin_dang"][
        "cot_bat_buoc_du_kien"] = ["ma_tin", "gia_thue_vnd"]
    bo = chay.DieuPhoiDuongOng(tmp_path / "cau_hinh_khac.yaml")
    bo.chay("nap")
    assert capsys.readouterr().out.strip() == "[xong] nap"
    assert bo.so_dong_tho == 2
    assert "thong_tin_quan_huyen" not in bo.nguon_da_dung
    assert "tin_dang" in bo.nguon_da_dung
    assert bo.mo_ta_nguon["tin_dang"]["so_dong"] == 2
    assert cau_hinh_tam.lay_duong_dan("nhat_ky").is_file()
    assert not cau_hinh_tam.lay_duong_dan("tin_dang_phan_tich").exists()


def test_thieu_nguon_va_processed_bao_cach_khac_phuc(
    tmp_path: Path, cau_hinh_tam: CauHinhThat, capsys: pytest.CaptureFixture[str],
) -> None:
    tep_tom_tat = cau_hinh_tam.lay_duong_dan("tom_tat")
    tep_tom_tat.parent.mkdir(parents=True)
    tep_tom_tat.write_text('{"lan_truoc":true}', encoding="utf-8")
    assert chay.main(["--giai-doan", "nap", "--cau-hinh", "cau_hinh_khac.yaml"]) == 1
    assert "tin.csv" in capsys.readouterr().err
    assert chay.main(["--giai-doan", "phan-tich"]) == 1
    assert "lam-sach" in capsys.readouterr().err
    assert chay.main(["--giai-doan", "bieu-do"]) == 1
    assert "lam-sach" in capsys.readouterr().err
    assert tep_tom_tat.read_text(encoding="utf-8") == '{"lan_truoc":true}'


def test_cau_hinh_duoc_truyen_cho_phan_tich_va_bieu_do(
    tmp_path: Path, cau_hinh_tam: CauHinhThat, monkeypatch: pytest.MonkeyPatch,
) -> None:
    tep = cau_hinh_tam.lay_duong_dan("tin_dang_phan_tich")
    tep.parent.mkdir(parents=True)
    pd.DataFrame({"ma_tin": ["x"], "gia_thue_m2": [2]}).to_csv(tep, index=False)
    da_nhan = []

    class PhanTichGia:
        def __init__(self, cau_hinh: CauHinhThat) -> None:
            da_nhan.append(cau_hinh)

        def tao_cac_bang(self, df: pd.DataFrame) -> dict[str, pd.DataFrame]:
            return {"b1": pd.DataFrame({"so_tin": [len(df)]})}

        def tra_loi_cau_hoi(self, df: pd.DataFrame) -> dict[str, object]:
            return {"so_tin_q1": 1, "so_tin_q2": 0}

    class BieuDoGia:
        def __init__(self, thu_muc: Path, cau_hinh: CauHinhThat,
                     phan_tich: PhanTichGia) -> None:
            da_nhan.append(cau_hinh)
            assert thu_muc == cau_hinh.lay_duong_dan("hinh")

        def ve_tat_ca(self, df: pd.DataFrame) -> list[Path]:
            tep_hinh = cau_hinh_tam.lay_duong_dan("hinh") / "h1.png"
            tep_hinh.parent.mkdir(parents=True)
            tep_hinh.write_bytes(b"png")
            return [tep_hinh]

    monkeypatch.setattr(chay, "BoPhanTich", PhanTichGia)
    monkeypatch.setattr(chay, "BoVeBieuDo", BieuDoGia)
    bo = chay.DieuPhoiDuongOng(tmp_path / "cau_hinh_khac.yaml")
    bo.chay("phan-tich")
    bo.chay("bieu-do")
    assert da_nhan == [cau_hinh_tam] * 3
    assert bo.bang_da_tao == ["ra/bang/b1.csv"]
    assert bo.hinh_da_tao == ["ra/hinh/h1.png"]


def test_lam_sach_tich_hop_voi_do_thi_nho_offline(
    tmp_path: Path, cau_hinh_tam: CauHinhThat, monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    nguon = tmp_path / "nguon"
    nguon.mkdir()
    pd.DataFrame({
        "ma_tin": ["goc-1", "goc-2"], "ad_id": ["a", "b"],
        "ngay_dang": [1_700_000_000_000] * 2, "category": [1, 1],
        "loai_hinh": ["Phòng trọ", "Căn hộ/Chung cư"],
        "quan_huyen": ["Quận 1"] * 2,
        "gia_thue_vnd": [2_000_000, 3_000_000], "dien_tich_m2": [20, 30],
        "co_noi_that": [1, 1], "tieu_de_tin": ["Có cửa sổ"] * 2,
        "mo_ta": ["", ""], "latitude": [10.8] * 2,
        "longitude": [106.700] * 2,
    }).to_csv(nguon / "tin.csv", index=False)
    (nguon / "truong.json").write_text(json.dumps([{
        "ma_truong": "S", "ten_truong": "Trường S", "quan_huyen": "Quan 1",
        "so_truong_dai_hoc": 1, "latitude": 10.8, "longitude": 106.705,
    }], ensure_ascii=False), encoding="utf-8")
    (nguon / "tien_ich.json").write_text(json.dumps([{
        "ma_tien_ich": "C1", "loai_tien_ich": "cho", "latitude": 10.8,
        "longitude": 106.700, "trong_tphcm": True, "quan_huyen": "Quan 1",
    }]), encoding="utf-8")
    do_thi = nx.MultiDiGraph(crs="EPSG:4326")
    do_thi.add_node(1, x=106.700, y=10.8)
    do_thi.add_node(2, x=106.705, y=10.8)
    do_thi.add_edge(1, 2, length=600)

    class NguonDoThiMau:
        def __init__(self, tep: Path) -> None:
            assert tep == cau_hinh_tam.lay_duong_dan("mang_luoi_duong")

        def nap(self) -> nx.MultiDiGraph:
            return do_thi

    monkeypatch.setattr(chay, "NguonGraphML", NguonDoThiMau)
    cau_hinh_tam._noi_dung["hop_nhat"]["ma_tin_noi_bo_tien_to"] = "TMP"
    bo = chay.DieuPhoiDuongOng(tmp_path / "cau_hinh_khac.yaml")
    bo.chay("lam-sach")
    assert capsys.readouterr().out.strip() == "[xong] lam-sach"
    bang = pd.read_csv(cau_hinh_tam.lay_duong_dan("tin_dang_phan_tich"))
    assert bang.shape[0] == 2 and bang.ma_tin.is_unique
    assert bang.ma_tin.str.startswith("TMP").all()
    assert set(bang.columns).isdisjoint({"ad_id", "mo_ta", "latitude", "longitude"})
    assert bo.thong_ke is not None and len(bo.thong_ke) == 4
    assert bo.bao_cao_hop_nhat["so_dong_cau_hoi_2"] == 2


def test_tat_ca_thu_tu_bon_dong_va_json_13_khoa(
    tmp_path: Path, cau_hinh_tam: CauHinhThat, monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    thu_tu = []

    def nap(self: chay.DieuPhoiDuongOng) -> dict[str, pd.DataFrame]:
        thu_tu.append("nap")
        self.so_dong_tho = 2
        print("[xong] nap")
        return {"tin_dang": pd.DataFrame({"ma_tin": ["a", "b"]})}

    def sach(self: chay.DieuPhoiDuongOng, _: object) -> pd.DataFrame:
        thu_tu.append("lam-sach")
        self.so_dong_sach = 2
        self.thong_ke = dict.fromkeys(("gia_tri_thieu", "ban_ghi_trung",
                                       "kieu_sai", "danh_muc_chuan_hoa"), 0)
        print("[xong] lam-sach")
        return pd.DataFrame({"ma_tin": ["a", "b"]})

    def phan_tich(self: chay.DieuPhoiDuongOng, _: object) -> dict[str, object]:
        thu_tu.append("phan-tich")
        self.ket_qua = {"q1": 1.0, "q2": 2.0, "so_tin_q1": 2}
        self.bang_da_tao = ["ra/bang/b1.csv"]
        print("[xong] phan-tich")
        return self.ket_qua

    def bieu_do(self: chay.DieuPhoiDuongOng, _: object) -> list[str]:
        thu_tu.append("bieu-do")
        self.hinh_da_tao = ["ra/hinh/h1.png"]
        print("[xong] bieu-do")
        return self.hinh_da_tao

    for ten, ham in (("chay_nap", nap), ("chay_lam_sach", sach),
                     ("chay_phan_tich", phan_tich), ("chay_bieu_do", bieu_do)):
        monkeypatch.setattr(chay.DieuPhoiDuongOng, ten, ham)
    bo = chay.DieuPhoiDuongOng(tmp_path / "cau_hinh_khac.yaml")
    bo.chay("tat-ca")
    assert thu_tu == ["nap", "lam-sach", "phan-tich", "bieu-do"]
    assert capsys.readouterr().out.splitlines() == [f"[xong] {x}" for x in thu_tu]
    with cau_hinh_tam.lay_duong_dan("tom_tat").open(encoding="utf-8") as luong:
        tom_tat = json.load(luong)
    assert len(tom_tat) == 13
    assert set(tom_tat["thong_ke_lam_sach"]) == {
        "gia_tri_thieu", "ban_ghi_trung", "kieu_sai", "danh_muc_chuan_hoa"
    }
    assert tom_tat["bang"] == ["ra/bang/b1.csv"]
    assert tom_tat["hinh"] == ["ra/hinh/h1.png"]
    assert tom_tat["nhom"] == "Nhóm 27"
