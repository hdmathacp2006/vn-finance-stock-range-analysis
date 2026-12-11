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
|-- notebooks/
|   `-- 1.0-khao-sat-ban-dau.ipynb
|-- src/
|   `-- bien_do_co_phieu/
|       |-- __init__.py       # Xuat du 6 ham giao dien cong khai
|       |-- cau_hinh.py       # Doc va kiem tra cau_hinh.yaml
|       |-- lop_co_so.py      # Lop truu tuong, ngoai le, kiem toan, helper chung
|       |-- nap.py            # Cac lop doc ZIP, CSV, REST API
|       |-- bo_tro_lam_sach.py# Quy tac loc danh muc va ham bo tro lam sach
|       |-- lam_sach.py       # Lam sach va hop nhat 3 nguon
|       |-- phan_tich.py      # Thong ke mo ta hai cap, do nhay, theo quy, LOO
|       |-- phan_tich_hoc_may.py # Hoi quy OLS/Ridge kiem soat nhieu va phan loai ML
|       |-- bieu_do.py        # Ve 5 bieu do PNG do phan giai >= 150 dpi
|       `-- bo_tro_chay.py    # Ham bo tro CLI, xuat CSV va tom_tat.json
|-- tests/
|   |-- conftest.py
|   |-- du_lieu_mau/
|   |-- test_nap.py
|   |-- test_lam_sach.py
|   |-- test_phan_tich.py
|   `-- test_bieu_do.py
|-- ket_qua/
|   |-- hinh/                 # Cac bieu do PNG (h1..h5)
|   |-- bang/                 # Cac bang thong ke CSV (b1..b11)
|   |-- tom_tat.json          # Tep tong hop ket qua chay
|   `-- nhat_ky.log           # Nhat ky chay tung giai doan
`-- tai_lieu/
    |-- BAO_CAO.pdf
    |-- SLIDE.pdf
    `-- tu_dien_du_lieu.md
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
| `CatalogRules` | `src/bien_do_co_phieu/bo_tro_lam_sach.py` | Kiem tra dieu kien cung san, du phan nganh va gan nhan `ca_hai`/`chi_mot`. |
| `LamSachDuLieu` | `src/bien_do_co_phieu/lam_sach.py` | Dieu phoi quy trinh lam sach, chuan hoa, ghep bang va tinh `range_pct`. |
| `RangeAnalyzer` | `src/bien_do_co_phieu/phan_tich.py` | Tinh thong ke mo ta hai cap, do nhay, theo quy va bo tung ma (LOO). |
| `ExplanatoryModeler` | `src/bien_do_co_phieu/phan_tich_hoc_may.py` | Chay sklearn Pipeline hoi quy OLS/Ridge kiem soat nhieu va phan loai LogisticRegression. |
| `ChartRenderer` | `src/bien_do_co_phieu/bieu_do.py` | Tao va xuat cac bieu do PNG do phan giai >= 150 dpi tu ket qua phan tich. |
| `PipelineRunner` | `chay.py` | Dieu phoi 4 giai doan chay CLI, ghi log va xuat `tom_tat.json`. |

## Quyet dinh lam sach du lieu

| Khuyet tat gap phai | Cach xu ly | Ly do chon cach do |
|---|---|---|
| Gia tri thieu o ngay, gia, khoi luong hoac `ticker` | Chuyen chuoi rong thanh `NA` va loai bo dong thieu o cac cot bat buoc; giu nguyen `sector` thieu de loc minh bach. | Khong suy dien hay dien gia tri gia cho phien giao dich; giu dung mau co du phan nganh o ca 2 nguon. |
| Ban ghi trung lap trong bang gia va danh muc | Goi `drop_duplicates(keep="first")` va kiem tra `validate="many_to_one"` khi ghep theo `ticker`. | Tranh nhan ban so dong khi `merge`, dam bao moi ma chi co 1 ho so o moi danh muc. |
| Kieu du lieu sai (ngay/gia/khoi luong khong hop le, `volume <= 0`, OHLC nghich ly) | Ep kieu bang `pd.to_datetime`/`pd.to_numeric` voi `errors="coerce"`, loai `volume <= 0` va phien vi pham `low <= open,close <= high`. | Loai bo phien loi ghi nhan hoac khong co thanh khoan truoc khi tinh `range_pct`. |
| Danh muc va ten san chua chuan hoa (khoang trang, chu hoa/thuong, NFC) | Chuan hoa Unicode NFC, gom khoang trang thua, viet hoa `ticker` va nhan san truoc khi ghep va loc cung san. | Giup khop chinh xac ma co phieu va loai cac ma khac nhan san giua 2 danh muc. |

## Ket qua chinh

Sau khi dat du lieu gia tho tu Kaggle vao `data/raw/` va chay `python chay.py --giai-doan tat-ca`, toan bo ket qua dinh luong duoc xuat tu dong vao `ket_qua/tom_tat.json`, `ket_qua/bang/b1..b11.csv` va 5 bieu do trong `ket_qua/hinh/`:

- **Mo ta hai cap (`52.075` phien sach, `147` ma):** Chenh lech trung vi theo san (`ca_hai - chi_mot`): **UPCoM `-3,0953` dpt** (`3,6342%` so voi `6,7294%`, chenh tuyet doi lon nhat `3,0953` dpt), **HOSE `-0,8672` dpt** (`3,3868%` so voi `4,2540%`), **HNX `-0,1222` dpt** (`4,9288%` so voi `5,0510%`).
- **Do nhay theo quy & bo tung ma (`b8`, `b9`):** Tai UPCoM, chenh lech am keo dai tu `2021Q3` den `2022Q3` (`-1,6496`; `-3,5253`; `-2,3866`; `-0,1363`; `-1,3014` dpt) va doi dau sang `+2,2139` dpt o `2022Q4`. Khi bo lan luot tung ma trong `25` ma UPCoM, ca `25/25` lan deu giu dau am (`-3,4247` den `-2,7658` dpt).
- **Hoi quy kiem soat nhieu & Phan loai ML (`b10`, `b11`, `h5`):** Tai UPCoM, uoc luong chenh lech giam tu `-2,3909` dpt (OLS chua kiem soat) xuong `-1,0755` dpt (OLS co kiem soat `log_so_phien`, `log_volume`, `log_close`) va `-0,8177` dpt voi Ridge (`alpha = 1,0`; `R2 CV = 0,3651` so voi OLS `0,3436`), trong do `log_close` tuong quan am voi bien do (`r = -0,6492`). Mo hinh `LogisticRegression` (Stratified 5-Fold tren `147` ma) dat `ROC-AUC = 0,6399` (`balanced_accuracy = 0,5698`).

### Cau chuyen du lieu

1. **Nguyen nhan goc cua su tach nhom (`h1`, `b3`):** Trong `88` ma `chi_mot`, co toi `85` ma chi duoc Hugging Face xep vao `Finance`, gom **`63` ma Bat dong san / Phat trien BDS** (`35` Phat trien BDS + `28` BDS). Nguoc lai, `59` ma `ca_hai` la tai chinh loi thuan tuy (`26` Chung khoan, `22` Ngan hang, `11` Bao hiem).
2. **Vi sao UPCoM bung no chenh lech va gop phien co mat 77% (`h2`, `h3`):** Tren UPCoM (bien do tran ±15%), nhom `chi_mot` co thi gia trung vi chi `9.108 VND` (`203,5` phien) so voi `16.120 VND` (`379` phien) o `ca_hai`; dac biet `6` ma penny (`PVR 11,76%`, `CMI 11,11%`, `PVX 11,11%`, `VES 9,52%`, `PIV 8,70%`, `PXA 8,33%`) giao dich han che `47-76` phien nen bi lan at khi gop phien (`-0,7044` so voi `-3,0953` dpt), du bo tung ma `25/25` lan van giu dau am.
3. **Cu dao chieu `2022Q4` (`h4`):** Sau 5 quy am lien tiep, cuoi nam 2022 nhom tai chinh loi UPCoM rung lac manh (`BLI 10,83%`, `SBS 10,20%`, `BMS 7,81%`; trung vi nhom nhay tu `3,01%` len `6,33%`) trong khi `4` ma `chi_mot` (`CMI`, `PBT`, `SJM`, `VNI`) dong bang bien do `0%` (trung vi `4,12%`), day chenh lech sang `+2,2139` dpt.

### Actionable Insights

- **Ky su du lieu & Quant:** Khong dung mot danh muc don le (nhu phan nganh quoc te gop chung BDS vao `Finance`) de xay ro nganh tai chinh Viet Nam; bat buoc doi chieu giao 2 nguon hoac tach rieng BDS truoc khi tinh rui ro.
- **Nha dau tu & Quan tri rui ro:** Khong ap chung mot nguong stop-loss/VaR cho ca ro "Finance"; can tach nguong theo san va phan nhom tai chinh loi (`TV ~3,4%-3,6%`) voi BDS/penny (`TV ~6,7%`, dinh `11,8%`), ket hop bo loc thi gia (`r = -0,6492`) va cap nhat theo che do quy.
- **Phuong phap dinh luong & Bao cao:** Uu tien trung vi hai cap (deu theo ma) thay vi gop phien tho khi so phien khong deu, va kiem soat thi gia/thanh khoan bang hoi quy Ridge (`R2 CV = 0,3651`) de tranh phong dai sai lech o co mau nho.

*(Con so chi tiet cua lan chay chinh thuc duoc ghi day du trong `ket_qua/tom_tat.json`.)*

## Moi truong

- **He dieu hanh:** Windows 11
- **Phien ban Python:** Python 3.14.4
- **Thu vien chinh:** `numpy`, `pandas`, `matplotlib`, `scikit-learn`, `PyYAML`, `pytest` (ghim phien ban trong `requirements.txt`)
