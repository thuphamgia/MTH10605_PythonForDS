"""Vẽ PNG từ bảng processed; tham khảo Matplotlib trong project mẫu/bieu_do.py."""

from pathlib import Path
import warnings

from matplotlib import font_manager
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
import numpy as np
import pandas as pd

from .cau_hinh import CauHinh
from .lop_co_so import LoiDuLieu
from .phan_tich import BoPhanTich


class BoVeBieuDo:
    """Vẽ ngoại tuyến năm biểu đồ bằng composition với BoPhanTich."""

    def __init__(
        self, thu_muc_ra: str | Path, cau_hinh: CauHinh | None = None,
        bo_phan_tich: BoPhanTich | None = None,
    ) -> None:
        """Nhận thư mục xuất và cấu hình; không ghi tệp trong constructor."""
        self.thu_muc_ra = Path(thu_muc_ra)
        self.cau_hinh = cau_hinh if cau_hinh is not None else CauHinh()
        self.phan_tich = (bo_phan_tich if bo_phan_tich is not None
                          else BoPhanTich(self.cau_hinh))
        self.muc = self.cau_hinh.lay("bieu_do")
        self.mau = self.muc["mau_sac"]

    def _hinh(self, cao: float | None = None) -> Figure:
        """Tạo Figure Agg không đăng ký figure với pyplot."""
        rong, mac_dinh = self.muc["kich_thuoc_hinh"]
        fig = Figure(figsize=(rong, cao or mac_dinh), facecolor="white")
        FigureCanvasAgg(fig)
        return fig

    def _luu(self, fig: Figure, ma: str) -> Path:
        """Lưu PNG trong thư mục được chỉ định và giải phóng figure."""
        ten = self.muc["ten_tep"][ma]
        if Path(ten).name != ten or Path(ten).suffix.lower() != ".png":
            raise LoiDuLieu(f"Tên ảnh {ma} không an toàn hoặc không phải PNG")
        tep = self.thu_muc_ra / ten
        co_san = {font.name for font in font_manager.fontManager.ttflist}
        font = next((f for f in self.muc["font"] if f in co_san), "DejaVu Sans")
        for ax in fig.axes:
            for chu in [ax.title, ax.xaxis.label, ax.yaxis.label, *ax.texts,
                        *ax.get_xticklabels(), *ax.get_yticklabels()]:
                chu.set_fontfamily(font)
        for chu in fig.texts:
            chu.set_fontfamily(font)
        try:
            fig.savefig(tep, dpi=self.muc["dpi"], bbox_inches="tight")
        finally:
            fig.clear()
        return tep

    def ve_h1(self, df: pd.DataFrame) -> Path | None:
        """H1: trung vị đơn giá theo điểm tiện ích và loại hình từ bảng Q1."""
        bang = self.phan_tich.phan_tich_tien_ich(df)
        if bang.empty:
            return None
        fig = self._hinh()
        ax = fig.subplots()
        diem = sorted(int(x) for x in bang["diem_tich_hop_tien_ich"].dropna().unique())
        x = np.arange(len(diem))
        loai_hinh = self.phan_tich.muc["loai_hinh_nghien_cuu"]
        do_rong = self.muc["do_rong_cot"]
        for i, loai in enumerate(loai_hinh):
            nhom = bang.loc[bang["loai_hinh"].eq(loai)].set_index(
                "diem_tich_hop_tien_ich")
            cao = [nhom.loc[d, "gia_m2_trung_vi"] / 1000 if d in nhom.index
                   else np.nan for d in diem]
            bars = ax.bar(x + (i - .5) * do_rong, cao, width=do_rong,
                          color=self.mau[i], label=loai)
            for bar, d, y in zip(bars, diem, cao):
                if np.isfinite(y):
                    n = int(nhom.loc[d, "so_tin"])
                    canh_bao = "*" if n < self.phan_tich.muc[
                        "mau_nho_can_canh_bao"] else ""
                    ax.annotate(f"n={n:,}{canh_bao}",
                                (bar.get_x() + bar.get_width() / 2, y),
                                xytext=(0, 4), textcoords="offset points",
                                ha="center", fontsize=8)
        ax.set_xticks(x, [str(d) for d in diem])
        ax.set_xlabel("Điểm tiện ích đã xác nhận")
        ax.set_ylabel("Trung vị giá thuê (nghìn VND/m²/tháng)")
        ax.set_title("H1. Giá thuê/m² theo điểm tiện ích và loại hình")
        ax.legend(title="Loại hình")
        ax.grid(axis="y", alpha=.2)
        ket_qua = self.phan_tich.tra_loi_cau_hoi(df)
        chenh = [ket_qua[f"q1_{ma}_chenh_pct"] for ma in ("phong_tro", "can_ho")]
        ghi_chu = "; ".join(f"{loai}: điểm 3 so với 2 {v:+.1f}%"
                             for loai, v in zip(loai_hinh, chenh) if v is not None)
        fig.text(.5, .02, ghi_chu + "   * Nhóm dưới 30 tin.", ha="center", fontsize=9)
        fig.subplots_adjust(bottom=.20, top=.88)
        return self._luu(fig, "h1")

    def ve_h2(self, df: pd.DataFrame) -> Path | None:
        """H2: boxplot Q2 theo mốc YAML; chỉ ẩn dấu ngoại lệ trên hình."""
        bang = self.phan_tich.loc_cau_hoi(df, 2)
        if bang.empty:
            return None
        thong_ke = self.phan_tich.phan_tich_khoang_cach(df)
        nhan = self.phan_tich.muc["nhan_khoang_cach"]
        bang["nhom"] = pd.cut(bang["kc_dai_hoc_duong_di_m"],
                             bins=[*self.phan_tich.muc["moc_khoang_cach_m"], np.inf],
                             labels=nhan, right=False)
        fig = self._hinh(self.muc["chieu_cao_h2"])
        axes = fig.subplots(1, 2, sharey=True)
        for ax, loai, mau in zip(axes, self.phan_tich.muc[
            "loai_hinh_nghien_cuu"], self.mau):
            nhom = bang.loc[bang["loai_hinh"].eq(loai)]
            du_lieu = [nhom.loc[nhom["nhom"].eq(ten), "gia_thue_m2"].to_numpy()
                       / 1000 for ten in nhan]
            vi_tri = [i + 1 for i, gia in enumerate(du_lieu) if len(gia)]
            if vi_tri:
                ax.boxplot([du_lieu[i - 1] for i in vi_tri], positions=vi_tri,
                           showfliers=False, patch_artist=True,
                           boxprops={"facecolor": mau, "alpha": .6},
                           medianprops={"color": "#222222"})
            ax.set_xticks(range(1, len(nhan) + 1),
                          self.muc["nhan_khoang_cach_ngan"])
            ax.set_xlabel("Khoảng cách đường đi (km)")
            ax.set_title(loai)
            ax.grid(axis="y", alpha=.2)
            dem = thong_ke.loc[thong_ke["loai_hinh"].eq(loai)].set_index(
                "nhom_khoang_cach")
            for i, ten in enumerate(nhan, start=1):
                n = int(dem.loc[ten, "so_tin"]) if ten in dem.index else 0
                ax.text(i, .02, f"n={n:,}", ha="center", va="bottom",
                        transform=ax.get_xaxis_transform(), fontsize=8)
        axes[0].set_ylabel("Giá thuê (nghìn VND/m²/tháng)")
        fig.suptitle("H2. Giá thuê/m² theo khoảng cách đến đại học")
        fig.text(.5, .02, "Điểm ngoại lệ chỉ ẩn trên hình; thống kê giữ đủ tin.",
                 ha="center", fontsize=9)
        fig.subplots_adjust(left=.08, right=.97, bottom=.20, top=.88, wspace=.10)
        return self._luu(fig, "h2")

    def ve_h3(self, df: pd.DataFrame) -> Path | None:
        """H3: hexbin toàn bộ Q2 và hệ số tương quan từ BoPhanTich."""
        bang = self.phan_tich.loc_cau_hoi(df, 2)
        if bang.empty:
            return None
        tuong_quan = self.phan_tich.tuong_quan(df)
        dong = tuong_quan.loc[tuong_quan["cap_nhom"].eq("toan_bo")
                              & tuong_quan["phuong_phap"].eq("dijkstra")].iloc[0]
        gioi_han_y = float(bang["gia_thue_m2"].quantile(
            self.muc["phan_vi_gioi_han_h3"]) / 1000)
        trong_khung = bang["gia_thue_m2"].le(gioi_han_y * 1000)
        so_ngoai_khung = int((~trong_khung).sum())
        fig = self._hinh()
        ax = fig.subplots()
        anh = ax.hexbin(bang.loc[trong_khung, "kc_dai_hoc_duong_di_m"] / 1000,
                        bang.loc[trong_khung, "gia_thue_m2"] / 1000,
                        gridsize=self.muc["hexbin_luoi"], mincnt=1,
                        cmap=self.muc["hexbin_bang_mau"], bins="log")
        fig.colorbar(anh, ax=ax, label="Số tin trong ô (thang log)")
        ax.set_ylim(0, gioi_han_y)
        ax.set_title("H3. Khoảng cách đường đi và giá thuê/m²")
        ax.set_xlabel("Khoảng cách đường đi đến đại học (km)")
        ax.set_ylabel("Giá thuê (nghìn VND/m²/tháng)")
        ax.text(.02, .98, f"n={int(dong['so_tin']):,}\n"
                f"Pearson={dong['pearson']:.3f}; Spearman={dong['spearman']:.3f}",
                ha="left", va="top", transform=ax.transAxes,
                bbox={"facecolor": "white", "alpha": .85, "edgecolor": "none"})
        fig.text(.5, .02, f"Trục giá giới hạn P99; {so_ngoai_khung:,} tin ngoài "
                 "khung vẫn thuộc tương quan. Không suy ra nhân quả.",
                 ha="center", fontsize=9)
        fig.subplots_adjust(left=.11, right=.94, bottom=.16, top=.90)
        return self._luu(fig, "h3")

    def ve_h4(self, df: pd.DataFrame) -> Path | None:
        """H4: so sánh Haversine và Dijkstra tới cùng trường đại học."""
        thong_ke = self.phan_tich.so_sanh_haversine_dijkstra(df)
        bang = df.loc[df["trang_thai_dinh_tuyen"].eq("thanh_cong")]
        x = pd.to_numeric(bang["kc_dai_hoc_haversine_m"], errors="coerce") / 1000
        y = pd.to_numeric(bang["kc_dai_hoc_duong_di_m"], errors="coerce") / 1000
        hop_le = x.notna() & y.notna() & np.isfinite(x) & np.isfinite(y)
        if not hop_le.any():
            return None
        fig = self._hinh()
        ax = fig.subplots()
        ax.hexbin(x[hop_le], y[hop_le], gridsize=self.muc["hexbin_luoi"],
                  mincnt=1, cmap=self.muc["hexbin_bang_mau"], bins="log")
        gioi_han = float(max(x[hop_le].max(), y[hop_le].max()))
        ax.plot([0, gioi_han], [0, gioi_han], "--", color=self.mau[2],
                label="Đường tham chiếu y = x")
        ax.set_xlim(left=0)
        ax.set_ylim(bottom=0)
        ax.set_title("H4. Đường chim bay và đường đi tới cùng trường")
        ax.set_xlabel("Haversine tới trường Dijkstra chọn (km)")
        ax.set_ylabel("Đường đi Dijkstra (km)")
        ax.legend()
        dong = thong_ke.loc[thong_ke["loai_hinh"].eq("tat_ca")].iloc[0]
        fig.text(.5, .02, f"n={int(hop_le.sum()):,}; trường được chọn khác: "
                 f"{int(dong['so_chon_truong_khac']):,} "
                 f"({dong['ty_le_chon_truong_khac_pct']:.1f}%).",
                 ha="center", fontsize=9)
        fig.subplots_adjust(left=.11, right=.96, bottom=.16, top=.90)
        return self._luu(fig, "h4")

    def ve_h5(self, df: pd.DataFrame) -> Path | None:
        """H5: cột chồng ba trạng thái tiện ích, mẫu số theo loại hình."""
        cot = ["loai_hinh", "trong_pham_vi_nghien_cuu", "co_noi_that_co_ban",
               "co_cua_so", "co_ban_cong", "khoang_cach_cho_m",
               "khoang_cach_cua_hang_tien_loi_m", "du_dieu_kien_cau_hoi_1",
               "diem_tich_hop_tien_ich", "gia_thue_m2"]
        self.phan_tich.kiem_tra_luoc_do(df, cot)
        loai_hinh = self.phan_tich.muc["loai_hinh_nghien_cuu"]
        bang = df.loc[df["trong_pham_vi_nghien_cuu"].eq(True)
                      & df["loai_hinh"].isin(loai_hinh)].copy()
        if bang.empty:
            return None
        ban_kinh = self.cau_hinh.lay("tien_ich", "ban_kinh_m")
        cho = pd.to_numeric(bang["khoang_cach_cho_m"], errors="coerce")
        cua_hang = pd.to_numeric(bang["khoang_cach_cua_hang_tien_loi_m"],
                                 errors="coerce")
        ghep = self.phan_tich._hoac_ba_trang_thai
        tieu_chi = {
            "Nội thất": bang["co_noi_that_co_ban"].astype("Int8"),
            "Cửa sổ/ban công": ghep(bang["co_cua_so"], bang["co_ban_cong"]),
            "Chợ/cửa hàng gần": ghep(
                cho.le(ban_kinh).where(cho.notna()).astype("Int8"),
                cua_hang.le(ban_kinh).where(cua_hang.notna()).astype("Int8")),
        }
        phu = self.phan_tich.do_phu_tien_ich(df).set_index("loai_hinh")
        nhan, phan = [], []
        for loai in loai_hinh:
            mask = bang["loai_hinh"].eq(loai)
            n = int(mask.sum())
            if not n:
                continue
            for ten, cot_gia_tri in tieu_chi.items():
                gia = cot_gia_tri.loc[mask]
                nhan.append(f"{loai}\n{ten}")
                phan.append([100 * int(gia.eq(v).sum()) / n for v in (1, 0)]
                            + [100 * int((~gia.isin([0, 1])).sum()) / n])
        fig = self._hinh(self.muc["chieu_cao_h5"])
        ax = fig.subplots()
        x = np.arange(len(nhan))
        day = np.zeros(len(nhan))
        for i, ten in enumerate(("Có", "Không", "Chưa xác định")):
            gia_tri = [hang[i] for hang in phan]
            bars = ax.bar(x, gia_tri, bottom=day, color=self.mau[i],
                          label=ten, width=.72)
            for bar, val, start in zip(bars, gia_tri, day):
                if val >= self.muc["nguong_nhan_phan_tram"]:
                    ax.text(bar.get_x() + bar.get_width() / 2, start + val / 2,
                            f"{val:.0f}%", ha="center", va="center", fontsize=8)
            day += gia_tri
        ax.set_xticks(x, nhan)
        ax.set_ylim(0, 100)
        ax.set_ylabel("Tỷ lệ tin đăng (%)")
        ax.set_title("H5. Độ phủ thông tin tiện ích theo loại hình")
        fig.legend(loc="upper center", bbox_to_anchor=(.5, .89), ncol=3)
        ghi_chu = "; ".join(
            f"{loai}: n={int(phu.loc[loai, 'so_tin_pham_vi']):,}, "
            f"đủ Q1={phu.loc[loai, 'ty_le_du_q1_pct']:.1f}%"
            for loai in loai_hinh if loai in phu.index)
        fig.text(.5, .02, "Mẫu số mỗi cột: tin trong phạm vi từng loại hình. "
                 + ghi_chu, ha="center", fontsize=9)
        fig.subplots_adjust(left=.08, right=.97, bottom=.24, top=.78)
        return self._luu(fig, "h5")

    def ve_tat_ca(self, df: pd.DataFrame) -> list[Path]:
        """Xuất các hình có dữ liệu; cảnh báo nếu một hình không đủ dữ liệu."""
        self.phan_tich.kiem_tra_luoc_do(df, [
            "loai_hinh", "gia_thue_m2", "trong_pham_vi_nghien_cuu",
            "du_dieu_kien_cau_hoi_1", "du_dieu_kien_cau_hoi_2",
        ])
        if df.empty:
            raise LoiDuLieu("Bảng vẽ biểu đồ rỗng")
        self.thu_muc_ra.mkdir(parents=True, exist_ok=True)
        ket_qua = []
        for ten, ve in (("H1", self.ve_h1), ("H2", self.ve_h2),
                        ("H3", self.ve_h3), ("H4", self.ve_h4),
                        ("H5", self.ve_h5)):
            tep = ve(df)
            if tep is None:
                warnings.warn(f"{ten}: không đủ dữ liệu để vẽ", stacklevel=2)
            else:
                ket_qua.append(tep)
        return ket_qua


def ve_bieu_do(df: pd.DataFrame, thu_muc_ra: str | Path) -> list[Path]:
    """Wrapper mỏng xuất PNG vào đúng thư mục được chỉ định."""
    return BoVeBieuDo(thu_muc_ra).ve_tat_ca(df)
