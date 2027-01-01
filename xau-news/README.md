# XAU News · 0.7.0

## Panel enam analis

Panel hanya melakukan riset. Tidak ada hubungan dengan pengiriman order, kredensial akun, layanan model berbayar atau API key. Untuk memperbarui, hentikan proses sebelumnya, pindahkan folder skill lama ke luar direktori skills, jalankan `python install_news.py` dari paket xau-news baru, lalu mulai sesi OpenClaw baru. Eksportir NewsWire.mq5 versi 0.6 masih sesuai. Jurnal lama tetap berada di direktori pengguna.

Tanpa --local-model, monitor menjalankan aturan Python. Panel menampilkan bukti ekonomi, perkiraan, histori, alasan naik, alasan turun dan kesimpulan. Tidak ada panggilan model dalam mode ATURAN.

Untuk mode AI_LOKAL, gunakan Ollama lokal dengan model yang sudah tersedia dan mendukung keluaran JSON terstruktur. Atur OLLAMA_NO_CLOUD=1 pada proses server Ollama dan mulai ulang server. Periksa bahwa model memang lokal. Jangan gunakan alias penyedia jarak jauh. Ganti nama model dan lokasi kalender dalam contoh berikut.

```powershell
Set-Location "$HOME\.openclaw\skills\xau-news"
python monitor.py --file "C:\LOKASI_TERMINAL\MQL5\Files\XauNews.txt" --local-model "NAMA_MODEL_LOKAL" --watch
```

Bila news.py --watch sudah aktif, hilangkan --file beserta lokasinya. Tambahkan --offline untuk menghentikan permintaan web ke situs berita. Opsi ini tetap mengizinkan Ollama lokal saat --local-model dipilih. Lihat [panduan lokal Ollama](https://docs.ollama.com/faq) dan [keluaran terstruktur](https://docs.ollama.com/api/generate).

Buka `$HOME\.xau-news\monitor\monitor.html` lalu pilih **Bukti dan perbedaan pendapat** pada rilis yang diinginkan. Di JSON harian periksa upcoming atau released, lalu panel.verdict, panel.mode dan panel.status. bias adalah hasil modul berita dasar. chief.verdict adalah kesimpulan aturan sebelum tinjauan model. answers.chief adalah pendapat model yang masih perlu melewati validasi. Gunakan panel.verdict untuk kesimpulan akhir riset.

| Peran | Tugas |
|---|---|
| economic | Menelaah kejutan rilis, kebijakan dan perbedaan angka sumber |
| forecast | Menilai dasar prediksi serta data yang belum tersedia |
| historical | Menilai jumlah contoh dan kecenderungan masa lalu pada horizon terkait |
| bullish | Menguji bukti yang mendukung kenaikan emas |
| bearish | Menguji bukti yang mendukung penurunan emas |
| chief | Membaca lima penilaian dan merangkum bukti yang bertentangan |

AI_LOKAL memakai enam permintaan terpisah ke satu model di 127.0.0.1:11434. Lima analis pertama tidak melihat jawaban satu sama lain. Kesamaan jawaban bukan ukuran independensi. Panel memeriksa format respons dan rujukan kelompok data, bukan kebenaran setiap kalimat. Baca alasan model bersama angka asli. Tanggapan tidak dijalankan sebagai instruksi.

- Penilaian model dilakukan dari 60 menit sebelum hingga 15 menit setelah jadwal. Saat --watch aktif, satu kelompok inferensi diproses di latar agar pengumpulan data tetap berjalan. Bukti yang berubah atau pergantian fase memerlukan penilaian baru. Hasil yang cocok persis disimpan di SQLite. Percobaan gagal dapat diulang setelah 120 detik. Target batas waktu total 40 detik, dengan batas 20 detik per operasi HTTP. Kecepatan bergantung pada perangkat. Tanpa jawaban lengkap, keluaran mode AI adalah TUNGGU. Tidak ada pengalihan ke layanan cloud.
- Sebelum rilis, arah utama hanya dari hipotesis NFP yang lolos evaluasi atau perkiraan CPI eksperimental. PCE dan FOMC menunggu bukti. Setelah rilis, panel mengutamakan hasil angka aktual atau konteks kebijakan. Tanpa konfirmasi resmi, penilaian bisa berbasis MT5 saja. Periksa source_status. Bila sumber bertentangan, waktu tidak valid, tick kedaluwarsa atau beberapa kelompok rilis bersamaan, hasil ditahan.
- Histori memakai horizon lima menit sebelum reaksi tersedia, lalu horizon reaksi terakhir. Minimal 30 contoh sesuai metode di bawah. Histori atau harga saja tidak menghasilkan arah. Bukti berlawanan menghasilkan CAMPURAN. Arah tunggal hanya dipertahankan jika aturan, chief dan analis utama sesuai fase sepakat. Tidak ada pemungutan suara mayoritas. TUNGGU dan CAMPURAN dari aturan tidak dapat dinaikkan menjadi arah oleh model.
- Evaluasi mencatat arah pertama yang memenuhi syarat dengan awalan PANEL_ATURAN atau PANEL_AI_LOKAL. PRA_5M dan PASCA_60D memakai jendela v0.6. Jika penilaian belum selesai ketika jendela berakhir, tidak ada skor. Statistik menggabungkan model dalam mode yang sama. Bandingkan hanya peristiwa dan horizon yang sama. Hasil sesudah rilis tidak mengukur kemampuan peramalan sebelum rilis.

## Pemantauan berita dan laporan harian

Riset lokal untuk NFP, CPI, PCE, keputusan FOMC dan konferensi pers. Tidak ada transaksi, kunci API, langganan atau pengiriman pesan. Angka kalender tetap berasal dari MT5. Situs pemerintah digunakan untuk pemeriksaan terpisah. Perbandingan ini tidak mengubah angka yang sebelumnya tersimpan.

### Memulai di Windows

Untuk memperbarui, hentikan proses lama dan pindahkan folder skill lama ke luar direktori skills. Jurnal pada direktori pengguna tetap dipertahankan. Jalankan `python install_news.py` dari salinan folder xau-news di GitHub. Jalankan NewsWire.mq5 pada chart XAUUSD MT5 sesuai petunjuk instalasi di bawah. Eksportir v0.5 tidak perlu diubah.

Gunakan PowerShell dari folder instalasi. Ganti lokasi file dengan direktori data terminal aktif.

```powershell
Set-Location "$HOME\.openclaw\skills\xau-news"
python monitor.py --file "C:\LOKASI_TERMINAL\MQL5\Files\XauNews.txt" --watch
```

Perintah ini menjalankan pembaca kalender dan pemantau dalam satu proses. Jangan menjalankan news.py --watch kedua untuk profil yang sama. Jika pengawas news.py sudah berjalan, jalankan monitor.py --watch tanpa --file agar hanya membaca latest.json. Opsi --fed-context dan --inflation-context pada monitor.py memerlukan --file. Gunakan --offline untuk menonaktifkan akses web atau hapus --watch untuk satu siklus. Ctrl+C menghentikan proses. Tidak ada autostart atau layanan latar setelah keluar.

Buka dashboard dari PowerShell kedua.

```powershell
Start-Process "$HOME\.xau-news\monitor\monitor.html"
```

- Dashboard lokal memuat ulang tiap 15 detik. Selalu periksa waktu UTC di atas. File lama tetap terlihat jika proses berhenti. Kalender yang berumur lebih dari 45 detik tidak dipakai untuk peringatan baru.
- Laporan harian ~/.xau-news/monitor/YYYY-MM-DD.json diperbarui selama program berjalan. Hari berganti pada 00.00 UTC. upcoming memuat jadwal terdeteksi dalam jendela eksportir, released memuat peristiwa yang telah mencapai waktu jadwal, termasuk bila actual belum tersedia. alerts adalah catatan peringatan hari itu. monitor.sqlite3 menyimpan riwayat lokal lintas restart.
- Pemeriksaan kalender sekitar tiap lima detik. Jendela peringatan dimulai pada H-24 jam, H-60 menit, H-15 menit, H-5 menit dan waktu rilis, masing-masing selama 60 detik. Peringatan muncul sekali per simbol, waktu, kelompok dan tahap melalui terminal serta dashboard. Bunyi bergantung pada pengaturan terminal. JADWAL_RILIS bukan konfirmasi actual. Jendela yang terlewat tidak diputar ulang. Jika jadwal berpindah, waktu baru dianggap peristiwa berbeda.

### Sumber publik

Pemantau membaca [NFP BLS](https://www.bls.gov/news.release/empsit.nr0.htm), [CPI BLS](https://www.bls.gov/news.release/cpi.nr0.htm), [rilis BEA](https://www.bea.gov/news/current-releases) untuk PCE bulanan, serta dua pernyataan terakhir dari [kalender Fed](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm). Hanya alamat HTTPS resmi yang ditentukan program. Tidak ada data akun, harga atau berkas pengguna yang dikirim. Tanpa --offline, pemeriksaan umumnya setiap 30 menit per sumber dan setiap dua menit mulai dua menit sebelum hingga 30 menit setelah jadwal terkait. Jika proses sedang berjalan, pemantauan web dilakukan di utas terpisah. Halaman bisa terlambat, diblokir atau berubah format.

Cek official untuk kesehatan tiap sumber, waktu pemeriksaan, dokumen terakhir dan error. Jika error terisi, dokumen terakhir adalah salinan sebelumnya. Waktu known menunjukkan saat program mencatat hasil, bukan waktu pertama penerbit mengunggahnya. Pencocokan pada released memerlukan jenis dan tanggal yang sama, serta dokumen tercatat sesudah jadwal. changes menghitung perubahan data hasil ekstraksi yang teramati. BELUM_COCOK tidak berarti rilis dibatalkan. PERIKSA_ANGKA_DAN_SATUAN perlu diperiksa manual. NFP memakai ribuan pekerjaan, CPI dan PCE memakai persentase bulanan. Bila format tidak dikenali, pemantau tidak mengisi angka pengganti.

Untuk Fed, language membandingkan penanda frasa pada dua pernyataan resmi. Program tidak mengunduh transkrip tanya jawab atau dot plot baru secara otomatis. Gunakan konteks v0.5 untuk menganalisis keduanya. PCE memuat skenario dan penilaian setelah rilis, tanpa model prediksi angka PCE tersendiri.

### Evaluasi arah

PRA_5M hanya mencatat hipotesis NFP dan CPI yang telah tersedia menjelang batas lima menit. PASCA_60D mencatat penilaian arah pertama dalam 60 detik pertama sesudah jadwal, termasuk PCE dan FOMC bila ada arah yang valid. Keduanya disimpan terpisah dan tidak ditimpa. assessments mencatat hasil tiap peristiwa. all_time mengelompokkan jumlah pengamatan, searah, berlawanan dan datar per simbol, kelompok, fase dan horizon 60, 300, 900 detik. Tanpa arah atau harga yang memenuhi syarat, tidak ada skor. Sampel datar masuk penyebut. Acuan harga selalu dari sebelum rilis. PASCA_60D mengukur kecocokan reaksi dan dapat mencakup pergerakan yang sudah berlangsung saat penilaian dibuat. Ini bukan akurasi prarilis, simulasi entry atau hasil profit.

## FOMC, dot plot dan konferensi pers

Pengawas kalender mengenali fed-interest-rate-decision, fomc-statement, fomc-economic-projections dan fomc-press-conference. Tidak ada akses order, model cloud, kunci API atau unduhan otomatis. Gunakan profil OpenClaw dengan model lokal. Untuk memperbarui, hentikan pengawas, pindahkan folder skill lama ke luar direktori skills, jalankan `python install_news.py` dari paket baru dan mulai sesi OpenClaw baru. Pengguna v0.4 dapat memakai eksportir MT5 yang sama.

### Uji lokal tanpa MT5

```powershell
Set-Location "$HOME\.openclaw\skills\xau-news"
python fed.py --dots 20241218
python fed.py --file december2024.example --asof 1734548399
python fed.py --file december2024.example --asof 1734548400
python fed.py --file december2024.example --asof 1734562800
```

Contoh 18 Desember 2024 menggunakan cuplikan pendek dari pernyataan November dan Desember serta transkrip resmi Powell. known untuk pembukaan dan tanya jawab sengaja disimulasikan pada 22.00 dan 23.00 UTC untuk menguji visibilitas bertahap. Itu bukan waktu ucapan atau unggahan transkrip. Contoh tidak memuat perkiraan pasar. Perubahan batas atas sebesar −25 bp tidak menyatakan kejutan terhadap konsensus. Median proyeksi akhir 2025 berpindah dari 3,375% pada September ke 3,875% pada Desember. Dua fakta ini dapat terjadi bersamaan.

dots.tsv memuat distribusi tahun kalender dari Figure 2 pada 12 publikasi [Federal Reserve](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm) sepanjang 2024–2026. Format tautan sumber adalah https://www.federalreserve.gov/monetarypolicy/fomcprojtablYYYYMMDD.htm dengan tanggal meeting pada tiap baris. Contoh [September 2024](https://www.federalreserve.gov/monetarypolicy/fomcprojtabl20240918.htm) dan [Desember 2024](https://www.federalreserve.gov/monetarypolicy/fomcprojtabl20241218.htm). Program menghitung median berdasarkan jumlah peserta di setiap titik, bukan rata-rata level yang unik. Hanya tahun yang ada pada kedua publikasi dibandingkan. Kolom jangka panjang tidak dimasukkan. Perubahan jumlah peserta dapat memengaruhi median. Proyeksi peserta bukan keputusan yang mengikat atau peluang pasar.

### Menyiapkan rapat lain

Gunakan berita MT5 untuk waktu dan angka kalender. Siapkan berkas JSON tambahan untuk analisis teks dan proyeksi. Perintah berikut hanya membaca berkas lokal.

```powershell
python news.py --file "C:\Data\XauNews.txt" --fed-context "C:\Data\rapat.json" --watch
python fed.py --file "C:\Data\rapat.json"
python fed.py --file "C:\Data\rapat.json" --ticks "C:\Data\ticks.csv" --symbol XAUUSD
```

Contoh format saja, dengan tanggal, angka, titik dan teks rekaan. Hapus komponen yang belum tersedia. Jangan menggunakan contoh ini sebagai bukti pasar.

```json
{
  "release_utc": 1800000000,
  "press_utc": 1800001800,
  "expectation": {"known": 1799999700, "upper": 4.5},
  "decision": {"known": 1800000002, "upper": 4.5, "previous_upper": 4.75},
  "statement": {"known": 1800000005, "previous": "Prior text", "current": "Inflation remains elevated."},
  "dots": {
    "known": 1800000015,
    "previous": {"2028": [3.125, 3.375, 3.625]},
    "current": {"2028": [3.375, 3.625, 3.875]}
  },
  "opening": {"known": 1800001920, "chair_text": "We see a slower pace of cuts."},
  "qa": {"known": 1800002700, "chair_text": "Downside risks to employment have increased."}
}
```

- Waktu memakai detik Unix UTC. Isi known dengan waktu informasi benar-benar tersedia. Program mempercayai catatan waktu yang diberikan dan tidak dapat memverifikasi kapan Anda memperoleh teks. Untuk pemutaran ulang, --asof membatasi informasi yang boleh digunakan. Tanpa --asof, program memakai waktu komputer. Pengawas hanya memasangkan konteks bila waktu rilis atau konferensi cocok persis. Berkas historical_demo diabaikan oleh pengawas.
- Gunakan batas atas target dalam persen untuk previous_upper, upper dan perkiraan sebelum rilis. Jangan mencampur batas atas, midpoint dan suku bunga efektif. Satu poin persentase sama dengan 100 bp. Nilai MT5 dibandingkan terpisah. Jika angka aktual yang dikirim berbeda, periksa RATE_MISMATCH.
- Masukkan teks bahasa Inggris asli, pisahkan pertanyaan wartawan dari jawaban ketua, dan berikan pernyataan sebelumnya dari rapat terdekat. Penanda frasa hanya membantu tinjauan. Pencocokan sederhana dapat melewatkan parafrasa, negasi dan konteks. Model OpenClaw lokal menafsirkan dokumen saat diminta. Modul tidak mengunduh transkrip, mengenali suara atau menganggap semua pembicara sebagai Powell.
- Pada rapat dengan SEP, masukkan satu angka per peserta untuk tahun kalender yang sama atau gunakan "archive": true di dalam dots untuk tanggal arsip yang tersedia. Hanya perubahan median tahun setelah tahun rapat yang dihitung untuk ringkasan. Rapat tanpa proyeksi tidak mewarisi proyeksi rapat sebelumnya.
- Sumber arah adalah kejutan keputusan terhadap ekspektasi, penanda baru pada pernyataan, perubahan median dot plot dan komentar ketua. Pembukaan dan tanya jawab digabung menjadi satu sumber. Perbedaan arah menghasilkan CAMPURAN. Minimal dua sumber searah tanpa konflik menghasilkan hipotesis tekanan turun emas bila hawkish, atau tekanan naik bila dovish. Satu petunjuk saja menghasilkan TUNGGU. Ini aturan riset, bukan probabilitas yang terkalibrasi. Tidak ada pengujian profit.
- Pengukuran harga memakai format tick CSV v0.3. Masing-masing sesi memakai harga dasar sendiri. Pada menit 1, 5, dan 15, arah relatif terhadap harga sebelum sesi dapat searah, mereda ke netral, berbalik melewati harga dasar, atau berbalik lalu kembali. Hasil tidak mengukur ekstrem intramenit. Sampel yang hilang tidak diisi. --ticks tidak menghubungi broker.

## CPI AS dan hipotesis reaksi XAUUSD

Versi ini menambahkan CPI umum dan inti bulanan, dalam persen perubahan bulanan yang disesuaikan musiman. Tidak ada order, layanan data berbayar atau kunci API. Untuk memperbarui, hentikan proses lama, pindahkan folder skill lama ke luar direktori skills, jalankan `python install_news.py` dari paket baru, lalu ganti dan kompilasi ulang NewsWire.mq5 di MetaEditor. Ikuti petunjuk pemasangan Windows di bawah. Jurnal tidak perlu dihapus.

```powershell
Set-Location "$HOME\.openclaw\skills\xau-news"
python news.py --cpi-audit
python news.py --file "C:\LOKASI_TERMINAL\MQL5\Files\XauNews.txt" --watch
```

Jalankan sebelum H-6 menit. Pengawas mengambil observasi terakhir dalam menit sebelum batas H-5 menit. Tanpa snapshot itu, laporan sesudah batas menampilkan NO_PRE_RELEASE_SNAPSHOT. Jika data kurang, DATA_KURANG dan TUNGGU berarti tidak ada arah yang dapat dilaporkan. Periksa kode kalender dan skala asli di terminal. Nilai 0.3 berarti perubahan 0,3%, bukan 30%. Observasi lama dari terminal bisa sudah direvisi.

Model dasar memerlukan PPI bulanan dan pertumbuhan upah per jam paling lama 45 hari, serta tiga rilis CPI inti dalam 115 hari. Perkiraan CPI umum menggunakan regresi ridge dengan CPI inti sebelumnya, PPI dan upah. CPI inti menggunakan median tiga rilisnya. Bandingkan masing-masing dengan forecast kalender pada saat pencatatan. TEKANAN_TURUN hanya bila keduanya sekurangnya 0,10 poin persentase di atas forecast. TEKANAN_NAIK memerlukan kondisi sebaliknya. Selisih berlawanan arah berarti CAMPURAN. Ambang ini adalah hipotesis eksploratif. Sesudah rilis, first_seen menunjukkan actual pertama yang tertangkap dan galat bertanda actual dikurangi estimasi. Laporan bias memakai snapshot kalender terakhir sebelum rilis yang dapat berbeda dari H-5 menit. Periksa perubahan harga emas secara terpisah.

### Konteks tambahan opsional

Tambahkan `--inflation-context "C:\Data\konteks.json"` ke perintah pengawas jika data berikut tersedia. Isian berikut ilustrasi, bukan data pasar. Gunakan detik Unix UTC untuk semua waktu. release_utc harus sama persis dengan jadwal CPI.

```json
{
  "release_utc": 1800000000,
  "gas": {"known": 1799990000, "value": 2.4},
  "wti": {"known": 1799990000, "value": -1.1},
  "shelter": {"known": 1799000000, "value": 0.3},
  "fed": [
    {"meeting": 1800500000, "known": 1799900000, "cut_pct": 30},
    {"meeting": 1800500000, "known": 1799990000, "cut_pct": 40}
  ]
}
```

gas dan wti adalah perubahan persen rata-rata tiga pengamatan mingguan pertama bulan acuan terhadap tiga pengamatan pertama bulan sebelumnya. shelter adalah perubahan bulanan komponen tempat tinggal dari rilis CPI sebelumnya. known adalah waktu data tersedia. Data ini dimasukkan manual dan hanya memengaruhi pembanding expanded. Gunakan dua pengamatan peluang pemangkasan untuk rapat Fed yang sama dengan definisi yang sama. Pengamatan pertama maksimal tujuh hari, terakhir maksimal sehari. Perubahan dilaporkan dalam poin persentase dan tidak menentukan arah secara otomatis. Jika tidak tersedia, abaikan bidangnya. Jangan membuat angka pengganti. [CME FedWatch](https://www.cmegroup.com/markets/interest-rates/cme-fedwatch-tool) menjelaskan ekspektasi yang tersirat dari futures.

### Evaluasi kronologis

inflation.tsv menyimpan 44 periode Januari 2022–Agustus 2025. Tautan arsip BLS untuk CPI, PPI dan upah tersedia per baris. CPI diambil dari Table A. Untuk upah yang hanya dilaporkan sebagai perubahan sen, persentase diturunkan dari angka upah sekarang dan sebelumnya lalu dibulatkan satu desimal. energy.tsv menyimpan tiga pengamatan mingguan pertama untuk [bensin reguler AS](https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?f=W&n=PET&s=EMM_EPMR_PTE_NUS_DPG) dan [WTI](https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?f=W&n=PET&s=RWTC) dari EIA. Seri energi adalah arsip yang tersedia saat pengumpulan, tanpa rekaman versi awal per hari. Perbandingan expanded mengasumsikan observasi tersebut sudah tersedia dan dapat dipengaruhi revisi.

Pada setiap bulan, gunakan PPI dan upah terakhir yang sudah dirilis sebelum H-5 menit, dan nilai CPI inti serta shelter dari bulan sebelumnya. Latih ulang regresi hanya pada bulan terdahulu dengan standardisasi data latih dan penalti tetap 5. Model expanded menambah shelter serta, khusus CPI umum, bensin dan minyak. Bulan pertama untuk membentuk lag. Model live memakai arsip bawaan sampai Agustus 2025 dan tidak memperbarui koefisien dari jurnal secara otomatis.

Galat absolut rata-rata dalam poin persentase, makin kecil makin baik.

| Periode acuan | Target | N | Median 3 | Dasar | Diperluas |
|---|---|---:|---:|---:|---:|
| 2023–2024 | Umum | 24 | 0,2042 | 0,1542 | 0,1753 |
| 2023–2024 | Inti | 24 | 0,0833 | 0,0886 | 0,0877 |
| Jan–Agu 2025 | Umum | 8 | 0,1750 | 0,1608 | 0,0985 |
| Jan–Agu 2025 | Inti | 8 | 0,0875 | 0,0999 | 0,1004 |

Periode pertama dipakai untuk memilih pendekatan, periode kedua untuk pemeriksaan terpisah dengan pelatihan bergulir. Delapan observasi tidak cukup untuk memastikan keunggulan. Evaluasi ini tidak memiliki konsensus historis H-5 menit atau harga emas. Angka di tabel tidak mengukur kejutan terhadap pasar, akurasi arah emas atau profit transaksi.

## Arsip NFP dan reaksi XAUUSD

Setelah instalasi, jalankan dari folder skill. Dua perintah pertama memakai data bawaan tanpa jaringan. Dua perintah terakhir merupakan pilihan sumber harga terpisah.

```powershell
Set-Location "$HOME\.openclaw\skills\xau-news"
python history.py
python history.py --details
python history.py --ticks "C:\Data\ticks.csv" --symbol XAUUSD --details
python history.py --mt5 --symbol XAUUSD --details
```

- nfp.tsv berisi 36 perubahan bulanan total pekerjaan nonpertanian AS, disesuaikan musiman, dalam ribuan pekerjaan. Periode acuan Januari 2022 sampai Desember 2024 dirilis antara 4 Februari 2022 dan 10 Januari 2025. Angka berasal dari kolom 1st pada [tabel revisi CES](https://www.bls.gov/web/empsit/cesnaicsrev.htm), dicocokkan dengan [arsip rilis BLS](https://www.bls.gov/bls/news-release/empsit.htm). Tautan asli tersedia per baris. Waktu rilis terjadwal 08.30 New York dikonversi ke UTC dengan memperhitungkan DST. Ini bukan waktu tick pertama sesudah berita.
- previews.tsv berisi enam perkiraan dari artikel prarilis InvestingLive dan FXStreet dengan tautan masing-masing. Hanya tanggal publikasi sehari sebelumnya yang dipakai, tanpa mengasumsikan jam atau konsensus terakhir. Sumber berbeda dan sampel tidak acak. Tidak ada pengisian perkiraan untuk 30 baris lain. Data ini tidak dimasukkan ke jurnal live atau dijadikan input palsu untuk model lima indikator v0.2.
- previous_three memakai median tiga rilis awal sebelumnya. walk_forward membandingkannya dengan regresi linear AR(1) yang mempelajari perubahan bulanan dari rilis awal sebelumnya. Regresi dilatih ulang pada setiap langkah dengan minimal 12 bulan awal. Pada 24 rilis yang sama MAE model 93,915 ribu pekerjaan dan median 75,833 ribu. Model AR(1) belum mengungguli median. paired membandingkan enam perkiraan publik dengan median di enam periode yang sama. MAE masing-masing 74,833 dan 87,167 ribu. Angka lebih kecil berarti kesalahan absolut lebih kecil. Jangan membandingkan langsung skor dari kelompok berbeda.
- Format CSV tick berurutan adalah `symbol,time_msc,bid,ask`. Gunakan waktu Unix UTC milidetik, titik desimal dan simbol yang sama persis. --mt5 menggunakan paket MetaTrader5 di Windows dan membaca riwayat dari terminal yang dipilih otomatis. Periksa terminal aktif. Sesuaikan nama simbol. Tidak ada pemanggilan transaksi. Ketersediaan riwayat tergantung broker. Dokumentasi [copy_ticks_range](https://www.mql5.com/en/docs/python_metatrader5/mt5copyticksrange_py).
- Harga dasar memakai tick valid terakhir pada interval 30 detik sebelum jadwal, tanpa tick pada waktu rilis. Pengukuran memakai midpoint pertama pada 60, 300 dan 900 detik, dengan toleransi sampai 15 detik sesudahnya. Perubahan yang tidak melebihi spread terbesar kedua titik dianggap datar. Data hilang tidak diinterpolasi. coverage menyatakan kelengkapan. NO_PRICE_SOURCE berarti belum ada harga, bukan pergerakan nol.
- conditional_alignment_seconds menguji kecocokan arah terhadap hipotesis NFP setelah actual diketahui. Kejutan positif diasumsikan menekan emas dan kejutan negatif mendukung emas. Tidak ada penghitungan bila forecast hilang atau sama dengan actual. Angka n adalah jumlah sampel harga yang tersedia per horizon, aligned adalah jumlah yang searah, flat adalah bagian yang datar. Rilis bersamaan, misalnya pengangguran dan upah, dapat mengubah hasil. Ini bukan akurasi prediksi prarilis atau keuntungan transaksi.

Untuk memperbarui instalasi lama, ikuti petunjuk di bawah. Perubahan v0.3 hanya menambah alat historis dan tidak memerlukan perubahan skrip MT5 dari v0.2.

## Perkiraan NFP sebelum rilis

Versi ini menambah analisis ketenagakerjaan AS pada skill berita mandiri. Untuk memperbarui, hentikan pengawas, pindahkan folder skill xau-news lama ke luar direktori skills, jalankan install_news.py dari paket baru, lalu ganti dan kompilasi ulang NewsWire.mq5. Jurnal sebelumnya tetap di ~/.xau-news. Gunakan satu profil untuk satu sumber kalender dan satuan yang konsisten.

Jalankan pengawas lebih dari 24 jam sebelum jadwal NFP. Setiap laporan NFP memuat reading untuk kondisi saat ini, available untuk bukti dan snapshots untuk perkiraan yang sudah terkunci. Tanpa riwayat, laporan tetap menunjukkan arah perubahan indikator dibanding angka sebelumnya. Kenaikan initial claims dianggap pelemahan. ADP, JOLTS dan indeks employment ISM manufaktur serta nonmanufaktur memakai tanda sebaliknya. Angka yang saling berlawanan diberi label CAMPURAN. Sinyal konteks ini tidak meramalkan apakah NFP melampaui forecast.

- NewsWire membaca konteks 45 hari terakhir, diperbarui sekitar setiap 10 menit. Setiap observasi pertama disimpan pada waktu pengambilan, termasuk data historis yang mungkin sudah direvisi. Tidak ada rekonstruksi forecast lama. Umur maksimal initial claims 10 hari, JOLTS 45 hari dan indikator lain 35 hari. Kode kalender yang tidak cocok dianggap tidak tersedia. Periksa kode, unit dan tanggal laporan pada terminal.
- Horizon terpisah adalah 24 jam, 4 jam, 60 menit, 15 menit dan 5 menit. Hanya snapshot terakhir dalam 60 detik menjelang setiap batas yang diterima. Batas yang terlewat dibiarkan kosong. Skor memakai actual pertama yang tertangkap maksimal 120 detik setelah jadwal. Jika jam rilis bergeser, waktu berbeda diperlakukan sebagai peristiwa berbeda.
- Model tetangga terdekat memperkirakan selisih NFP terhadap forecast kalender pada horizon yang sama. Setiap contoh perlu sedikitnya tiga indikator bersama. Jarak memakai perbedaan tanda kekuatan, ditambah penalti satu untuk indikator yang hanya ada pada salah satu contoh, dibagi ukuran gabungan. Mulai 24 contoh sebanding, ambil median kesalahan kalender dari sembilan tetangga terdekat termasuk semua seri pada batas jarak. Tambahkan hasilnya pada forecast. Parameter eksploratif ini belum dioptimalkan atau divalidasi dengan data pasar.
- Setiap prediksi memakai hasil yang sudah diterima sebelum prediksi itu dibuat. EKSPERIMENTAL berarti estimasi angka masih ditahan dari interpretasi arah emas. HIPOTESIS_NFP hanya muncul bila ada sedikitnya 12 prediksi terdahulu yang sudah dinilai, rata-rata galat absolut model lebih kecil daripada kalender, serta estimasi berbeda dari forecast. Diperlukan minimal 36 rilis bulanan sebelumnya per horizon tanpa celah. Keunggulan historis ini tidak membuktikan arah emas.
- Periksa laporan dengan `python news.py --nfp-audit`. settled adalah jumlah rilis dengan actual tepat waktu, n jumlah prediksi yang bisa dinilai, model_mae dan calendar_mae memakai sampel serta unit kalender yang sama. direction_hits menghitung kesamaan tanda selisih terhadap forecast, tanpa nilai seri. gold_seconds membandingkan hipotesis emas yang disimpan sebelum rilis dengan reaksi 60, 300 dan 900 detik. Harga datar tetap masuk penyebut dan tidak dianggap benar. Jangan menjumlahkan lima horizon sebagai lima rilis independen.

Lihat [cakupan pekerjaan swasta ADP](https://adpemploymentreport.com/) dan [revisi estimasi BLS](https://www.bls.gov/web/empsit/cesfaq.htm). Perbedaan cakupan, periode referensi, perubahan metodologi dan ekspektasi yang sudah masuk forecast dapat mengurangi kegunaan indikator pendahulu.

Skill OpenClaw mandiri untuk menganalisis berita AS terhadap XAUUSD. Tidak mengimpor bot trading, tidak menulis inbox bot dan tidak mengirim order. Python 3.9+ hanya memakai pustaka standar. Model lokal OpenClaw memberi penjelasan saat diminta. Pengawas Python hanya mengumpulkan data dan menghitung statistik. Tidak ada layanan berlangganan, kunci API atau pengiriman pesan otomatis.

## Pemasangan Windows

Dari folder xau-news hasil ekstraksi GitHub, buka PowerShell. Salin hanya folder modul ini ke direktori skill standar. Perintah berhenti jika folder tujuan sudah ada.

```powershell
python .\install_news.py
```

Buka terminal MT5 dan pilih File > Open Data Folder. Salin NewsWire.mq5 ke MQL5/Scripts, buka di MetaEditor, kompilasi dan jalankan di chart XAUUSD reguler khusus. Gunakan chart berbeda dari skrip kalender lainnya. Skrip membaca kalender USD Amerika Serikat dengan jadwal pasti untuk 48 jam ke depan dan 30 menit terakhir. Skrip menulis XauNews.txt di MQL5/Files setiap sekitar 30 detik, atau sekitar 5 detik di dekat rilis. Jika kalender tidak mengembalikan entri, file sebelumnya dibiarkan kedaluwarsa. Periksa jam VPS dan perbedaan zona waktu broker, terutama sekitar pergantian DST.

Jalankan satu pengawas dari PowerShell. Ganti lokasi dengan direktori data terminal yang sebenarnya.

```powershell
$skill = "$HOME\.openclaw\skills\xau-news"
python "$skill\news.py" --file "C:\LOKASI_TERMINAL\MQL5\Files\XauNews.txt" --watch
```

Biarkan berjalan sebelum rilis, idealnya sejak 30 menit sebelumnya hingga 16 menit setelahnya. Ctrl+C menghentikan pengawas. Lepaskan NewsWire dari chart untuk menghentikan eksportir. Buka sesi OpenClaw baru dengan model lokal, lalu minta “Gunakan xau-news untuk berita terdekat. Jelaskan tiga skenario dan reaksi yang sudah teramati.” Tidak perlu menyalakan bot eksekusi.

## Cara membaca

- SKENARIO menampilkan hipotesis kondisional. Untuk indikator aktivitas, inflasi dan upah, angka lebih tinggi dari forecast dimodelkan sebagai tekanan turun emas lewat kemungkinan penguatan dolar atau yield. Untuk pengangguran dan klaim tanda dibalik. Ini asumsi eksploratif. Modul tidak mengamati dolar atau yield secara langsung. Besarnya kejutan, perubahan rezim dan risiko geopolitik dapat membalik reaksi.
- Satu waktu rilis dihitung sebagai satu kelompok. Hanya kode pada SIGNS yang diberi arah. Berita penting lain pada waktu yang sama menahan kesimpulan jika tidak dikenal. Angka diambil dari kalender MT5 dalam skala asli yang ditampilkan penyedia. Kode dan satuan harus diverifikasi di terminal. Tidak ada klaim bahwa forecast MT5 adalah konsensus institusional.
- Snapshot terakhir maksimal 90 detik sebelum jadwal mengunci forecast. Angka aktual pertama yang tertangkap dipertahankan, termasuk revisi yang tersedia saat itu. Jika program mulai terlambat, angka itu bisa sudah direvisi. Revisi payroll yang berlawanan menghasilkan CAMPURAN. Nilai sesuai forecast bersifat netral. Fed dan FOMC memerlukan interpretasi teks terpisah.
- Harga acuan adalah midpoint bid/ask maksimal 30 detik sebelum jadwal. Sampel diambil pada detik 60, 300 dan 900 dengan toleransi 15 detik setelah setiap batas. Perubahan yang tidak melebihi spread terbesar pada dua titik dianggap netral. Tidak ada interpolasi. Perhitungan dari jadwal, bukan detik pertama vendor menerbitkan angka. Harga bisa terpengaruh berita lain.
- Database lokal ~/.xau-news/news.sqlite3 memisahkan simbol, waktu dan kelompok. Gunakan satu sumber terminal per profil. latest.json menyimpan laporan terakhir. Riwayat membandingkan kelompok kode sama, pola forecast dibanding previous dan, setelah rilis, tekanan kejutan yang sama. Hanya hasil yang sudah diamati sebelum jadwal saat ini dihitung. Label setelah rilis tidak dicatat jika angka pertama datang pada atau sesudah horizon itu. Tidak ada unduhan histori atau pembelajaran dari data masa depan.
- historical_skew baru menunjukkan kecenderungan setelah 30 observasi sebanding dan batas bawah Wilson 95% untuk proporsi arah itu melampaui 50%. Ambang eksploratif ini bukan peluang prediksi. Sampel bulanan bisa memerlukan bertahun-tahun. Ketergantungan observasi dan seleksi kelompok dapat membuat hasil terlalu optimis. Tidak ada backtest keuntungan.

## Rujukan

[Elder, Miao dan Ramchander, 2012](https://www.sciencedirect.com/science/article/pii/S0378426611001968) meneliti futures logam pada 2002–2008. Temuan pasar futures tidak memvalidasi hipotesis untuk spot XAUUSD saat ini. [Riset komunikasi Federal Reserve](https://www.federalreserve.gov/econres/feds/the-feds-fine-tune-coarse-statements-and-predictive-pressers.htm) membedakan sinyal pernyataan dan konferensi pers. Dokumentasi [waktu server MT5](https://www.mql5.com/en/docs/calendar/calendarvaluehistory) dan [struktur data kalender](https://www.mql5.com/en/docs/constants/structures/mqlcalendar).
