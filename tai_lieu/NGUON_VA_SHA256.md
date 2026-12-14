# Tệp đầu vào và SHA-256

Để chạy ngoại tuyến, tải [bộ 17 tệp của nhóm](https://drive.google.com/drive/folders/1zf6FqsrusHPczAn9qTXy2351moCfPVEY) và đặt hai thư mục `raw` và `external` trong `data/`. Đối chiếu đường dẫn, dung lượng và mã băm ở bảng dưới. Nếu dùng chế độ tự động, chương trình đọc ID của từng tệp trong [cấu hình](../cau_hinh.yaml).

Nếu chỉ cần tệp giá, tải ZIP giá v2 từ URL sau (hoặc link Google Drive dự phòng của nhóm), giữ nguyên ZIP và đặt vào `data/raw/vietnam-stock-market-ohlc-price-data.zip`:

- Kaggle v2: https://www.kaggle.com/api/v1/datasets/download/vuthinh/vietnam-stock-market-ohlc-price-data?datasetVersionNumber=2
- Google Drive dự phòng cho ZIP giá: https://drive.google.com/drive/folders/1cQKXevgomRkSP_GCGt_QhMYojMR4dnr0

Danh mục Mendeley: https://data.mendeley.com/datasets/44dcrr4xj9/1
REST: https://huggingface.co/docs/dataset-viewer/en/rows
CSV đối chiếu: https://huggingface.co/datasets/kjhq/Vietnam-Stock-Symbols-and-Metadata/resolve/eb67067649b033e43e9ebd14ae3233a828fb2fb0/vietnam.csv

| Đường dẫn | Byte | SHA-256 |
|---|---:|---|
| `data/external/vietnam.csv` | 75712 | `b3358753b7411f381607e35060c2018dd1d39610950067accd7027ad4af319ad` |
| `data/raw/Company_list.csv` | 311992 | `0354a41cb6953b84a41da22504a953334cf43a886586960a52c269a1bbbd17dc` |
| `data/raw/hf_pages/page-0000.json` | 14563 | `655866dcaac3caeb5530224c9448d2cc3d56654b62286a3d8db65ec6d18330e6` |
| `data/raw/hf_pages/page-0100.json` | 14499 | `d557f160c21efd8d11b1206240924e7763357e7c67371b932772a9f3808f4a75` |
| `data/raw/hf_pages/page-0200.json` | 15064 | `e359fccff93d1e725a6976b51a1b384d58ab755a1a0f94a205d509eb5e0922b9` |
| `data/raw/hf_pages/page-0300.json` | 14609 | `baa50eaa024ac1792eb19d07d682794e1ebacf065cc0a11708c12ba7818f6639` |
| `data/raw/hf_pages/page-0400.json` | 14658 | `8f34608af4ed725b88dc8e854543244c3bdb193bf554b8f2f043e7a9e8d15df4` |
| `data/raw/hf_pages/page-0500.json` | 14831 | `0756315ab1dffc36be1624845e32ab87b591cb236cfd2eca053d8ff3f9893035` |
| `data/raw/hf_pages/page-0600.json` | 14775 | `76ea9c3327008572a1c74bd72a876cdac73a5a311f1732b9f34ed6750f7ce81d` |
| `data/raw/hf_pages/page-0700.json` | 14806 | `e179339b1bef8304b4682b96702238cf8bbb72a1163d464cfa670b598f4e9282` |
| `data/raw/hf_pages/page-0800.json` | 14987 | `d89a9c7288be6dc3a995cc55965ecb4530c45a180f0e66242d4e4e5b13d67c88` |
| `data/raw/hf_pages/page-0900.json` | 14588 | `953f22070b211e3f5abd38bdc976b70fd51b05391c497e2ace9f667b46cb53ec` |
| `data/raw/hf_pages/page-1000.json` | 14847 | `5037cb636486831c3ed13206b3287973d1a35b914ef259ca6dc42eba6b84e653` |
| `data/raw/hf_pages/page-1100.json` | 15029 | `48a8d6f040bb4c408f9efe4607308a522e076c0d0d281346cfdbb805ffd98e3d` |
| `data/raw/hf_pages/page-1200.json` | 14866 | `749323027b4ed9645a24ce4073e09067b1293503fcc423fa12cb518ba399c0b2` |
| `data/raw/hf_pages/page-1300.json` | 3583 | `b1f5f05b7e460612e0be17c09eaf4f31ad2f6a48cecb307c946356a3cf98da4c` |
| `data/raw/vietnam-stock-market-ohlc-price-data.zip` | 171506784 | `4113b462a7f9bdece45445fb5455933effd861fabca7d94e42fe1e97a64d3bd8` |
