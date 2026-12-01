"""Thống kê mô tả Q1/Q2 từ bảng processed, không đọc nguồn hoặc ghi tệp.

Tham khảo groupby, median, quantile của project mẫu/phan_tich.py; tên cột,
nhóm nghiên cứu và quy tắc thiếu được điều chỉnh theo bảng processed hiện tại.
"""

from math import isfinite

import numpy as np
import pandas as pd

from .cau_hinh import CauHinh
from .lop_co_so import LoiDuLieu


class BoPhanTich:
    """Phân tích giá theo tiện ích và khoảng cách trên bản sao dữ liệu."""

    def __init__(self, cau_hinh: CauHinh | None = None) -> None:
        """Nhận cấu hình phân tích; không đọc bảng processed trong constructor."""
        self.cau_hinh = cau_hinh if cau_hinh is not None else CauHinh()
        self.muc = self.cau_hinh.lay("phan_tich")

    @staticmethod
    def kiem_tra_luoc_do(df: pd.DataFrame, cot: list[str]) -> None:
        """Báo lỗi dữ liệu nếu không phải DataFrame hoặc thiếu cột cần dùng."""
        if not isinstance(df, pd.DataFrame):
            raise LoiDuLieu("Phân tích cần pandas DataFrame")
        thieu = sorted(set(cot) - set(df.columns))
        if thieu:
            raise LoiDuLieu(f"Bảng phân tích thiếu cột: {', '.join(thieu)}")

    @staticmethod
    def _so_an_toan(gia_tri: object) -> float | None:
        """Đổi số vô hướng sang float hữu hạn để kết quả có thể ghi JSON."""
        if pd.isna(gia_tri):
            return None
        so = float(gia_tri)
        return round(so, 4) if isfinite(so) else None

    def loc_cau_hoi(self, df: pd.DataFrame, so_cau: int) -> pd.DataFrame:
        """Lọc độc lập Q1 hoặc Q2, kiểm tra lại miền giá/khoảng cách."""
        if so_cau not in (1, 2):
            raise LoiDuLieu("Số câu hỏi phải là 1 hoặc 2")
        co = f"du_dieu_kien_cau_hoi_{so_cau}"
        cot = ["loai_hinh", "gia_thue_m2", co, "trong_pham_vi_nghien_cuu"]
        if so_cau == 1:
            cot += ["diem_tich_hop_tien_ich", "nhom_tien_ich"]
        else:
            cot += ["kc_dai_hoc_duong_di_m", "trang_thai_dinh_tuyen"]
        self.kiem_tra_luoc_do(df, cot)
        gia = pd.to_numeric(df["gia_thue_m2"], errors="coerce")
        mask = (df[co].eq(True) & df["trong_pham_vi_nghien_cuu"].eq(True)
                & df["loai_hinh"].isin(self.muc["loai_hinh_nghien_cuu"])
                & gia.gt(0) & np.isfinite(gia))
        if so_cau == 1:
            mask &= pd.to_numeric(df["diem_tich_hop_tien_ich"],
                                  errors="coerce").notna()
        else:
            khoang = pd.to_numeric(df["kc_dai_hoc_duong_di_m"], errors="coerce")
            mask &= (df["trang_thai_dinh_tuyen"].eq("thanh_cong")
                     & khoang.ge(0) & np.isfinite(khoang))
        return df.loc[mask].copy()

    def tong_hop(self, df: pd.DataFrame, theo: list[str]) -> pd.DataFrame:
        """Tổng hợp nhóm bất kỳ bằng groupby và thống kê mô tả.

        Tham so:
            df: DataFrame có giá thuê, có thể có đơn giá và khoảng cách.
            theo: một hoặc nhiều tên cột nhóm do người gọi cung cấp.

        Tra ve:
            Một dòng trên mỗi nhóm; độ lệch chuẩn của nhóm một tin là NA.
        """
        if not isinstance(theo, list) or not theo or not all(
            isinstance(cot, str) for cot in theo
        ):
            raise LoiDuLieu("theo phải là danh sách tên cột không rỗng")
        self.kiem_tra_luoc_do(df, [*theo, "gia_thue_vnd"])
        if df.empty:
            return pd.DataFrame(columns=[*theo, "so_tin", "gia_thue_trung_binh"])
        bang = df.copy(deep=True)
        bang["gia_thue_vnd"] = pd.to_numeric(bang["gia_thue_vnd"], errors="coerce")
        phep_gom: dict[str, tuple[str, object]] = {
            "so_tin": ("gia_thue_vnd", "size"),
            "gia_thue_trung_binh": ("gia_thue_vnd", "mean"),
        }
        if "gia_thue_m2" in bang:
            bang["gia_thue_m2"] = pd.to_numeric(bang["gia_thue_m2"], errors="coerce")
            phep_gom.update({
                "gia_m2_trung_binh": ("gia_thue_m2", "mean"),
                "gia_m2_trung_vi": ("gia_thue_m2", "median"),
                "gia_m2_do_lech_chuan": ("gia_thue_m2", "std"),
                "gia_m2_q1": ("gia_thue_m2", lambda s: s.quantile(0.25)),
                "gia_m2_q3": ("gia_thue_m2", lambda s: s.quantile(0.75)),
            })
        if "kc_dai_hoc_duong_di_m" in bang:
            phep_gom["kc_duong_di_trung_vi_m"] = ("kc_dai_hoc_duong_di_m", "median")
        ket_qua = (bang.groupby(theo, dropna=False, observed=True, as_index=False)
                   .agg(**phep_gom))
        if "gia_m2_q1" in ket_qua:
            ket_qua["gia_m2_iqr"] = ket_qua["gia_m2_q3"] - ket_qua["gia_m2_q1"]
        ket_qua["canh_bao_mau_nho"] = ket_qua["so_tin"] < self.muc["mau_nho_can_canh_bao"]
        return ket_qua

    def phan_tich_tien_ich(self, df: pd.DataFrame) -> pd.DataFrame:
        """Q1: giá theo loại hình và điểm tiện ích đã xác nhận."""
        self.kiem_tra_luoc_do(df, ["gia_thue_vnd"])
        bang = self.loc_cau_hoi(df, 1)
        return self.tong_hop(bang, ["loai_hinh", "diem_tich_hop_tien_ich",
                                     "nhom_tien_ich"])

    def do_phu_tien_ich(self, df: pd.DataFrame) -> pd.DataFrame:
        """So sánh tập đủ và thiếu nhóm tiện ích theo từng loại hình."""
        self.kiem_tra_luoc_do(df, [
            "loai_hinh", "gia_thue_m2", "trong_pham_vi_nghien_cuu",
            "du_dieu_kien_cau_hoi_1", "diem_tich_hop_tien_ich",
        ])
        bang = df.loc[df["loai_hinh"].isin(self.muc["loai_hinh_nghien_cuu"])
                      & df["trong_pham_vi_nghien_cuu"].eq(True)].copy()
        ket_qua = []
        for loai, nhom in bang.groupby("loai_hinh", sort=False):
            du = nhom["du_dieu_kien_cau_hoi_1"].eq(True)
            gia = pd.to_numeric(nhom["gia_thue_m2"], errors="coerce")
            ket_qua.append({
                "loai_hinh": loai, "so_tin_pham_vi": len(nhom),
                "so_tin_du_q1": int(du.sum()),
                "ty_le_du_q1_pct": 100 * float(du.mean()),
                "so_tin_chua_ro_tien_ich": int(nhom["diem_tich_hop_tien_ich"].isna().sum()),
                "gia_m2_trung_vi_du": gia.loc[du & gia.gt(0)].median(),
                "gia_m2_trung_vi_chua_ro": gia.loc[
                    ~du & nhom["diem_tich_hop_tien_ich"].isna() & gia.gt(0)
                ].median(),
            })
        return pd.DataFrame(ket_qua)

    @staticmethod
    def _hoac_ba_trang_thai(a: pd.Series, b: pd.Series) -> pd.Series:
        """OR ba trạng thái cho từng tiêu chí tiện ích."""
        ket_qua = pd.Series(pd.NA, index=a.index, dtype="Int8")
        ket_qua.loc[a.eq(1).fillna(False) | b.eq(1).fillna(False)] = 1
        ket_qua.loc[a.eq(0).fillna(False) & b.eq(0).fillna(False)] = 0
        return ket_qua

    def tieu_chi_tien_ich(self, df: pd.DataFrame) -> pd.DataFrame:
        """Giá theo từng tiêu chí A/B/C chỉ trên trạng thái 0 hoặc 1 xác nhận."""
        cot = ["loai_hinh", "gia_thue_vnd", "gia_thue_m2", "co_noi_that_co_ban",
               "co_cua_so", "co_ban_cong", "khoang_cach_cho_m",
               "khoang_cach_cua_hang_tien_loi_m", "trong_pham_vi_nghien_cuu"]
        self.kiem_tra_luoc_do(df, cot)
        bang = df.loc[df["trong_pham_vi_nghien_cuu"].eq(True)
                      & df["loai_hinh"].isin(self.muc["loai_hinh_nghien_cuu"])
                      & pd.to_numeric(df["gia_thue_m2"], errors="coerce").gt(0)].copy()
        if bang.empty:
            return pd.DataFrame(columns=["loai_hinh", "tieu_chi", "trang_thai",
                                         "so_tin", "gia_m2_trung_vi"])
        ban_kinh = self.cau_hinh.lay("tien_ich", "ban_kinh_m")
        cho = pd.to_numeric(bang["khoang_cach_cho_m"], errors="coerce")
        cua_hang = pd.to_numeric(bang["khoang_cach_cua_hang_tien_loi_m"],
                                 errors="coerce")
        tieu_chi = {
            "noi_that_co_ban": bang["co_noi_that_co_ban"].astype("Int8"),
            "cua_so_hoac_ban_cong": self._hoac_ba_trang_thai(
                bang["co_cua_so"], bang["co_ban_cong"]),
            "gan_cho_hoac_cua_hang": self._hoac_ba_trang_thai(
                cho.le(ban_kinh).where(cho.notna()).astype("Int8"),
                cua_hang.le(ban_kinh).where(cua_hang.notna()).astype("Int8")),
        }
        cac_bang = []
        for ten, gia_tri in tieu_chi.items():
            tam = bang.assign(tieu_chi=ten, trang_thai=gia_tri)
            tam = tam.loc[tam["trang_thai"].notna()]
            if not tam.empty:
                cac_bang.append(self.tong_hop(tam, ["loai_hinh", "tieu_chi",
                                                 "trang_thai"]))
        return pd.concat(cac_bang, ignore_index=True) if cac_bang else pd.DataFrame()

    def phan_tich_khoang_cach(self, df: pd.DataFrame) -> pd.DataFrame:
        """Q2: chia nhóm khoảng cách đường đi với biên trái thuộc nhóm mới."""
        self.kiem_tra_luoc_do(df, ["gia_thue_vnd"])
        bang = self.loc_cau_hoi(df, 2)
        moc = self.muc["moc_khoang_cach_m"]
        bang["nhom_khoang_cach"] = pd.cut(
            pd.to_numeric(bang["kc_dai_hoc_duong_di_m"], errors="coerce"),
            bins=[*moc, np.inf], labels=self.muc["nhan_khoang_cach"], right=False,
        )
        return self.tong_hop(bang, ["loai_hinh", "nhom_khoang_cach"])

    def tuong_quan(self, df: pd.DataFrame) -> pd.DataFrame:
        """Pearson và Spearman theo toàn mẫu, loại hình, quận đủ quan sát."""
        self.kiem_tra_luoc_do(df, ["quan_huyen", "kc_dai_hoc_haversine_m"])
        bang = self.loc_cau_hoi(df, 2)
        cac_nhom: list[tuple[str, str, pd.DataFrame]] = [("toan_bo", "tat_ca", bang)]
        cac_nhom += [("loai_hinh", str(k), v) for k, v in bang.groupby("loai_hinh")]
        min_n = self.muc["mau_nho_can_canh_bao"]
        cac_nhom += [("quan_huyen", str(k), v) for k, v in bang.groupby("quan_huyen")
                     if len(v) >= min_n]
        ket_qua = []
        for cap, nhom, mau in cac_nhom:
            y = pd.to_numeric(mau["gia_thue_m2"], errors="coerce")
            for phuong_phap, cot in (
                ("dijkstra", "kc_dai_hoc_duong_di_m"),
                ("haversine_cung_truong", "kc_dai_hoc_haversine_m"),
            ):
                x = pd.to_numeric(mau[cot], errors="coerce")
                hop_le = x.notna() & y.notna() & np.isfinite(x) & np.isfinite(y)
                x, yy = x.loc[hop_le], y.loc[hop_le]
                trang_thai = "du_mau"
                if len(x) < 2:
                    trang_thai = "khong_du_mau"
                elif x.nunique() < 2 or yy.nunique() < 2:
                    trang_thai = "bien_khong_doi"
                ket_qua.append({
                    "cap_nhom": cap, "nhom": nhom, "phuong_phap": phuong_phap,
                    "so_tin": len(x), "pearson": x.corr(yy, method="pearson")
                    if trang_thai == "du_mau" else np.nan,
                    "spearman": x.corr(yy, method="spearman")
                    if trang_thai == "du_mau" else np.nan,
                    "trang_thai": trang_thai,
                    "canh_bao_mau_nho": len(x) < min_n,
                })
        bang_kq = pd.DataFrame(ket_qua)
        if not bang_kq.empty:
            chuan = bang_kq.loc[bang_kq["phuong_phap"].eq("dijkstra")].set_index(
                ["cap_nhom", "nhom"]
            )["pearson"]
            bang_kq["chenh_pearson_so_voi_dijkstra"] = [
                dong["pearson"] - chuan.get((dong["cap_nhom"], dong["nhom"]), np.nan)
                if dong["phuong_phap"] == "haversine_cung_truong"
                else 0.0 if pd.notna(dong["pearson"]) else np.nan
                for _, dong in bang_kq.iterrows()
            ]
        return bang_kq

    def so_sanh_haversine_dijkstra(self, df: pd.DataFrame) -> pd.DataFrame:
        """So sánh cùng tin: trường, khoảng cách và tỷ số cùng trường."""
        cot = ["trang_thai_dinh_tuyen", "ma_truong_gan_nhat",
               "ma_truong_haversine_gan_nhat", "kc_dai_hoc_duong_di_m",
               "kc_dai_hoc_haversine_m", "kc_dai_hoc_haversine_gan_nhat_m",
               "loai_hinh"]
        self.kiem_tra_luoc_do(df, cot)
        bang = df.loc[df["trang_thai_dinh_tuyen"].eq("thanh_cong")].copy()
        cac_nhom = [("tat_ca", bang)]
        cac_nhom += [(str(k), v) for k, v in bang.groupby("loai_hinh")]
        ket_qua = []
        for ten, mau in cac_nhom:
            n = len(mau)
            road = pd.to_numeric(mau["kc_dai_hoc_duong_di_m"], errors="coerce")
            same = pd.to_numeric(mau["kc_dai_hoc_haversine_m"], errors="coerce")
            near = pd.to_numeric(mau["kc_dai_hoc_haversine_gan_nhat_m"],
                                 errors="coerce")
            khac = int((mau["ma_truong_gan_nhat"]
                        != mau["ma_truong_haversine_gan_nhat"]).sum())
            ngoai = int(same.gt(self.cau_hinh.lay(
                "khoang_cach", "ban_kinh_haversine_ban_dau_m"
            )).sum())
            ty_so = road.div(same.where(same.gt(0)))
            ket_qua.append({
                "loai_hinh": ten, "so_tin": n, "so_chon_truong_khac": khac,
                "ty_le_chon_truong_khac_pct": 100 * khac / n if n else np.nan,
                "so_truong_chon_ngoai_3km": ngoai,
                "ty_le_ngoai_3km_pct": 100 * ngoai / n if n else np.nan,
                "chenh_duong_tru_chim_bay_trung_vi_m": (road - same).median(),
                "ty_so_duong_chim_bay_trung_vi": ty_so.median(),
                "duong_di_p25_m": road.quantile(.25),
                "duong_di_p50_m": road.median(),
                "duong_di_p75_m": road.quantile(.75),
                "chim_bay_cung_truong_p25_m": same.quantile(.25),
                "chim_bay_cung_truong_p50_m": same.median(),
                "chim_bay_cung_truong_p75_m": same.quantile(.75),
                "chim_bay_gan_nhat_p25_m": near.quantile(.25),
                "chim_bay_gan_nhat_p50_m": near.median(),
                "chim_bay_gan_nhat_p75_m": near.quantile(.75),
            })
        return pd.DataFrame(ket_qua)

    def phan_tich_do_nhay(self, df: pd.DataFrame) -> pd.DataFrame:
        """Đối chiếu kết quả chính khi tạm loại cờ ngoại lệ giá/diện tích."""
        cot = ["gia_thue_vnd_ngoai_le_p01_p99", "dien_tich_m2_ngoai_le_p01_p99"]
        self.kiem_tra_luoc_do(df, cot)
        ngoai_le = df[cot].fillna(False).astype(bool).any(axis=1)
        ket_qua = []
        for ten, bang in (("tat_ca", df), ("bo_co_ngoai_le", df.loc[~ngoai_le])):
            q1 = self.phan_tich_tien_ich(bang)
            for loai in self.muc["loai_hinh_nghien_cuu"]:
                nhom = q1.loc[q1["loai_hinh"].eq(loai)] if not q1.empty else q1
                med = dict(zip(nhom["diem_tich_hop_tien_ich"],
                               nhom["gia_m2_trung_vi"])) if not nhom.empty else {}
                ket_qua.append({
                    "phuong_an": ten, "cau_hoi": "Q1", "loai_hinh": loai,
                    "so_tin": int(nhom["so_tin"].sum()) if not nhom.empty else 0,
                    "chenh_trung_vi_diem_3_tru_2": med.get(3, np.nan)
                    - med.get(2, np.nan),
                    "pearson": np.nan, "spearman": np.nan,
                })
            q2 = self.tuong_quan(bang)
            for _, dong in q2.loc[q2["phuong_phap"].eq("dijkstra")
                                     & q2["cap_nhom"].isin(["toan_bo", "loai_hinh"])
                                     ].iterrows():
                ket_qua.append({
                    "phuong_an": ten, "cau_hoi": "Q2", "loai_hinh": dong["nhom"],
                    "so_tin": int(dong["so_tin"]), "chenh_trung_vi_diem_3_tru_2": np.nan,
                    "pearson": dong["pearson"], "spearman": dong["spearman"],
                })
        return pd.DataFrame(ket_qua)

    def tong_quan(self, df: pd.DataFrame) -> pd.DataFrame:
        """Bảng số tin nguồn, phạm vi và hai tập điều kiện theo loại hình."""
        self.kiem_tra_luoc_do(df, ["loai_hinh", "trong_pham_vi_nghien_cuu",
                                    "du_dieu_kien_cau_hoi_1", "du_dieu_kien_cau_hoi_2"])
        ket_qua = []
        for ten, bang in [("tat_ca", df), *list(df.groupby("loai_hinh"))]:
            ket_qua.append({
                "loai_hinh": ten, "so_tin": len(bang),
                "so_tin_pham_vi": int(bang["trong_pham_vi_nghien_cuu"].sum()),
                "so_tin_q1": int(bang["du_dieu_kien_cau_hoi_1"].sum()),
                "so_tin_q2": int(bang["du_dieu_kien_cau_hoi_2"].sum()),
            })
        return pd.DataFrame(ket_qua)

    def tra_loi_cau_hoi(self, df: pd.DataFrame) -> dict[str, object]:
        """Trả vô hướng JSON an toàn cho Q1 và Q2, kèm trạng thái thiếu mẫu."""
        q1 = self.phan_tich_tien_ich(df)
        q2 = self.tuong_quan(df)
        q2_nhom = self.phan_tich_khoang_cach(df)
        ket_qua: dict[str, object] = {
            "so_tin_q1": int(len(self.loc_cau_hoi(df, 1))),
            "so_tin_q2": int(len(self.loc_cau_hoi(df, 2))),
        }
        for loai, tien_to in (("Phòng trọ", "phong_tro"),
                              ("Căn hộ/Chung cư", "can_ho")):
            nhom = q1.loc[q1["loai_hinh"].eq(loai)] if not q1.empty else q1
            gia = dict(zip(nhom["diem_tich_hop_tien_ich"],
                           nhom["gia_m2_trung_vi"])) if not nhom.empty else {}
            so_nhom = dict(zip(nhom["diem_tich_hop_tien_ich"],
                              nhom["so_tin"])) if not nhom.empty else {}
            chenh = (float(gia[3]) - float(gia[2])
                     if 2 in gia and 3 in gia and pd.notna(gia[2])
                     and pd.notna(gia[3]) else np.nan)
            ket_qua[f"q1_{tien_to}_chenh_trung_vi_vnd_m2"] = self._so_an_toan(chenh)
            ket_qua[f"q1_{tien_to}_chenh_pct"] = self._so_an_toan(
                100 * chenh / gia[2] if 2 in gia and pd.notna(gia[2])
                and gia[2] > 0 else np.nan
            )
            ket_qua[f"q1_{tien_to}_trang_thai"] = (
                "khong_du_nhom_2_3" if not isfinite(chenh)
                else "mau_nho" if min(so_nhom[2], so_nhom[3])
                < self.muc["mau_nho_can_canh_bao"] else "du_nhom_2_3"
            )
            nhom_kc = q2_nhom.loc[q2_nhom["loai_hinh"].eq(loai)]
            kc = {str(dong["nhom_khoang_cach"]): dong for _, dong in nhom_kc.iterrows()}
            gan, xa = self.muc["nhom_doi_chieu_khoang_cach"]
            du_mau = (gan in kc and xa in kc and min(kc[gan]["so_tin"],
                      kc[xa]["so_tin"]) >= self.muc["mau_nho_can_canh_bao"])
            chenh_kc = (kc[gan]["gia_m2_trung_vi"] - kc[xa]["gia_m2_trung_vi"]
                        if du_mau else np.nan)
            ket_qua[f"q2_{tien_to}_chenh_duoi_1km_so_voi_5km_vnd_m2"] = (
                self._so_an_toan(chenh_kc)
            )
            ket_qua[f"q2_{tien_to}_chenh_duoi_1km_so_voi_5km_pct"] = (
                self._so_an_toan(100 * chenh_kc / kc[xa]["gia_m2_trung_vi"])
                if du_mau and kc[xa]["gia_m2_trung_vi"] > 0 else None
            )
            ket_qua[f"q2_{tien_to}_doi_chieu_khoang_cach_trang_thai"] = (
                "du_mau" if du_mau else "khong_du_mau_hai_nhom"
            )
        toan_bo = q2.loc[q2["cap_nhom"].eq("toan_bo")
                          & q2["phuong_phap"].eq("dijkstra")]
        for ten in ("pearson", "spearman"):
            ket_qua[f"q2_{ten}_duong_di_gia_m2"] = self._so_an_toan(
                toan_bo.iloc[0][ten] if not toan_bo.empty else np.nan
            )
        ket_qua["q2_trang_thai"] = (
            str(toan_bo.iloc[0]["trang_thai"]) if not toan_bo.empty
            else "khong_du_mau"
        )
        return ket_qua

    def tao_cac_bang(self, df: pd.DataFrame) -> dict[str, pd.DataFrame]:
        """Tạo bảy bảng yêu cầu và bảng tiêu chí riêng; không ghi tệp."""
        return {
            "b1": self.tong_quan(df), "b2": self.phan_tich_tien_ich(df),
            "b2b": self.tieu_chi_tien_ich(df), "b3": self.phan_tich_khoang_cach(df),
            "b4": self.tuong_quan(df), "b5": self.so_sanh_haversine_dijkstra(df),
            "b6": self.phan_tich_do_nhay(df), "b7": self.do_phu_tien_ich(df),
        }


def tong_hop(df: pd.DataFrame, theo: list[str]) -> pd.DataFrame:
    """Wrapper mỏng cho phép tổng hợp theo danh sách cột bất kỳ."""
    return BoPhanTich().tong_hop(df, theo)


def tra_loi_cau_hoi(df: pd.DataFrame) -> dict[str, object]:
    """Wrapper mỏng trả lời Q1/Q2 bằng các giá trị JSON an toàn."""
    return BoPhanTich().tra_loi_cau_hoi(df)
