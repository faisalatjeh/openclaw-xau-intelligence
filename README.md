# OpenClaw XAU Intelligence · 0.1.0

Eksperimen mandiri XAUUSD reguler. Python 3.9+ dengan pustaka standar. Tidak ada koneksi broker dalam xau.py. Tidak mengirim order. Angka bawaan dipilih untuk eksperimen dan belum dioptimalkan.

## Mulai di Windows

Ekstrak ZIP, buka PowerShell di dalam direktori berisi README ini.

```powershell
python -m unittest
python xau.py --example
python xau.py --example --ledger
```

Untuk memasang dari direktori ini gunakan CLI OpenClaw yang mendukung pemasangan folder lokal. Pastikan sumber berada di luar direktori skills tujuan.

```powershell
openclaw skills install . --as openclaw-xau-intelligence
openclaw skills info openclaw-xau-intelligence
```

Mulai sesi baru. Contoh permintaan **Gunakan openclaw-xau-intelligence untuk membandingkan empat simulasi pada sampel. Jelaskan strategi mana yang memburuk ketika biaya digandakan.**

## Data Exness

Di Windows dengan terminal MT5 aktif dan modul Python MetaTrader5 terpasang, gunakan simbol sesuai Market Watch. Pastikan hanya terminal yang dimaksud yang digunakan. Skrip meminta riwayat selesai mulai dari indeks 1 dan tidak menimpa berkas yang sudah ada. Simpan data di luar folder proyek.

```powershell
python export_mt5.py --symbol XAUUSD --count 10000 --out "$HOME/xau-m5.csv"
python xau.py --csv "$HOME/xau-m5.csv"
python xau.py --csv "$HOME/xau-m5.csv" --ledger
```

CSV UTF-8 dengan kolom time,open,high,low,close,spread. Waktu pembukaan UTC dalam detik Unix, harga bid M5, spread positif dalam USD per ons. Minimal 667 candle untuk perbandingan, 200 untuk jurnal. CSV tidak menyertakan metadata simbol sehingga harus diperiksa sendiri. Ekspor hanya menerima emas XAU/USD berkontrak 100 ons dan menolak XAUUSD247. MT5 mengembalikan spread dalam poin yang dikalikan ukuran poin.

## Logika yang diuji

- Empat mode dibagi kronologis 70% awal dan 30% akhir. Setiap periode dimulai tanpa posisi. Periode akhir diulang dengan spread, komisi dan slippage dua kali lipat. Tidak ada pelatihan atau pemilihan parameter otomatis. --ledger justru memakai seluruh periode untuk satu simulasi adaptif.
- Setiap keputusan memakai candle sebelumnya. Jeda apa pun mereset riwayat sinyal, termasuk jeda sesi dan data hilang. Periksa jeda sebelum menarik kesimpulan. Posisi lama diperiksa pada harga pembukaan setelah jeda. Durasi memakai waktu kalender.
- Efisiensi arah dihitung dari perubahan bersih dibagi total perubahan absolut selama 24 interval. Di atas 0,52 tersedia tiga slot, di atas 0,28 dua slot, sisanya satu slot untuk pembalikan setelah penolakan ekstrem. Lonjakan rentang atau spread tinggi memblokir entry. Penurunan slot tidak melikuidasi posisi lama.
- Ketiga horizon menggunakan M5. Jendela 9, 32 dan 120 candle dengan durasi maksimal 5, 30 dan 240 candle. Mode swing adalah pendekatan horizon panjang dalam sesi. Belum menggunakan H4 atau D1. Prioritas saat sinyal bersamaan adalah swing, intraday lalu scalp. Maksimal satu entry baru per candle dan satu per horizon. Tidak mengambil arah berlawanan saat sudah ada posisi.
- Entry pada pembukaan setelah sinyal, spread diaproksimasi dari bar sebelumnya. Bila SL dan TP tersentuh dalam satu candle tanpa gap pembukaan, SL didahulukan. Posisi tersisa ditutup pada akhir data. Model belum menghitung margin, swap, berita, likuiditas order, pembulatan tick broker atau drawdown mengambang.
- --cash 10000 adalah saldo virtual USD. --risk 0.0025 membatasi anggaran tiap entry hingga 0,25% saldo terealisasi. --cap 0.0075 membatasi cadangan risiko gabungan saat entry hingga 0,75%. Lot dibulatkan turun per 0,01 dengan asumsi 100 ons per lot. Gap dan biaya aktual dapat menyebabkan kerugian lebih besar. --slip 0.04 adalah USD per ons per sisi dan --fee 0 adalah USD per lot pulang pergi. Sesuaikan dengan akun sebelum evaluasi.

Hasil sintetis hanya untuk pemeriksaan perangkat lunak. Tinjauan AI di OpenClaw bersifat opsional dan tidak memengaruhi simulasi. Belum ada eksekusi demo atau real.
