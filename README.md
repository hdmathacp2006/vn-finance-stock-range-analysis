# So sanh bien do gia trong phien cua co phieu nganh tai chinh Viet Nam theo hai danh muc phan nganh (07/2021-12/2022)

## Cau hoi phan tich

Tu thang 7/2021 den het thang 12/2022, trong mau co phieu Viet Nam co mat o ca hai danh muc va co cung nhan thi truong sau chuan hoa, bien do gia trong phien dien hinh cua nhom duoc ca hai danh muc xep vao tai chinh chenh bao nhieu diem phan tram so voi nhom chi duoc mot danh muc xep vao tai chinh, va chenh lech tuyet doi lon nhat o HOSE, HNX hay UPCoM?

## Nguon du lieu

Chuong trinh ket hop ba nguon du lieu doc lap va doi chieu cheo theo khoa `ticker`:

1. **Du lieu gia OHLCV theo ngay (Kaggle):** `data/raw/vietnam-stock-market-ohlc-price-data.zip` (chua cac tep CSV theo tung ma trong `OHLC_data_all_time/`).
2. **Danh muc co phieu lich su (Mendeley):** `data/raw/Company_list.csv` (ma co phieu, ten cong ty, nganh theo chuan lich su, san giao dich).
3. **Danh muc phan nganh REST API (Hugging Face):** `data/raw/hf_pages/page-0000.json` den `page-1300.json` (du lieu phan trang gom 100 dong/trang, doi chieu khop tung o voi `data/external/vietnam.csv`).

Xem chi tiet duong dan tai va ma bam SHA-256 trong [data/raw/CACH_LAY_DU_LIEU.md](data/raw/CACH_LAY_DU_LIEU.md).

## Cach chay

```powershell
# 1. Tao va kich hoat moi truong ao
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Cai dat phu thuoc da ghim phien ban
pip install -r requirements.txt

# 3. Dat tep ZIP gia tu Kaggle vao data/raw/ theo huong dan trong data/raw/CACH_LAY_DU_LIEU.md
#    (cac tep Company_list.csv, hf_pages/, vietnam.csv da co san trong repo)

# 4. Chay toan bo kiem thu don vi va ca bien (offline, khong can data/)
python -m pytest -q

# 5. Chay toan bo quy trinh (nap -> lam-sach -> phan-tich -> bieu-do)
python chay.py --giai-doan tat-ca --cau-hinh cau_hinh.yaml
```

Co the chay tung giai doan rieng le qua `--giai-doan` voi cac gia tri `nap`, `lam-sach`, `phan-tich`, `bieu-do`, hoac `tat-ca`.

## Cau truc thu muc

```text
vn-finance-stock-range-analysis/
|-- README.md
|-- PHAN_CONG.md
|-- requirements.txt
|-- cau_hinh.yaml
|-- chay.py
|-- .gitignore
|-- data/
|   |-- raw/                  # Du lieu goc, chi doc
|   |-- external/             # Bang doi chieu API vietnam.csv
|   |-- interim/              # Du lieu trung gian sinh ra tu ma
|   `-- processed/            # Du lieu sach phien_sach.csv
|-- src/
|   `-- bien_do_co_phieu/
|       |-- __init__.py       # Xuat du 6 ham giao dien cong khai
|       |-- cau_hinh.py       # Doc va kiem tra cau_hinh.yaml
|       |-- lop_co_so.py      # Lop truu tuong, ngoai le, kiem toan, helper chung
|       |-- nap.py            # Cac lop doc ZIP, CSV, REST API
|       |-- lam_sach.py       # Lam sach va hop nhat 3 nguon
|       |-- bo_tro_lam_sach.py# Ham bo tro lam sach du lieu
|       |-- bo_tro_chay.py    # Ham bo tro CLI, xuat CSV va tom_tat.json
|       |-- phan_tich.py      # Facade dieu phoi cac mo-dun phan tich
|       |-- phan_tich_mo_ta.py# Thong ke mo ta hai cap
|       |-- phan_tich_do_nhay.py     # Do nhay, theo quy va bo tung ma
|       |-- phan_tich_thong_ke.py    # Mann-Whitney U, Holm, Cliff's delta, Bootstrap
|       |-- phan_tich_hoc_may.py     # Hoi quy OLS/Ridge va phan loai ML
|       |-- phan_tich_khong_giam_sat.py # PCA Scree/Biplot va phan cum K-Means/HAC
|       |-- phan_tich_sql.py  # Truy van SQLite in-memory (CTE, CASE, RANK)
|       |-- phan_tich_tong_ket.py    # Tong hop chi so tra loi cau hoi
|       |-- bieu_do.py        # Dieu phoi xuat 7 bieu do PNG >= 150 dpi
|       |-- bieu_do_phong_cach.py    # Bang mau Okabe-Ito, chu thich DS100
|       |-- bieu_do_co_ban.py # Bieu do h1..h4 (bar, do nhay, KDE violin, quy)
|       |-- bieu_do_khong_giam_sat.py# Dashboard 2x2 PCA & phan cum (h6)
|       `-- bieu_do_nang_cao.py      # Kiem dinh/hoi quy (h5) & bien doi log (h7)
|-- tests/
|   |-- conftest.py
|   |-- du_lieu_mau/
|   |-- test_nap.py
|   |-- test_lam_sach.py
|   |-- test_bieu_do.py
|   `-- test_phan_tich_mo_rong.py
`-- ket_qua/
    |-- hinh/                 # Cac bieu do PNG (h1..h7)
    |-- bang/                 # Cac bang thong ke CSV (b1..b18)
    |-- tom_tat.json          # Tep tong hop ket qua chay
    `-- nhat_ky.log           # Nhat ky chay tung giai doan
```

## Danh sach lop

| Ten lop | Tep chua | Trach nhiem |
|---|---|---|
| `ProjectError` | `src/bien_do_co_phieu/lop_co_so.py` | Ngoai le rieng cua du an cho loi cau hinh, du lieu va phan tich. |
| `DataSource` | `src/bien_do_co_phieu/lop_co_so.py` | Lop truu tuong dinh nghia giao dien doc du lieu tho `read`. |
| `CleaningLog` | `src/bien_do_co_phieu/lop_co_so.py` | Ghi nhan so dong qua tung moc va 4 bo dem khuyet tat. |
| `ZipPriceSource` | `src/bien_do_co_phieu/nap.py` | Doc cac tep CSV gia OHLCV trong kho ZIP va loc khung ngay. |
| `CatalogCsvSource` | `src/bien_do_co_phieu/nap.py` | Doc va chuan hoa ten cot cho danh muc lich su Mendeley CSV. |
| `PaginatedApiSource` | `src/bien_do_co_phieu/nap.py` | Kiem tra va tai tao bang danh muc tu cac trang JSON REST API. |
| `DataLoader` | `src/bien_do_co_phieu/nap.py` | Dieu phoi 3 nguon doc du lieu va doi chieu API voi `vietnam.csv`. |
| `DescriptiveRangeAnalyzer` | `src/bien_do_co_phieu/phan_tich_mo_ta.py` | Tinh thong ke mo ta hai cap (`median_pct`, `q1_pct`, `q3_pct`), do nhay, quy, LOO. |
| `RangeAnalyzer` | `src/bien_do_co_phieu/phan_tich.py` | Lop facade ket noi mo ta, suy luan, ML, PCA/cum va SQL. |
| `StatisticalInferenceAnalyzer` | `src/bien_do_co_phieu/phan_tich_thong_ke.py` | Kiem dinh Mann-Whitney U, hieu chinh Holm, Cliff's delta va Bootstrap 95%. |
| `ExplanatoryModeler` | `src/bien_do_co_phieu/phan_tich_hoc_may.py` | Chay sklearn Pipeline OLS/Ridge kiem soat nhieu va phan loai hanh vi. |
| `UnsupervisedRangeAnalyzer` | `src/bien_do_co_phieu/phan_tich_khong_giam_sat.py` | Tinh PCA Scree/2D Biplot va phan cum K-Means doi chieu HAC (ARI). |
| `SqlRangeAnalyzer` | `src/bien_do_co_phieu/phan_tich_sql.py` | Chay truy van SQLite in-memory (CTE, `GROUP BY HAVING`, `RANK`) doi chieu. |
| `ChartRenderer` | `src/bien_do_co_phieu/bieu_do.py` | Tao va xuat 7 bieu do PNG theo chuan DS100 tu ket qua phan tich. |
| `PipelineRunner` | `chay.py` | Dieu phoi 4 giai doan chay CLI, ghi log va xuat `tom_tat.json`. |

## Quyet dinh lam sach du lieu

| Khuyet tat gap phai | Cach xu ly | Ly do chon cach do |
|---|---|---|
| Gia tri thieu o ngay, gia, khoi luong hoac `ticker` | Chuyen chuoi rong thanh `NA` va loai bo dong thieu o cac cot bat buoc; giu nguyen `sector` thieu de loc minh bach. | Khong suy dien hay dien gia tri gia cho phien giao dich; giu dung mau co du phan nganh o ca 2 nguon. |
| Ban ghi trung lap trong bang gia va danh muc | Goi `drop_duplicates(keep="first")` va kiem tra `validate="many_to_one"` khi ghep theo `ticker`. | Tranh nhan ban so dong khi `merge`, dam bao moi ma chi co 1 ho so o moi danh muc. |
| Kieu du lieu sai (ngay/gia/khoi luong khong hop le, `volume <= 0`, OHLC nghich ly) | Ep kieu bang `pd.to_datetime`/`pd.to_numeric` voi `errors="coerce"`, loai `volume <= 0` va phien vi pham `low <= open,close <= high`. | Loai bo phien loi ghi nhan hoac khong co thanh khoan truoc khi tinh `range_pct`. |
| Danh muc va ten san chua chuan hoa (khoang trang, chu hoa/thuong, NFC) | Chuan hoa Unicode NFC, gom khoang trang thua, viet hoa `ticker` va nhan san truoc khi ghep va loc cung san. | Giup khop chinh xac ma co phieu va loai cac ma khac nhan san giua 2 danh muc. |

## Ket qua chinh

Sau khi dat du lieu gia tho tu Kaggle vao `data/raw/` va chay `python chay.py --giai-doan tat-ca`, toan bo ket qua dinh luong duoc xuat tu dong vao `ket_qua/tom_tat.json`, `ket_qua/bang/b1..b18.csv` va 7 bieu do trong `ket_qua/hinh/`:

- **Mo ta hai cap (`52.075` phien sach, `147` ma):** Toan mau `ca_hai` (`3,6702%`) thap hon `chi_mot` (`4,4536%`) la `-0,7834` diem phan tram. Theo san: **UPCoM `-3,0953` dpt** (chenh tuyet doi lon nhat), **HOSE `-0,8672` dpt**, **HNX `-0,1222` dpt**.
- **Kiem dinh suy luan & Bootstrap 95% (`b10`):** Sau hieu chinh da kiem dinh Holm cho 4 phep kiem (`p_holm`: HOSE `0,1028`, UPCoM `0,2387`, HNX `0,6361`, toan mau `0,1028`), **khong san nao con y nghia thong ke** o nguong `0,05` (`p` tho chi mang tinh tham do). Hieu ung o muc nho den trung binh (Cliff's `d = -0,280` tai HOSE; `-0,389` tai UPCoM) kem khoang tin cay Bootstrap 95% rong (`[-5,3059; +0,7444]` tai UPCoM do co mau nho `9` vs `16` ma).
- **Do nhay theo quy & bo tung ma (`b8`, `b9`):** Tai UPCoM, chenh lech am tap trung o `2021Q3`–`2022Q1` (`-1,65`; `-3,53`; `-2,39` dpt) va doi dau sang `+2,21` dpt o `2022Q4`. Khi bo lan luot tung ma (`25` ma UPCoM), ca 25 lan deu giu dau am (`-3,4247` den `-2,7658` dpt).
- **Hoi quy kiem soat nhieu & Phan loai ML (`b11`, `b12`):** Cung khung hoi quy OLS, chenh lech trung binh tai UPCoM giam tu `-2,3909` (khong kiem soat) xuong `-1,0755` dpt sau khi kiem soat thanh khoan, muc gia va so phien (Ridge `alpha=1,0` cho `-0,8177` dpt); trong do `ln(1+close)` tuong quan am manh voi bien do (`r = -0,6492`). Phan loai Stratified 5-Fold dat `ROC-AUC = 0,6418` (`LogisticRegression`) va `0,6736` (`RandomForestClassifier`).
- **PCA, Phan cum & SQL doi chieu (`b13`–`b18`, `h6`, `h7`):** 2 thanh phan chinh dau giu `72,19%` phuong sai hanh vi (`PC1 = 53,24%`, `PC2 = 18,94%`). K-Means (`Silhouette = 0,5931`) va HAC (`Silhouette = 0,6233`) cung chon `K = 2` cum (`ARI = 0,6173`). Truy van SQLite khop du `52.075` phien va ghi nhan `43,5874%` phien UPCoM co bien do >= 5%.

## Moi truong

- **He dieu hanh:** Windows 11
- **Phien ban Python:** Python 3.14.4
- **Thu vien chinh:** `numpy`, `pandas`, `matplotlib`, `scikit-learn`, `scipy`, `PyYAML`, `pytest` (ghim phien ban trong `requirements.txt`)
