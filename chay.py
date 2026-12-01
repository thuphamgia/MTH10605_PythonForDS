"""CLI điều phối bốn giai đoạn; tham khảo cấu trúc CLI trong project mẫu/chay.py."""

import argparse
import gc
import json
import logging
from pathlib import Path
import platform
import random
import sys
import time
from typing import Any

import numpy as np
import pandas as pd

from src.campus_rent.bieu_do import BoVeBieuDo
from src.campus_rent.cau_hinh import CauHinh
from src.campus_rent.lam_sach import (
    BoHopNhatDuLieu, BoLamSach, BoTimTruongGanNhat,
    BoTinhTienIchXungQuanh, BoTrichXuatTienIch,
    KhoangCachDijkstra, KhoangCachHaversine,
)
from src.campus_rent.lop_co_so import LoiDuLieu
from src.campus_rent.nap import BoNapDuLieu, NguonCSV, NguonGraphML, NguonJSON
from src.campus_rent.phan_tich import BoPhanTich


THU_MUC_GOC = Path(__file__).resolve().parent
CAC_GIAI_DOAN = ("nap", "lam-sach", "phan-tich", "bieu-do", "tat-ca")


class DieuPhoiDuongOng:
    """Giữ cấu hình và dữ liệu nạp một lần cho các giai đoạn được chọn."""

    def __init__(self, duong_dan_cau_hinh: str | Path = "cau_hinh.yaml") -> None:
        """Đọc cấu hình được chọn và thiết lập logger riêng cho pipeline."""
        self.cau_hinh = CauHinh(duong_dan_cau_hinh)
        random.seed(self.cau_hinh.seed)
        np.random.seed(self.cau_hinh.seed)
        self.logger = logging.getLogger(f"campus_rent.cli.{id(self)}")
        self.logger.setLevel(logging.INFO)
        self.logger.propagate = False
        self.logger.addHandler(logging.NullHandler())
        self.thoi_gian: dict[str, float] = {}
        self.thong_ke: dict[str, int] | None = None
        self.bao_cao_lam_sach: dict[str, int] = {}
        self.bao_cao_hop_nhat: dict[str, float | int] = {}
        self.nguon_da_dung: dict[str, str] = {}
        self.mo_ta_nguon: dict[str, dict[str, str | int]] = {}
        self.bang_da_tao: list[str] = []
        self.hinh_da_tao: list[str] = []
        self.ket_qua: dict[str, object] = {}
        self.so_dong_tho: int | None = None
        self.so_dong_sach: int | None = None

    def _duong_dan_tuong_doi(self, tep: Path) -> str:
        """Trả đường dẫn POSIX tương đối với gốc repository."""
        try:
            return tep.resolve().relative_to(THU_MUC_GOC).as_posix()
        except ValueError as loi:
            raise LoiDuLieu(f"Đường dẫn nằm ngoài repository: {tep}") from loi

    def _ghi_log(self) -> None:
        """Mở log UTF-8 tại đường dẫn cấu hình, không thay logger toàn cục."""
        tep = self.cau_hinh.lay_duong_dan("nhat_ky")
        tep.parent.mkdir(parents=True, exist_ok=True)
        handler = logging.FileHandler(tep, mode="a", encoding="utf-8")
        handler.setFormatter(logging.Formatter(
            "%(asctime)s | %(levelname)s | %(message)s", "%Y-%m-%d %H:%M:%S"
        ))
        self.logger.addHandler(handler)
        self.logger.info("Bắt đầu lần chạy; cấu hình=%s",
                         self.cau_hinh._duong_dan.name)

    def _dong_log(self) -> None:
        """Đóng các FileHandler của lần chạy để không giữ tệp."""
        for handler in list(self.logger.handlers):
            if isinstance(handler, logging.FileHandler):
                self.logger.removeHandler(handler)
                handler.close()

    def _nguon_bang(self) -> BoNapDuLieu:
        """Tạo bộ nạp nguồn bảng theo YAML; quận/huyện là tùy chọn."""
        cot = self.cau_hinh.lay("luoc_do", "nguon_tin_dang", "cot_bat_buoc_du_kien")
        nguon = {
            "tin_dang": NguonCSV(self.cau_hinh.lay_duong_dan("tin_dang"), cot),
            "truong_dai_hoc": NguonJSON(self.cau_hinh.lay_duong_dan("truong_dai_hoc")),
            "tien_ich": NguonJSON(self.cau_hinh.lay_duong_dan("tien_ich")),
        }
        tep_quan = self.cau_hinh.lay_duong_dan("thong_tin_quan_huyen")
        if tep_quan.exists():
            nguon["thong_tin_quan_huyen"] = NguonCSV(tep_quan)
        else:
            self.logger.warning("Nguồn quận/huyện tùy chọn chưa có: %s",
                                self._duong_dan_tuong_doi(tep_quan))
        return BoNapDuLieu(nguon)

    def chay_nap(self) -> dict[str, pd.DataFrame]:
        """Nạp CSV/JSON, giữ nguyên khuyết tật nguồn; không nạp GraphML."""
        bat_dau = time.perf_counter()
        self.logger.info("Bắt đầu nap")
        bo_nap = self._nguon_bang()
        ten_nguon = ["tin_dang", "truong_dai_hoc", "tien_ich"]
        if self.cau_hinh.lay_duong_dan("thong_tin_quan_huyen").exists():
            ten_nguon.append("thong_tin_quan_huyen")
        ket_qua = {}
        for ten in ten_nguon:
            bang = bo_nap.nap(ten)
            if not isinstance(bang, pd.DataFrame):
                raise LoiDuLieu(f"Nguồn {ten} không phải bảng dữ liệu")
            ket_qua[ten] = bang
            duong_dan = self.cau_hinh.lay_duong_dan(ten)
            self.nguon_da_dung[ten] = self._duong_dan_tuong_doi(duong_dan)
            self.mo_ta_nguon[ten] = {
                "duong_dan": self.nguon_da_dung[ten],
                "so_dong": len(bang), "so_cot": len(bang.columns),
            }
            self.logger.info("Nguồn %s: %s, %d dòng x %d cột", ten,
                             self.nguon_da_dung[ten], *bang.shape)
        self.so_dong_tho = len(ket_qua["tin_dang"])
        self.thoi_gian["nap"] = time.perf_counter() - bat_dau
        self.logger.info("Kết thúc nap: %.2f giây", self.thoi_gian["nap"])
        print("[xong] nap")
        return ket_qua

    def chay_lam_sach(
        self, cac_bang: dict[str, pd.DataFrame] | None = None,
    ) -> pd.DataFrame:
        """Làm sạch và hợp nhất, đọc GraphML đúng một lần trong giai đoạn."""
        bat_dau = time.perf_counter()
        self.logger.info("Bắt đầu lam-sach")
        if cac_bang is None:
            cac_bang = self._nap_bang_khong_in()
        tin = cac_bang["tin_dang"]
        self.so_dong_tho = len(tin)
        bo_sach = BoLamSach(self.cau_hinh)
        sach_tam = bo_sach.lam_sach(tin)
        self.thong_ke = bo_sach.thong_ke(tin, sach_tam)
        del sach_tam
        tep_graph = self.cau_hinh.lay_duong_dan("mang_luoi_duong")
        self.logger.info("Bắt đầu nạp GraphML: %s", self._duong_dan_tuong_doi(tep_graph))
        graph = NguonGraphML(tep_graph).nap()
        self.nguon_da_dung["mang_luoi_duong"] = self._duong_dan_tuong_doi(tep_graph)
        self.mo_ta_nguon["mang_luoi_duong"] = {
            "duong_dan": self.nguon_da_dung["mang_luoi_duong"],
            "so_node": graph.number_of_nodes(), "so_canh": graph.number_of_edges(),
        }
        self.logger.info("GraphML: %d node, %d cạnh", graph.number_of_nodes(),
                         graph.number_of_edges())
        bo_tim = None
        bo_hop = None
        try:
            bo_tim = BoTimTruongGanNhat(
                cac_bang["truong_dai_hoc"], KhoangCachHaversine(),
                KhoangCachDijkstra(graph, self.cau_hinh), self.cau_hinh,
            )
            bo_hop = BoHopNhatDuLieu(
                bo_sach, BoTrichXuatTienIch(self.cau_hinh),
                BoTinhTienIchXungQuanh(cac_bang["tien_ich"], self.cau_hinh),
                bo_tim, cac_bang["truong_dai_hoc"], self.cau_hinh,
            )
            bang = bo_hop.hop_nhat(tin)
            self.bao_cao_lam_sach = dict(bo_sach.bao_cao)
            self.bao_cao_hop_nhat = dict(bo_hop.bao_cao)
        finally:
            del bo_hop, bo_tim, graph
            gc.collect()
            self.logger.info("Đã giải phóng tham chiếu GraphML")
        if bang["ma_tin"].isna().any() or bang["ma_tin"].duplicated().any():
            raise LoiDuLieu("Processed không bảo đảm một dòng trên mỗi ma_tin")
        cam = {"ad_id", "mo_ta", "tieu_de_tin", "latitude", "longitude",
               "phuong_xa", "dia_chi"}
        if cam.intersection(bang.columns):
            raise LoiDuLieu("Processed còn cột định danh hoặc tọa độ nguồn")
        tep = self.cau_hinh.lay_duong_dan("tin_dang_phan_tich")
        tep.parent.mkdir(parents=True, exist_ok=True)
        bang.to_csv(tep, index=False, encoding="utf-8")
        self.so_dong_sach = len(bang)
        self.logger.info("Processed: %s, %d dòng x %d cột", self._duong_dan_tuong_doi(
            tep), *bang.shape)
        self.logger.info("Khuyết tật nguồn: %s", self.thong_ke)
        self.logger.info("Loại theo nguyên nhân và điều kiện sử dụng: %s",
                         self.bao_cao_lam_sach)
        self.logger.info("Hợp nhất, Q1/Q2 và thời gian con: %s", self.bao_cao_hop_nhat)
        self.logger.info("Định tuyến: %s", bang["trang_thai_dinh_tuyen"].value_counts(
            dropna=False).to_dict())
        self.thoi_gian["lam-sach"] = time.perf_counter() - bat_dau
        self.logger.info("Kết thúc lam-sach: %.2f giây", self.thoi_gian["lam-sach"])
        print("[xong] lam-sach")
        return bang

    def _nap_bang_khong_in(self) -> dict[str, pd.DataFrame]:
        """Nạp nguồn cho lam-sach độc lập, không in thêm dòng [xong]."""
        bo_nap = self._nguon_bang()
        ket_qua = {}
        for ten in ("tin_dang", "truong_dai_hoc", "tien_ich"):
            bang = bo_nap.nap(ten)
            if not isinstance(bang, pd.DataFrame):
                raise LoiDuLieu(f"Nguồn {ten} không phải bảng dữ liệu")
            ket_qua[ten] = bang
            tep = self.cau_hinh.lay_duong_dan(ten)
            self.nguon_da_dung[ten] = self._duong_dan_tuong_doi(tep)
            self.mo_ta_nguon[ten] = {
                "duong_dan": self.nguon_da_dung[ten],
                "so_dong": len(bang), "so_cot": len(bang.columns),
            }
            self.logger.info("Nguồn %s: %s, %d dòng x %d cột", ten,
                             self.nguon_da_dung[ten], *bang.shape)
        tep_quan = self.cau_hinh.lay_duong_dan("thong_tin_quan_huyen")
        if tep_quan.exists():
            ket_qua["thong_tin_quan_huyen"] = bo_nap.nap("thong_tin_quan_huyen")
            self.nguon_da_dung["thong_tin_quan_huyen"] = (
                self._duong_dan_tuong_doi(tep_quan))
            quan = ket_qua["thong_tin_quan_huyen"]
            self.mo_ta_nguon["thong_tin_quan_huyen"] = {
                "duong_dan": self.nguon_da_dung["thong_tin_quan_huyen"],
                "so_dong": len(quan), "so_cot": len(quan.columns),
            }
        return ket_qua

    def _doc_processed(self) -> pd.DataFrame:
        """Đọc kết quả tiền xử lý khi chạy riêng phân tích hoặc biểu đồ."""
        tep = self.cau_hinh.lay_duong_dan("tin_dang_phan_tich")
        if not tep.is_file():
            raise LoiDuLieu("Thiếu bảng processed; hãy chạy --giai-doan lam-sach trước: "
                            + self._duong_dan_tuong_doi(tep))
        bang = NguonCSV(tep).nap()
        self.so_dong_sach = len(bang)
        self.logger.info("Đọc processed: %s, %d dòng x %d cột",
                         self._duong_dan_tuong_doi(tep), *bang.shape)
        return bang

    def chay_phan_tich(self, bang: pd.DataFrame | None = None) -> dict[str, object]:
        """Xuất tám bảng và trả các kết quả vô hướng cho Q1/Q2."""
        bat_dau = time.perf_counter()
        self.logger.info("Bắt đầu phan-tich")
        if bang is None:
            bang = self._doc_processed()
        bo = BoPhanTich(self.cau_hinh)
        cac_bang = bo.tao_cac_bang(bang)
        self.ket_qua = bo.tra_loi_cau_hoi(bang)
        self.bang_da_tao = []
        for ma, gia_tri in cac_bang.items():
            tep_tuong_doi = self.cau_hinh.lay("phan_tich", "bang_ket_qua", ma)
            tep_con = Path(tep_tuong_doi)
            if tep_con.is_absolute() or ".." in tep_con.parts:
                raise LoiDuLieu(f"Đường dẫn bảng {ma} phải tương đối trong repository")
            tep = THU_MUC_GOC / tep_con
            tep.parent.mkdir(parents=True, exist_ok=True)
            gia_tri.to_csv(tep, index=False, encoding="utf-8")
            self.bang_da_tao.append(self._duong_dan_tuong_doi(tep))
            self.logger.info("Bảng %s: %s, %d dòng x %d cột", ma,
                             self.bang_da_tao[-1], *gia_tri.shape)
        self.logger.info("Đủ điều kiện Q1=%s, Q2=%s",
                         self.ket_qua["so_tin_q1"], self.ket_qua["so_tin_q2"])
        self.thoi_gian["phan-tich"] = time.perf_counter() - bat_dau
        self.logger.info("Kết thúc phan-tich: %.2f giây", self.thoi_gian["phan-tich"])
        print("[xong] phan-tich")
        return self.ket_qua

    def chay_bieu_do(self, bang: pd.DataFrame | None = None) -> list[str]:
        """Xuất PNG từ processed bằng cùng cấu hình với BoPhanTich."""
        bat_dau = time.perf_counter()
        self.logger.info("Bắt đầu bieu-do")
        if bang is None:
            bang = self._doc_processed()
        bo = BoVeBieuDo(self.cau_hinh.lay_duong_dan("hinh"), self.cau_hinh,
                        BoPhanTich(self.cau_hinh))
        tep = bo.ve_tat_ca(bang)
        self.hinh_da_tao = [self._duong_dan_tuong_doi(p) for p in tep]
        for duong_dan in self.hinh_da_tao:
            self.logger.info("Hình: %s", duong_dan)
        self.thoi_gian["bieu-do"] = time.perf_counter() - bat_dau
        self.logger.info("Kết thúc bieu-do: %.2f giây", self.thoi_gian["bieu-do"])
        print("[xong] bieu-do")
        return self.hinh_da_tao

    def _tao_tom_tat(self, tong_giay: float) -> dict[str, Any]:
        """Lập đúng 13 khóa mục 5.4 từ lần chạy hiện tại."""
        du_an = self.cau_hinh.lay("du_an")
        nhom = du_an.get("nhom")
        thanh_vien = du_an.get("thanh_vien")
        if not isinstance(nhom, str) or not nhom.strip() or not isinstance(
            thanh_vien, list
        ) or not thanh_vien:
            raise LoiDuLieu("Thiếu mã nhóm hoặc danh sách MSSV đã xác nhận trong YAML")
        thong_ke = self.thong_ke
        if thong_ke is None or self.so_dong_tho is None or self.so_dong_sach is None:
            raise LoiDuLieu("Thiếu thống kê của lần chạy tat-ca hiện tại")
        return {
            "nhom": nhom, "thanh_vien": thanh_vien,
            "cau_hoi": (self.cau_hinh.lay("phan_tich", "cau_hoi_1") + " "
                         + self.cau_hinh.lay("phan_tich", "cau_hoi_2")),
            "nguon_du_lieu": dict(self.mo_ta_nguon),
            "so_dong_tho": self.so_dong_tho, "so_dong_sach": self.so_dong_sach,
            "thong_ke_lam_sach": thong_ke, "ket_qua": self.ket_qua,
            "hinh": list(self.hinh_da_tao), "bang": list(self.bang_da_tao),
            "seed": self.cau_hinh.seed,
            "phien_ban_python": platform.python_version(),
            "thoi_gian_chay_giay": round(tong_giay, 3),
        }

    def _ghi_tom_tat(self, tom_tat: dict[str, Any]) -> None:
        """Ghi JSON nghiêm ngặt qua tệp tạm, đọc lại rồi mới thay tệp cũ."""
        tep = self.cau_hinh.lay_duong_dan("tom_tat")
        tep.parent.mkdir(parents=True, exist_ok=True)
        tam = tep.with_suffix(tep.suffix + ".tmp")
        try:
            with tam.open("w", encoding="utf-8") as luong:
                json.dump(tom_tat, luong, ensure_ascii=False, indent=2, allow_nan=False)
            with tam.open(encoding="utf-8") as luong:
                if json.load(luong) != tom_tat:
                    raise LoiDuLieu("Không đọc lại được tóm tắt JSON")
            tam.replace(tep)
        finally:
            tam.unlink(missing_ok=True)
        self.logger.info("Tóm tắt: %s", self._duong_dan_tuong_doi(tep))

    def chay(self, giai_doan: str) -> None:
        """Điều phối giai đoạn; tat-ca giữ bảng trong RAM qua bốn bước."""
        if giai_doan not in CAC_GIAI_DOAN:
            raise LoiDuLieu(f"Giai đoạn không hợp lệ: {giai_doan}")
        bat_dau = time.perf_counter()
        self._ghi_log()
        try:
            if giai_doan == "nap":
                self.chay_nap()
            elif giai_doan == "lam-sach":
                self.chay_lam_sach()
            elif giai_doan == "phan-tich":
                self.chay_phan_tich()
            elif giai_doan == "bieu-do":
                self.chay_bieu_do()
            else:
                bang_nguon = self.chay_nap()
                bang = self.chay_lam_sach(bang_nguon)
                del bang_nguon
                self.chay_phan_tich(bang)
                self.chay_bieu_do(bang)
                self._ghi_tom_tat(self._tao_tom_tat(
                    time.perf_counter() - bat_dau))
            self.logger.info("Kết thúc lần chạy: %.2f giây",
                             time.perf_counter() - bat_dau)
        except (LoiDuLieu, OSError, ValueError, TypeError, MemoryError) as loi:
            self.logger.error("Lần chạy thất bại: %s", loi)
            raise
        except Exception as loi:
            self.logger.error("Lỗi xử lý không dự kiến: %s", type(loi).__name__)
            raise
        finally:
            self._dong_log()


def phan_tich_tham_so_dong_lenh(argv: list[str] | None = None) -> argparse.Namespace:
    """Đọc đúng năm lựa chọn giai đoạn và đường dẫn YAML."""
    parser = argparse.ArgumentParser(description="Phân tích giá thuê gần tiện ích và đại học")
    parser.add_argument("--giai-doan", choices=CAC_GIAI_DOAN, default="tat-ca")
    parser.add_argument("--cau-hinh", default="cau_hinh.yaml")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Trả 0 khi thành công; lỗi đã xử lý chỉ hiện một thông báo tiếng Việt."""
    for luong in (sys.stdout, sys.stderr):
        if hasattr(luong, "reconfigure"):
            luong.reconfigure(encoding="utf-8")
    tham_so = phan_tich_tham_so_dong_lenh(argv)
    try:
        DieuPhoiDuongOng(tham_so.cau_hinh).chay(tham_so.giai_doan)
    except (LoiDuLieu, OSError, ValueError, TypeError, MemoryError) as loi:
        print(f"[lỗi] {loi}", file=sys.stderr)
        return 1
    except Exception as loi:
        print(f"[lỗi] Lỗi xử lý không dự kiến: {type(loi).__name__}",
              file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
