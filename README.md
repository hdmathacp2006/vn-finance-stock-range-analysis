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

- **Mo ta hai cap (`52.075` phien sach, `147` ma):** Chenh lech trung vi theo san (`ca_hai - chi_mot`): **UPCoM `-3,095` dpt** (chenh tuyet doi lon nhat), **HOSE `-0,867` dpt**, **HNX `-0,122` dpt**.
- **Do nhay theo quy & bo tung ma (`b8`, `b9`):** Danh gia dien bien chenh lech theo tung quy tu `2021Q3` den `2022Q4` va kiem tra tinh on dinh dau khi bo lan luot tung ma tai san chênh lon nhat.
- **Hoi quy kiem soat nhieu & Phan loai ML (`b10`, `b11`, `h5`):** Uoc luong chenh lech bang OLS chua kiem soat, OLS co kiem soat va Ridge (`alpha = 1,0`) theo quy mo phien, thanh khoan va muc gia; danh gia kha nang phan biet hanh vi nhom `ca_hai` bang `LogisticRegression` (Stratified CV ROC-AUC).

*(Con so chi tiet cua lan chay chinh thuc duoc ghi day du trong `ket_qua/tom_tat.json`.)*

## Moi truong

- **He dieu hanh:** Windows 11
- **Phien ban Python:** Python 3.14.4
- **Thu vien chinh:** `numpy`, `pandas`, `matplotlib`, `scikit-learn`, `PyYAML`, `pytest` (ghim phien ban trong `requirements.txt`)
