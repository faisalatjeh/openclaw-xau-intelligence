# OpenClaw XAU Intelligence · 0.2.0

Eksperimen mandiri XAUUSD reguler. Python 3.9+. Analisis sesi memerlukan basis zona waktu IANA. Tidak ada koneksi broker dalam xau.py. Tidak mengirim order. Angka bawaan dipilih untuk eksperimen dan belum dioptimalkan.

## Analisis pasar enam timeframe

Dari folder sumber, pasang tzdata jika komputer belum memiliki data zona waktu IANA. Di Windows jalankan

```powershell
python -m pip install tzdata
python intelligence.py --example
```

Untuk terminal Windows Exness dengan modul MetaTrader5 dan simbol aktif, sesuaikan nama simbol persis. Mode ini membaca 100 candle tertutup per timeframe langsung dari MT5 dan tidak mengirim order.

```powershell
python intelligence.py --mt5 XAUUSD
```

Untuk data historis terpisah, gunakan `python intelligence.py --folder data --asof 1739577600`. Ganti angka dengan waktu evaluasi Unix UTC. Gunakan M1.csv, M5.csv, M15.csv, H1.csv, H4.csv dan D1.csv dengan format kolom yang dijelaskan di bawah. Setiap file harus sesuai timeframe aslinya. export_mt5.py hanya menulis M5. Sistem tidak menciptakan data M1 dari M5. Contoh sintetis kontinu dipakai untuk uji fungsi tanpa kalender libur.

- Setiap timeframe memakai maksimal 100 candle dengan waktu buka ditambah durasi nominal tidak melebihi waktu evaluasi. Minimal 32 candle. Timestamp D1 dianggap berdurasi 24 jam. Pergantian sesi dan hari pendek dapat membuat laporan tertunda. STALE berarti keterlambatan setidaknya satu periode. Tiga bar terakhir harus berurutan. Banyak jeda memicu CHECK_INTERVAL. Jeda lama ditandai CHECK_GAPS karena dapat berupa penutupan terjadwal atau data hilang. Periksa sebelum interpretasi.
- Dua puncak dan dua lembah terakhir yang telah dikonfirmasi masing-masing oleh dua candle di kiri dan kanan menentukan arah struktur sebelum candle evaluasi. Penutupan melintasi pivot searah diberi BOS, berlawanan CHOCH dan tanpa arah jelas BREAK. Persilangan berulang dapat muncul. Sweep berarti ekstrem melampaui rentang 20 bar lalu ditutup kembali di dalamnya. Ini perkiraan berdasarkan harga.
- Fair value gap (FVG) adalah ruang antara ekstrem candle pertama dan ketiga yang berurutan. Laporan menunjukkan sisa area terbaru tiap jenis setelah memperhitungkan sentuhan berikutnya. Demand atau supply memerlukan candle pertama berlawanan, badan impuls lebih dari 1,5 kali rata-rata rentang sepuluh bar sebelumnya dan FVG. Zona dihapus saat batas luarnya tersentuh.
- Rezim dihitung dari efisiensi arah 20 interval dan perbandingan rentang. SHOCK memprioritaskan lonjakan rentang. Sesi riset Senin–Jumat berdasarkan jam kota Tokyo 09–18, London dan New York 08–17. Jam memakai waktu lokal termasuk DST. Ini bukan kalender perdagangan broker atau filter berita.
- WAIT menandai hambatan seperti arah H1/H4/D1 tidak selaras, spread M1/M5 di atas 25% rata-rata rentang atau candle ambigu. RESEARCH_ONLY hanya menyatakan data layak dikaji. Analisis ini berdiri sendiri. Hasil replay xau.py belum menguji filter tersebut.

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
