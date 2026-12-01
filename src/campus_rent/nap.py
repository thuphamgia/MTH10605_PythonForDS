"""Nạp bảng CSV, JSON và đồ thị GraphML từ tệp cục bộ."""

import json
import warnings
from math import isfinite
from numbers import Real
from pathlib import Path
from typing import Any
from xml.etree.ElementTree import ParseError
from xml.etree import ElementTree as ET

import networkx as nx
import pandas as pd
from pyproj import CRS
from pyproj.exceptions import CRSError

from .lop_co_so import LoiDuLieu, NguonDuLieu


class NguonCSV(NguonDuLieu):
    """Đọc CSV thành DataFrame, giữ nguyên các dòng và mã định danh."""

    def __init__(
        self, duong_dan: str | Path, cot_bat_buoc: list[str] | None = None
    ) -> None:
        """Lưu đường dẫn và danh sách cột cần kiểm tra.

        Tham so:
            duong_dan: đường dẫn CSV.
            cot_bat_buoc: cột phải có trong tệp.
        """
        super().__init__(duong_dan)
        self._cot_bat_buoc = list(cot_bat_buoc or [])

    def nap(self) -> pd.DataFrame:
        """Đọc CSV và kiểm tra cột, không làm sạch dữ liệu.

        Tham so:
            Không có.

        Tra ve:
            Bảng có đủ các dòng và giá trị thiếu của nguồn.

        Ngoai le:
            LoiDuLieu: khi tệp thiếu, rỗng, hỏng hoặc thiếu cột.
        """
        try:
            cot = pd.read_csv(self.duong_dan, nrows=0, encoding="utf-8-sig").columns
            thieu = sorted(set(self._cot_bat_buoc) - set(cot))
            if thieu:
                raise LoiDuLieu(f"CSV {self.duong_dan} thiếu cột: {', '.join(thieu)}")
            cot_ma = [ten for ten in cot if ten == "id" or ten.endswith("_id")
                      or ten.startswith("ma_")]
            with warnings.catch_warnings():
                warnings.filterwarnings("error", category=pd.errors.ParserWarning)
                bang = pd.read_csv(
                    self.duong_dan,
                    dtype={ten: str for ten in cot_ma},
                    encoding="utf-8-sig",
                    keep_default_na=False,
                    na_values=[""],
                    index_col=False,
                    low_memory=False,
                )
        except (OSError, UnicodeError, pd.errors.ParserError,
                pd.errors.ParserWarning, pd.errors.EmptyDataError, ValueError) as loi:
            raise LoiDuLieu(f"Không đọc được CSV {self.duong_dan}: {loi}") from loi
        if bang.empty:
            raise LoiDuLieu(f"CSV {self.duong_dan} không có bản ghi")
        self._du_lieu = bang
        return bang


class NguonJSON(NguonDuLieu):
    """Đọc danh sách bản ghi hoặc phản hồi OSM có khóa elements."""

    def __init__(self, duong_dan: str | Path) -> None:
        """Lưu đường dẫn JSON, chưa đọc tệp.

        Tham so:
            duong_dan: đường dẫn JSON UTF-8.
        """
        super().__init__(duong_dan)
        self.metadata: dict[str, Any] = {}

    def nap(self) -> pd.DataFrame:
        """Tạo một dòng cho mỗi bản ghi hoặc phần tử OSM.

        ``len(nguon)`` là số bản ghi trong danh sách gốc hoặc ``elements``;
        metadata cấp gốc không được tính vào số dòng.

        Tham so:
            Không có.

        Tra ve:
            DataFrame giữ các trường lồng nhau như bounds, members, tags.

        Ngoai le:
            LoiDuLieu: khi tệp thiếu, rỗng hoặc cấu trúc không phù hợp.
        """
        try:
            with self.duong_dan.open(encoding="utf-8") as tep:
                noi_dung = json.load(tep)
        except (OSError, UnicodeError, json.JSONDecodeError) as loi:
            raise LoiDuLieu(f"Không đọc được JSON {self.duong_dan}: {loi}") from loi

        metadata: dict[str, Any] = {}
        if isinstance(noi_dung, dict) and isinstance(noi_dung.get("elements"), list):
            ban_ghi = noi_dung["elements"]
            metadata = {k: v for k, v in noi_dung.items() if k != "elements"}
        elif isinstance(noi_dung, list):
            ban_ghi = noi_dung
        else:
            raise LoiDuLieu(f"JSON {self.duong_dan} cần danh sách hoặc khóa elements")
        if not ban_ghi or not all(isinstance(dong, dict) for dong in ban_ghi):
            raise LoiDuLieu(f"JSON {self.duong_dan} rỗng hoặc có bản ghi sai cấu trúc")

        bang = pd.DataFrame(ban_ghi, dtype=object)
        self.metadata = metadata
        self._du_lieu = bang
        return bang


class NguonGraphML(NguonDuLieu):
    """Đọc GraphML streaming, chỉ giữ topology, tọa độ, length và CRS."""

    @staticmethod
    def _ten_the(the: str) -> str:
        """Bỏ namespace XML nhưng không thay tên thuộc tính GraphML."""
        return the.rsplit("}", 1)[-1]

    @staticmethod
    def _so_huu_han(gia_tri: str | None, ten: str, tep: Path) -> float:
        """Đổi x, y hoặc length sang float hữu hạn."""
        try:
            so = float(gia_tri)  # type: ignore[arg-type]
        except (TypeError, ValueError) as loi:
            raise LoiDuLieu(f"GraphML {tep} thiếu hoặc sai {ten}") from loi
        if not isfinite(so) or (ten == "length" and so < 0):
            raise LoiDuLieu(f"GraphML {tep} có {ten} không hợp lệ")
        return so

    @staticmethod
    def _ma_node(gia_tri: str | None, tep: Path) -> int:
        """OSMnx dùng ID node nguyên; từ chối giá trị không tương thích."""
        try:
            return int(gia_tri)  # type: ignore[arg-type]
        except (TypeError, ValueError) as loi:
            raise LoiDuLieu(f"GraphML {tep} có ID node không hợp lệ") from loi

    @staticmethod
    def _du_lieu_the(
        elem: ET.Element, loai: str,
        khai_bao: dict[str, tuple[str, str, str | None]], tep: Path,
    ) -> dict[str, str | None]:
        """Ánh xạ key ID sang attr.name và áp dụng default đúng phạm vi."""
        gia_tri = {
            ten: mac_dinh for pham_vi, ten, mac_dinh in khai_bao.values()
            if pham_vi in (loai, "all") and mac_dinh is not None
        }
        for con in elem:
            if NguonGraphML._ten_the(con.tag) != "data":
                continue
            ma = con.get("key")
            if ma not in khai_bao:
                raise LoiDuLieu(f"GraphML {tep} có key dữ liệu chưa khai báo: {ma}")
            pham_vi, ten, _ = khai_bao[ma]
            if pham_vi not in (loai, "all"):
                raise LoiDuLieu(f"GraphML {tep} dùng key {ma} sai phạm vi")
            gia_tri[ten] = con.text
        return gia_tri

    def nap(self) -> nx.MultiDiGraph:
        """Nạp GraphML offline bằng iterparse, bỏ XML đã xử lý khỏi cha.

        Tham so:
            Không có.

        Tra ve:
            Đồ thị đã nạp; len() của nguồn là số node.

        Ngoai le:
            LoiDuLieu: khi tệp hỏng hoặc thiếu thuộc tính cần thiết.
        """
        do_thi = nx.MultiDiGraph()
        khai_bao: dict[str, tuple[str, str, str | None]] = {}
        ngan_xep: list[ET.Element] = []
        huong: str | None = None
        try:
            for su_kien, elem in ET.iterparse(
                self.duong_dan, events=("start", "end")
            ):
                ten_the = self._ten_the(elem.tag)
                if su_kien == "start":
                    ngan_xep.append(elem)
                    if ten_the == "graph":
                        huong = elem.get("edgedefault")
                        if huong != "directed":
                            raise LoiDuLieu(
                                f"GraphML {self.duong_dan} cần graph có hướng"
                            )
                    continue
                if ten_the == "key":
                    ma = elem.get("id")
                    pham_vi = elem.get("for", "all")
                    ten = elem.get("attr.name")
                    if not ma or not ten or pham_vi not in ("node", "edge", "graph", "all"):
                        raise LoiDuLieu(f"GraphML {self.duong_dan} có key sai cấu trúc")
                    mac_dinh = next((con.text for con in elem
                                     if self._ten_the(con.tag) == "default"), None)
                    khai_bao[ma] = (pham_vi, ten, mac_dinh)
                elif ten_the == "data" and len(ngan_xep) >= 2:
                    if self._ten_the(ngan_xep[-2].tag) == "graph":
                        ma = elem.get("key")
                        if ma not in khai_bao:
                            raise LoiDuLieu(
                                f"GraphML {self.duong_dan} có key đồ thị chưa khai báo"
                            )
                        if khai_bao[ma][1] == "crs":
                            do_thi.graph["crs"] = elem.text
                elif ten_the == "node":
                    node = self._ma_node(elem.get("id"), self.duong_dan)
                    du_lieu = self._du_lieu_the(
                        elem, "node", khai_bao, self.duong_dan
                    )
                    do_thi.add_node(
                        node,
                        x=self._so_huu_han(du_lieu.get("x"), "x", self.duong_dan),
                        y=self._so_huu_han(du_lieu.get("y"), "y", self.duong_dan),
                    )
                    ngan_xep[-2].remove(elem)
                    elem.clear()
                elif ten_the == "edge":
                    if elem.get("directed", "true").lower() == "false":
                        raise LoiDuLieu(f"GraphML {self.duong_dan} có cạnh vô hướng")
                    dau = self._ma_node(elem.get("source"), self.duong_dan)
                    cuoi = self._ma_node(elem.get("target"), self.duong_dan)
                    du_lieu = self._du_lieu_the(
                        elem, "edge", khai_bao, self.duong_dan
                    )
                    length = self._so_huu_han(
                        du_lieu.get("length"), "length", self.duong_dan
                    )
                    ma_canh = elem.get("id")
                    if ma_canh is None:
                        do_thi.add_edge(dau, cuoi, length=length)
                    else:
                        try:
                            key: int | str = int(ma_canh)
                        except ValueError:
                            key = ma_canh
                        if do_thi.has_edge(dau, cuoi, key):
                            raise LoiDuLieu(
                                f"GraphML {self.duong_dan} trùng key cạnh song song"
                            )
                        do_thi.add_edge(dau, cuoi, key=key, length=length)
                    ngan_xep[-2].remove(elem)
                    elem.clear()
                ngan_xep.pop()
        except (OSError, UnicodeError, ParseError, ValueError, TypeError) as loi:
            raise LoiDuLieu(f"Không đọc được GraphML {self.duong_dan}: {loi}") from loi
        if not do_thi.number_of_nodes() or not do_thi.number_of_edges():
            raise LoiDuLieu(f"GraphML {self.duong_dan} thiếu node hoặc cạnh")
        crs = do_thi.graph.get("crs") or next(
            (mac_dinh for pham_vi, ten, mac_dinh in khai_bao.values()
             if pham_vi in ("graph", "all") and ten == "crs"), None
        )
        if not crs:
            raise LoiDuLieu(f"GraphML {self.duong_dan} thiếu CRS")
        try:
            CRS.from_user_input(crs)
        except (CRSError, ValueError, TypeError) as loi:
            raise LoiDuLieu(f"GraphML {self.duong_dan} có CRS không hợp lệ: {loi}") from loi
        do_thi.graph["crs"] = crs
        for _, thuoc_tinh in do_thi.nodes(data=True):
            for ten in ("x", "y"):
                gia_tri = thuoc_tinh.get(ten)
                if isinstance(gia_tri, bool) or not isinstance(gia_tri, Real):
                    raise LoiDuLieu(f"GraphML {self.duong_dan} có node thiếu hoặc sai {ten}")
                if not isfinite(gia_tri):
                    raise LoiDuLieu(f"GraphML {self.duong_dan} có node {ten} không hữu hạn")
        for _, _, thuoc_tinh in do_thi.edges(data=True):
            length = thuoc_tinh.get("length")
            if isinstance(length, bool) or not isinstance(length, Real):
                raise LoiDuLieu(f"GraphML {self.duong_dan} có cạnh thiếu hoặc sai length")
            if not isfinite(length) or length < 0:
                raise LoiDuLieu(f"GraphML {self.duong_dan} có cạnh length không hợp lệ")
        self._du_lieu = do_thi
        return do_thi


class BoNapDuLieu:
    """Điều phối các đối tượng nguồn được truyền vào, không tự hợp nhất."""

    def __init__(self, cac_nguon: dict[str, NguonDuLieu]) -> None:
        """Lưu các nguồn, chưa đọc tệp nào.

        Tham so:
            cac_nguon: tên nguồn ánh xạ tới đối tượng NguonDuLieu.

        Ngoai le:
            LoiDuLieu: khi một nguồn không thuộc giao diện cơ sở.
        """
        if not all(isinstance(nguon, NguonDuLieu) for nguon in cac_nguon.values()):
            raise LoiDuLieu("BoNapDuLieu cần các đối tượng NguonDuLieu")
        self._cac_nguon = dict(cac_nguon)

    def nap(self, ten: str) -> pd.DataFrame | nx.MultiDiGraph:
        """Chỉ nạp nguồn được gọi tên.

        Tham so:
            ten: tên nguồn đã truyền trong constructor.

        Tra ve:
            DataFrame hoặc đồ thị tương ứng.

        Ngoai le:
            LoiDuLieu: khi tên nguồn không tồn tại.
        """
        if ten not in self._cac_nguon:
            raise LoiDuLieu(f"Không có nguồn dữ liệu tên {ten!r}")
        return self._cac_nguon[ten].nap()


def nap_du_lieu(duong_dan: str | Path) -> pd.DataFrame:
    """Nạp bảng CSV hoặc JSON bằng lớp nguồn tương ứng.

    Tham so:
        duong_dan: đường dẫn tệp bảng dữ liệu.

    Tra ve:
        DataFrame có các bản ghi gốc.

    Ngoai le:
        LoiDuLieu: khi định dạng không được hỗ trợ hoặc nguồn lỗi.
    """
    tep = Path(duong_dan)
    if tep.suffix.lower() == ".csv":
        return NguonCSV(tep).nap()
    if tep.suffix.lower() == ".json":
        return NguonJSON(tep).nap()
    raise LoiDuLieu(f"Không hỗ trợ định dạng bảng của {tep}")
