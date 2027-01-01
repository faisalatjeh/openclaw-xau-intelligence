# OpenClaw BTC MT5

**v1.3.0 · BTCUSD Exness · Simulasi dan EA demo atau real**

Skill OpenClaw membandingkan tiga horizon breakout BTCUSD dan satu pemilih adaptif. Python membaca harga dan menyimulasikan transaksi secara lokal. File MQL5 terpisah menjalankan aturan referensi pada Strategy Tester, demo atau real sesuai berkas yang dipilih. Instalasi tidak mengaktifkan trading, mengirim order, atau meminta kata sandi.

## Windows dan Exness MT5 · 0,06 lot

Pada komputer Windows dengan modul Python MetaTrader5, pilih terminal yang sudah login. Jalankan hanya baris yang sesuai dengan akun aktif. Gunakan nama simbol dari Market Watch, termasuk akhiran jika ada.

```powershell
python lotcheck.py --expect demo --symbol BTCUSD
python lotcheck.py --expect real --symbol BTCUSD
```

Perintah membaca spesifikasi volume dan memperkirakan margin BUY serta SELL dalam mata uang akun. Akun yang tidak cocok menghentikan proses. Tidak ada pergantian akun atau pengiriman order. Margin bukan estimasi kerugian di SL. Hasil VOLUME_MARGIN_CHECK_ONLY tidak menjamin order akan diterima.

EA BtcAdaptiveDemo memakai UseFixed006=true sebagai default. Volume tepat 0,06 lot atau lewati entry bila volume, margin atau anggaran risiko tidak memenuhi syarat. UseFixed006=false mengembalikan perhitungan lot dari anggaran risiko. AllowDemo tetap false saat awal. EA tetap khusus demo dan Strategy Tester, terpisah dari dewan OpenClaw. Untuk eksekusi real ada EA terpisah di bagian akhir panduan. Pemeriksaan Python tetap hanya membaca akun. Simulasi Python tetap memakai satuan R.

## Mulai dari GitHub

Pada komputer OpenClaw dengan Git yang sudah masuk ke akun berakses repo ini, jalankan di PowerShell

```powershell
git clone https://github.com/faisalatjeh/openclaw-btc-mt5.git
cd openclaw-btc-mt5
python install.py --check
python install.py
python btc.py --sample --suite
```

Opsi --check menjalankan tes offline dan menampilkan ketersediaan dependensi. Periksa juga dua baris awal karena tes offline bisa lulus tanpa CLI atau MT5. Instalasi menjalankan tes lagi, memasang skill ke workspace aktif dan meminta informasi skill. Gunakan sesi baru setelah instalasi. Untuk riset di terminal Windows yang sudah login, sesuaikan simbol dan biaya. Contoh satu kali

```powershell
python btc.py --mt5 BTCUSD --bars 2400 --suite --slip 1 --fee 0
```

### Membaca laporan

--suite memakai satu sumber minimal 2.000 candle M5 tertutup untuk analisis pasar, perbandingan strategi, audit termasuk uji biaya bila data layak, evaluasi entry dan exit, dewan tujuh peran dan jurnal. Masukan CSV juga didukung. Lihat suite.paper_side dan suite.flags. Audit HOLD, entry WAIT, snapshot MT5 kedaluwarsa atau keberatan dewan menghasilkan WAIT. Uji alternatif exit bersifat informatif. Tanpa --reviews semua hasil tetap WAIT. Untuk menguji delegasi setelah instalasi, minta OpenClaw **“Gunakan openclaw-btc-mt5 untuk simulasi terpadu tujuh peran pada sampel offline. Tampilkan hasil suite dan lokasi dashboard.”**

Buka lokasi suite.dashboard dari JSON. Pada Windows dengan akun yang menjalankan Python, contoh untuk sampel

```powershell
Start-Process "$HOME\.openclaw-btc-mt5\dashboard-synthetic.html"
```

Dashboard berupa HTML lokal tanpa server. File dashboard-mt5.html, dashboard-historical_csv.html dan dashboard-synthetic.html masing-masing menyimpan hasil terakhir yang berhasil dibuat. Periksa waktu pembuatan dan sumber sebelum membaca. Jika proses gagal, file lama bisa masih ada. Muat ulang halaman setelah proses baru selesai. Jurnal berisi hingga sepuluh hasil terbaru pada tampilan, termasuk sumber lain. Riwayat lengkap tetap di SQLite. Perhatikan pertumbuhan berkas jika memakai jadwal rutin.

### Jadwal opsional

Dari folder sumber, pilih ID agen OpenClaw yang memiliki akses skill, Python dan MT5 pada komputer yang sama. Perintah pertama hanya menampilkan rancangan. Perintah kedua mendaftarkan satu pekerjaan setiap jam ke Gateway aktif.

```powershell
python deploy.py --agent main --symbol BTCUSD --council
python deploy.py --agent main --symbol BTCUSD --council --apply
openclaw automations list --all
```

Tanpa --council, agen utama hanya menjalankan analisis aturan. Dengan --council, enam sesi tambahan bisa memakai biaya model setiap jam. Gunakan --bars, --slip dan --fee untuk mengubah asumsi. Opsi --apply memerlukan CLI yang mendukung automations, memeriksa nama pekerjaan termasuk yang nonaktif dan menolak daftar yang belum lengkap. Jangan jalankan dua pendaftaran bersamaan. Jadwal memakai sesi terpisah tanpa pengiriman hasil otomatis. Hak akses sub-agen mengikuti konfigurasi host. Untuk menghentikan jadwal, gunakan `openclaw automations edit ID --disable` dengan ID dari daftar. Instalasi tidak membuat jadwal atau mengubah izin.

## Simulasi posisi berkelanjutan v1.1.0

Gunakan opsi --forward bersama --mt5 dan --suite. Contoh permintaan setelah memasang versi ini pada host MT5

> Gunakan openclaw-btc-mt5 untuk simulasi tujuh peran BTCUSD dengan --suite --forward dan 2400 candle MT5. Laporkan tindakan, posisi dan hasil bersih. Jangan kirim order.

Untuk meninjau rancangan jadwal per jam, jalankan perintah berikut. Tambahkan --apply hanya untuk mendaftarkan pekerjaan baru. Jika jadwal lama dengan nama yang sama sudah ada, skrip menolak duplikat. Jadwal lama tidak otomatis mendapat fitur ini.

```powershell
python deploy.py --agent main --symbol BTCUSD --council --forward
```

Untuk memperbarui posisi lama secara lokal tanpa mengusulkan entry baru, jalankan `python btc.py --mt5 BTCUSD --suite --forward` tanpa ulasan. Hanya data MT5 yang diterima. Tidak ada API pengiriman order. Database terpisah dari --watch dan EA.

- Enam PASS, keputusan chief searah sinyal, audit demo lolos dan pilihan entry tervalidasi diperlukan untuk membuat rencana. Rencana MARKET, LIMIT atau STOP mulai pada pembukaan M5 berikutnya setelah persetujuan, dengan level dan biaya dibekukan. Penundaan ini dapat menghasilkan fill berbeda dari pengujian historis.
- Satu rencana atau posisi per nama simbol pada profil pengguna lokal. Server dan akun berbeda dengan simbol sama berbagi buku simulasi. Gunakan profil sistem terpisah untuk eksperimen berbeda. Persetujuan berulang dalam satu candle tidak menggandakan rencana.
- Setiap pemanggilan memproses candle tertutup sejak rencana berlaku. Jika dijadwalkan per jam, posisi dan dashboard dapat tertinggal satu jam atau lebih. Spread memakai candle sebelumnya. SL diprioritaskan saat SL dan TP tersentuh bersama. Posisi dapat ditutup oleh SL, TP atau batas waktu. WAIT tidak membatalkan rencana lama. Batas rugi bersih harian −2R per simbol menghentikan rencana baru sampai hari UTC berikutnya. R dihitung dari jarak level rencana ke SL awal.
- Lihat forward.action untuk tindakan baru, forward.active untuk PENDING atau OPEN, forward.last untuk hasil terakhir dan forward.net_r untuk total posisi tertutup. suite.paper_side menunjukkan penilaian terbaru saja. Periksa waktu laporan. Pada riwayat hilang atau direvisi, pemrosesan posisi terkait dapat berhenti. Pulihkan data yang sama dan muat lebih banyak candle jika diperlukan.
- Buku dan riwayat disimpan di ~/.openclaw-btc-mt5/forward.sqlite. Tidak ada proses pemantauan di antara pemanggilan. Tanpa jadwal atau pemanggilan berikutnya posisi simulasi tidak diperbarui.

## Pasang skill

Gunakan OpenClaw CLI dengan dukungan `skills install` dan Python 3.9+. Periksa `openclaw skills install --help`. Cara cepat dari direktori berisi hasil ekstrak ZIP, jalankan `python ./openclaw-btc-mt5/install.py` untuk menguji, memasang dan mengecek status skill. Skrip tidak memasang modul MT5 atau mengaktifkan EA. Alternatif manual

```powershell
openclaw skills install ./openclaw-btc-mt5
openclaw skills info openclaw-btc-mt5
```

Jika sudah berada di dalam folder yang berisi SKILL.md, gunakan `openclaw skills install .`. Untuk GitHub, gunakan akun yang memiliki akses baca ke repositori privat ini.

```powershell
openclaw skills install git:faisalatjeh/openclaw-btc-mt5@main
```

Jika repo privat tidak dapat diambil langsung oleh CLI, gunakan Git yang sudah terautentikasi di komputer OpenClaw. Clone dahulu lalu gunakan perintah instalasi lokal di atas. Jangan taruh token di URL. Instal di host agent, di luar direktori tujuan skills. Baca peringatan keamanan CLI. Pada CLI lama, salin direktori berisi SKILL.md ke folder skills workspace agent dengan nama openclaw-btc-mt5 dan mulai sesi baru.

Buka sesi OpenClaw baru dan ketik **“Gunakan openclaw-btc-mt5 untuk uji offline. Laporkan sumber, empat profil dan hasil holdout.”** Agen perlu izin untuk menjalankan Python. Pada Windows pastikan `python --version` bekerja. Alternatif dari folder sumber

```powershell
python -m unittest -v
python btc.py --sample --research
```

Di macOS/Linux gunakan `python3`. Uji sampel harus mencetak SYNTHETIC, LOCAL_SIMULATION_ONLY dan empat profil dalam comparison.holdout. Angka sintetis tidak mengukur profitabilitas. OpenClaw menginterpretasikan laporan. Logika sinyal dapat direproduksi tanpa memanggil LLM. Peran tambahan bersifat opsional jika host mendukung sub-agen. Tidak ada pelatihan model, deployment otomatis atau perubahan kebijakan agen.

## Tujuh peran untuk keputusan simulasi

Contoh permintaan di OpenClaw **“Gunakan openclaw-btc-mt5 untuk tinjauan tujuh peran pada sampel offline. Tampilkan keberatan setiap agen dan keputusan chief.”**

Chief mengoordinasikan enam sesi terpisah bila OpenClaw mengizinkan delegasi. Setiap penilai menerima satu bagian bukti dari snapshot yang sama. Struktur, likuiditas berdasarkan pergerakan harga, tren dan volatilitas memakai M5 sampai H4. Risk menilai biaya dan uji historis adaptive. Execution menilai batas spread dan, untuk MT5, kondisi kontrak serta akun demo hedging. Semua peran memakai sumber harga yang sama sehingga pendapatnya bisa berkorelasi.

```powershell
python btc.py --sample --council
python btc.py --csv data.csv --council --reviews reviews.json
python btc.py --mt5 BTCUSD --bars 30000 --council
```

Python menyiapkan bukti dan memeriksa keputusan. Tanpa ulasan hasilnya RULES_ONLY dan WAIT. Untuk CSV, jalankan dahulu tanpa --reviews. Format ulasan berupa array JSON UTF-8 maksimal 32 KiB, satu objek per peran structure, liquidity, trend, volatility, risk dan execution. Contoh satu objek

```json
{"snapshot":"SALIN_council.snapshot","role":"trend","verdict":"UNCERTAIN","evidence":"M5 naik, H1 mendatar","critique":"Belum ada keselarasan arah"}
```

Gunakan PASS, UNCERTAIN atau VETO, dengan evidence dan critique masing-masing 1–500 karakter. Python memeriksa format dan kecocokan snapshot. Asal dan independensi ulasan tidak dapat dibuktikan dari JSON. Ulangi dengan sumber, candle dan biaya yang sama. Pada MT5 batas kuotasi diperiksa ulang. Jika validasi gagal, hentikan evaluasi dan abaikan ulasan lama.

Hanya enam PASS dengan seluruh pemeriksaan lolos yang dapat menghasilkan BUY atau SELL di council.chief.paper_side. Sampel selalu WAIT. Data CSV hanya menghasilkan penilaian historis. Diperlukan minimal 1.790 candle untuk uji adaptive tiga periode tanpa candle kandidat. Ambang biaya mengikuti audit. Statistik ini belum mengukur kinerja gabungan agen. Tidak ada pengiriman order atau perubahan EA.

## Audit data dan broker

Pilih satu perintah dari folder proyek. Ganti BTCUSD sesuai nama persis di Market Watch. Biaya berikut hanya contoh dalam USD per BTC. Slippage berlaku per pengisian, komisi untuk satu putaran. Keduanya asumsi pengguna, bukan pengukuran broker.

```powershell
python btc.py --sample --audit
python btc.py --csv data.csv --audit --slip 1 --fee 0
python btc.py --mt5 BTCUSD --bars 30000 --audit --slip 1 --fee 0
```

Audit melaporkan jumlah candle M5 hilang, spread nol, median dan persentil 95 spread positif. Batas spread terakhir dan kuotasi adalah 15% rata-rata rentang 24 candle. Periksa jeda sesi broker bila ada candle hilang. Riwayat terputus, spread nol atau kurang dari 1.789 candle membatalkan simulasi biaya. Data tidak valid, koneksi gagal atau kuotasi kedaluwarsa menghentikan perintah dengan STOP.

Untuk MT5, audit memeriksa akun demo hedging, mode transaksi simbol, kelengkapan riwayat, ukuran tick, kontrak dan volume, serta ruang stop scalping termasuk pembulatan. Tidak mencetak login. Laporan hanya berlaku saat data diambil. Audit tidak memastikan kecukupan margin, izin EA atau harga eksekusi.

Strategi adaptive diuji pada tiga periode berurutan dengan metode --walk-forward. Skenario stress menggandakan spread, slippage dan komisi sehingga jumlah transaksi bisa berubah. Ambang internal tiap skenario adalah minimal 30 transaksi total, R bersih positif dan minimal dua periode positif. Periksa juga drawdown. Hasil simulasi candle dapat berbeda dari EA yang memakai tick dan batas harian.

**HOLD** berarti ada catatan dalam flags. Sampel dan CSV selalu HOLD karena kondisi broker tidak diperiksa. **DEMO_REVIEW_ONLY** hanya berarti layak ditinjau untuk uji demo. Audit tidak memasang atau mengaktifkan EA dan tidak mengunci EA yang berjalan terpisah.

## Jurnal dan evaluasi strategi

Jalankan dari folder proyek. Pilih satu sumber dengan sedikitnya 600 candle M5 tertutup. Sesuaikan biaya contoh dengan data broker.

```powershell
python btc.py --sample --memory
python btc.py --csv data.csv --memory --fee 0 --slip 1
python btc.py --mt5 BTCUSD --bars 30000 --memory
```

Hasil disimpan di `~/.openclaw-btc-mt5/research.sqlite` pada komputer yang menjalankan Python. `python memory.py` membaca 10 laporan terbaru. Gunakan `python memory.py --run ID` dengan ID lengkap untuk melihat laporan dan lima kasus terakhir, termasuk entry, SL, TP dan hasil setiap metode exit. Input candle, label sumber, biaya, slippage dan versi yang sama memakai laporan lama (`cached`). Periode yang tumpang tindih tidak memberi bukti independen.

- Diagnosis memakai seluruh kasus selesai dengan exit tetap. Tiga kerugian atau lebih dengan profil, arah dan alasan keluar yang sama ditampilkan bersama jumlah kasus profil dan arah tersebut. Pola ini tidak menjelaskan penyebab. `DECLINE` berarti rata-rata 10 kasus terakhir negatif dan turun setidaknya 0,25R dari 10 kasus sebelumnya.
- Setelah pemanasan, sekitar 70% candle pertama dipakai untuk memilih satu alternatif dengan peningkatan R bersih terbesar. Syaratnya minimal 20 kasus per profil dan arah, hasil tetap negatif dan alternatif positif. Kasus yang belum selesai pada batas periode dikeluarkan.
- Sisa periode menguji usulan yang sudah dipilih. `REVIEW_ONLY` membutuhkan minimal 10 kasus sejenis, hasil bersih positif melampaui metode tetap, dan drawdown transaksi tertutup tidak lebih besar. Status lain menunjukkan tidak ada usulan, data kurang, atau usulan gagal.
- Periksa tanda `synthetic` (data buatan) dan `history_quality` (spread nol atau jeda candle). Pengujian berulang pada periode yang sama dapat membiaskan keputusan. Setiap simulasi berdiri sendiri. Modul ini tidak melatih model lintas simulasi, mengubah strategi atau mengirim order.

## Manajemen posisi

Contoh permintaan **“Gunakan openclaw-btc-mt5 untuk membandingkan tujuh cara keluar posisi pada data sintetis. Jelaskan hasil periode uji dibanding SL dan TP tetap.”**

```powershell
python btc.py --sample --management
python btc.py --csv data.csv --management --slip 1 --fee 0
python btc.py --mt5 BTCUSD --bars 30000 --management --slip 1 --fee 0
```

Gunakan minimal 600 candle M5 tertutup. Sesuaikan biaya dengan akun. Modul ini mengisolasi dampak cara keluar dengan memakai sinyal adaptif M5 dan entry pasar identik untuk tujuh metode. Ia tidak menjalankan --entry, chief, --watch atau EA. 1R adalah jarak harga entry simulasi ke stop awal.

| Metode | Aturan simulasi |
|---|---|
| fixed | SL, TP dan batas waktu asli |
| breakeven | Saat penutupan mencapai 0,8R, geser SL ke harga masuk ditambah kompensasi biaya sesuai arah |
| lock | Mulai 1,2R, kunci 0,4R di luar kompensasi biaya |
| trailing | Mulai 1R, ikuti penutupan dengan jarak terbesar antara 0,5R dan rata-rata rentang 14 candle. Stop hanya diperketat |
| partial | Ketika penutupan mencapai 1R, keluar 50% sekali pada pembukaan berikutnya |
| early | Keluar pada pembukaan berikutnya jika bid ditutup kembali melewati batas breakout atau berbalik menembus ekstrem tiga bar sebelumnya |
| combined | Gabungkan kelima penyesuaian. Keluar penuh lebih diprioritaskan daripada parsial |

Keputusan setelah candle tutup berlaku mulai bar berikutnya. SL dan TP yang sudah aktif diproses dulu saat gap. Stop bisa terisi lebih buruk dari target. Pada bar ambigu SL diutamakan. Spread memakai bar sebelumnya. Slippage masuk sudah termasuk harga entry. Slippage keluar dan komisi pulang-pergi dihitung sesuai bagian volume. Belum ada pembulatan lot, minimum komisi, swap atau biaya tetap per tiket.

Tunggu semua metode selesai sebelum mencari sinyal baru. Pasangan tanpa jalur lengkap karena gap, spread hilang atau batas periode dicatat pada excluded. Eksklusi tersebut dapat memengaruhi hasil. Hitung drawdown hanya pada transaksi tertutup. Setelah pemanasan, pemimpin dipilih menurut total R pada sekitar 70% data awal. Pada bagian akhir periksa keunggulan terhadap fixed tanpa memilih ulang. WAIT jika sampel di bawah 20/10 kasus training/holdout, hasil training tidak positif, keuntungan uji tidak positif atau tidak mengungguli fixed, drawdown memburuk, atau data bermasalah. PAPER_REVIEW_ONLY hanya untuk penelitian. Tidak ada izin order.

## Perbandingan entry BTCUSD

Contoh permintaan **“Bandingkan Market, Limit dan Stop pada 10.000 candle sintetis. Jelaskan alasan WAIT.”**

```powershell
python btc.py --sample --entry --bars 10000
python btc.py --csv data.csv --entry --slip 1 --fee 0
python btc.py --mt5 BTCUSD --bars 30000 --entry --slip 1 --fee 0
```

Butuh minimal 2.000 candle M5 selesai. Sesuaikan biaya dengan broker. Modul ini membandingkan tiga simulasi independen pada breakout adaptif yang lolos keselarasan M5, M15, H1 dan H4. Ini eksperimen terpisah dari --decision, watch dan EA. Tidak ada order broker.

Harga referensi adalah ask untuk BUY dan bid untuk SELL pada candle konfirmasi. D adalah jarak SL dinamis sesuai profil. TP memakai kelipatan D sesuai tabel profil. Semua level adalah perkiraan sebelum pembulatan broker.

| Jenis | Pemicu simulasi | Masa berlaku |
|---|---|---|
| Market | Pembukaan bar berikut, toleransi terkecil dari 0,10 D atau setengah rentang rata-rata | Hanya saat pembukaan |
| Limit | Retracement 0,35 D terhadap arah sinyal | 2, 4 atau 12 bar menurut profil scalp, intraday atau swing |
| Stop | Kelanjutan 0,25 D searah sinyal | Sama dengan Limit |

Zona pending berupa satu harga. Waktu start dan until dalam detik Unix UTC, batas akhir eksklusif. Batalkan sebelum fill bila spread terlalu besar atau pembukaan bid sudah bergerak berlawanan minimal 0,80 D dari bid acuan. Cek juga invalidasi pada penutupan bila pemicu belum tersentuh. Spread bar sebelumnya dipakai sebagai proksi. Gap melampaui toleransi Stop ditolak. Rasio imbalan terhadap risiko setelah biaya minimal 1,2. Limit diasumsikan terisi pada level tanpa slippage masuk. SL diprioritaskan pada bar ambigu. TP yang tersentuh di bar pemicu intrabar diabaikan karena urutan tick tidak diketahui.

Setelah pemanasan, pisahkan sekitar 70% untuk training dan 30% untuk holdout. Candle terakhir hanya untuk kandidat baru. Tunggu ketiga skenario selesai sebelum membandingkan peluang berikutnya. Jika salah satu tidak selesai atau data terputus saat simulasi, ketiganya dikeluarkan dan dihitung sebagai excluded_pairs. Ini bisa membiaskan hasil. Kedaluwarsa, pembatalan dan penolakan RR bernilai nol dalam rata-rata R per peluang. R di sini adalah D sebelum biaya. Pilih per profil berdasarkan rata-rata positif tertinggi dengan minimal 20 fill training. Tinjauan mensyaratkan minimal 10 fill holdout dan net R positif untuk kandidat yang sama. Jika syarat gagal, hasil WAIT. Ambang ini bersifat eksperimen. Periode holdout dipakai sebagai filter sehingga perlu pengujian independen tambahan. Angka di sini tidak mengukur profit akun.

## Tinjauan enam peran versi lama

Contoh permintaan di OpenClaw setelah instalasi **“Gunakan openclaw-btc-mt5 untuk tinjauan enam peran versi lama pada sampel offline. Laporkan keberatan setiap penilai dan keputusan akhir.”**

Agen utama (chief) mengoordinasikan lima penilai independen bila host mengizinkan delegasi. Technical menilai struktur, bull dan bear menguji argumen berlawanan, quant memeriksa hasil historis, risk memeriksa data dan biaya. Semua menilai kandidat yang sama. Peran ini tidak memerlukan lima penyedia model berbeda. Python sendiri hanya menghitung bukti dan menerapkan aturan keputusan. Untuk melihat paket bukti tanpa menjalankan agen gunakan

```powershell
python btc.py --sample --decision
python btc.py --csv data.csv --decision --slip 1 --fee 0
python btc.py --mt5 BTCUSD --bars 10000 --decision
```

Paket memerlukan 1.790 candle M5 untuk perhitungan quant tiga periode. Quant menguji profil adaptive tetap, bukan pemilih rolling, dan menyisihkan candle terakhir. Statistik tidak menguji filter multi-agent. Ambang sampel 30 transaksi, net R positif dan minimal dua dari tiga periode positif harus terpenuhi pada biaya normal dan ganda. Pemeriksaan risiko membandingkan spread ditambah biaya dengan jarak stop simulasi. Risiko akun dan margin belum diperiksa.

**Format ulasan.** Untuk memeriksa laporan yang sudah dikumpulkan, jalankan kembali perintah yang sama dengan tambahan `--reviews reviews.json`. Gunakan array JSON UTF-8 hingga 32 KiB, satu objek per peran technical, bull, bear, quant dan risk. Contoh satu entri ilustratif

```json
[{"snapshot":"GANTI_DENGAN_decision.packet.snapshot","role":"technical","verdict":"UNCERTAIN","evidence":"H1 belum searah M5","critique":"Breakout mungkin belum berlanjut"}]
```

Setiap penilai mengisi evidence dan critique masing-masing 1–500 karakter. Snapshot mengikat ringkasan data dan parameter biaya, tanpa mengautentikasi penilai. Gunakan CSV tetap untuk diskusi panjang. Identitas ganda, format salah atau snapshot berbeda menghasilkan STOP. Peran kurang, VETO, UNCERTAIN, data sintetis, kondisi pasar tak selaras atau kegagalan pemeriksaan menghasilkan WAIT. Keputusan paling tinggi adalah PAPER_REVIEW_ONLY. Tidak ada order atau perubahan EA. SUPPLIED_REVIEWS hanya menandakan JSON diberikan. RULES_ONLY berarti belum ada laporan. Untuk memperbarui instalasi lama, cadangkan perubahan lokal dan gunakan perintah instalasi dengan --force hanya bila siap mengganti salinan skill.

## Analisis kondisi BTCUSD

Ketik **“Gunakan openclaw-btc-mt5 untuk analisis pasar multi-timeframe dengan data sintetis.”** Untuk membaca data dari broker, minta snapshot MT5 dan sebutkan simbol yang terlihat pada Market Watch.

```powershell
python btc.py --sample --market
python btc.py --csv data.csv --market
python btc.py --mt5 BTCUSD --bars 2400 --market
```

Laporan ini berdiri sendiri. Jalankan terpisah dari --research, --walk-forward dan --watch. Tidak mengubah sinyal simulasi, EA, atau posisi. Untuk laporan lengkap gunakan sedikitnya 1.440 candle M5 berurutan. Agregasi mengikuti batas UTC sehingga bisa berbeda dari jam server broker. CSV dan sampel dinilai pada akhir data historis, MT5 pada waktu komputer. Setiap timeframe memakai 29 candle lengkap berurutan. Kekurangan data atau gap pada jendela yang diperlukan menghasilkan WAIT.

| Kolom | Makna |
|---|---|
| end_utc | Waktu penutupan candle terakhir dalam detik Unix |
| structure | Bandingkan ekstrem 10 candle terbaru dengan 10 sebelumnya. HH_HL berarti kedua ekstrem naik, LH_LL berarti keduanya turun |
| efficiency | Perubahan bersih bertanda dibagi jarak tempuh harga penutupan selama 20 interval |
| trend | BULLISH atau BEARISH jika struktur searah dengan efisiensi absolut minimal 0,30. Di bawah 0,20 diberi label SIDEWAYS, sisanya MIXED |
| atr14 | Rata-rata sederhana true range 14 candle dalam satuan harga |
| atr_ratio | ATR14 dibanding blok 14 sebelumnya. QUIET ≤ 0,7 dan EXPANDING ≥ 1,3. SHOCK jika rasio ≥ 2 atau true range terbaru melebihi tiga kali rata-rata 14 sebelumnya |
| event | BREAK_UP atau BREAK_DOWN jika penutupan melewati ekstrem 20 candle sebelumnya. FALSE_UP atau FALSE_DOWN jika harga sempat melewati batas dan ditutup kembali di dalam kanal pada candle yang sama. BOTH_REJECTED jika kedua sisi disapu dan harga kembali ke kanal |

**ALIGNED_FOR_REVIEW** mensyaratkan breakout M5, tren searah di keempat timeframe, tanpa penolakan searah breakout atau breakout berlawanan, tanpa SHOCK atau volatilitas tak terdefinisi, dan spread M5 positif maksimal 15% ATR14. **WAIT** menyertakan daftar alasan. Dua label ini mengukur keselarasan aturan eksperimen saja. Belum ada estimasi probabilitas atau bukti peningkatan performa. Bid dan spread candle historis tidak menjamin harga eksekusi.

## Validasi bergulir (walk-forward)

Di OpenClaw, minta **“Jalankan walk-forward BTCUSD 3 periode dengan data sintetis. Bandingkan biaya normal dan dua kali lipat.”** Alternatif dari terminal

```powershell
python btc.py --sample --walk-forward 3
python btc.py --csv data.csv --walk-forward 5 --slip 1 --fee 0
python btc.py --mt5 BTCUSD --bars 30000 --walk-forward 5 --slip 1 --fee 0
```

Sesuaikan biaya dan simbol. Pilih 2–10 periode uji dengan sedikitnya 289 + 300 × (jumlah periode + 2) candle. Setelah pemanasan, program memakai dua blok terdahulu untuk memilih satu profil berdasarkan kriteria training di bawah. Blok berikutnya hanya untuk menguji. Geser satu blok lalu ulangi. Bagian uji tidak tumpang tindih. Tiap blok uji dimulai tanpa posisi dan menutup posisi tersisa di akhir blok.

- **rolling** menjumlahkan hasil profil pilihan per periode. WAIT menghasilkan nol. Bandingkan dengan masing-masing profil tetap, termasuk adaptive yang memilih horizon per sinyal.
- **stress** mengulang blok uji dengan profil pilihan yang sama. Spread, slippage dan komisi dikali dua. Filter bisa mengubah jumlah transaksi. Biaya nol tetap nol. Khusus walk-forward, spread candle sebelumnya digunakan sebagai perkiraan spread sepanjang bar berikutnya, termasuk pada filter sinyal. Ini pendekatan kasar, bukan rekonstruksi tick.
- **worst_window_dd_r** adalah drawdown transaksi tertutup terbesar di satu blok, bukan drawdown seluruh periode. **REVIEW** menandai gap, spread hilang, kurang dari 30 transaksi rolling, net R tidak positif atau paling banyak separuh periode positif pada salah satu skenario. **RESEARCH_ONLY** berarti tidak ada peringatan tersebut. Ambang ini heuristik. Kedua status tidak mengizinkan trading.
- Jangan gunakan periode uji yang sama untuk menyetel parameter dan mengklaim validasi independen. Fitur ini hanya memengaruhi riset offline, tanpa perubahan pada EA.

## Data MT5 di Windows

Di komputer yang menjalankan terminal MT5 Exness desktop dan Python 64-bit, masuk melalui aplikasi broker dan tampilkan pasangan di Market Watch. Gunakan interpreter Python yang sama dengan skill. Jalankan dari folder sumber

```powershell
python -m pip install MetaTrader5
python btc.py --mt5 BTCUSD --research --bars 10000 --slip 1 --fee 0
python btc.py --mt5 BTCUSD --watch
```

Sesuaikan nama simbol persis, misalnya BTCUSDm jika itu yang tercantum. Modul Python memilih terminal lewat initialize() yang bisa membuka terminal terakhir. Gunakan satu terminal terpilih. Bila OpenClaw berada di host lain, analisis ekspor CSV lokal di host agen. Tidak perlu mengekspos MT5 ke internet.

`--watch` menjalankan simulasi lokal sampai Ctrl+C. Polling setiap satu detik dapat melewatkan sentuhan harga. Simulasi menyimpan posisi dan jurnal di `~/.openclaw-btc-mt5/paper.sqlite`, terpisah per server dan simbol. Satu posisi per aliran. Batas rugi harian simulasi -2R berdasarkan transaksi yang sudah ditutup, reset 00.00 UTC. Data usang, terminal putus atau akun berpindah server menghentikan proses. Periksa koneksi sebelum memulai ulang. QUOTE_GAP menandai kemungkinan jalur harga yang hilang selama jeda. Jangan gabungkan dua akun pada server yang sama untuk satu simulasi. Tidak ada dana yang dipindahkan.

### CSV

Format UTF-8 dengan pemisah koma, candle bid M5 sudah selesai, waktu buka Unix detik UTC berurutan, spread dalam USD per BTC. Minimal 289 candle dan 600 untuk riset. Contoh format satu baris

```csv
time,open,high,low,close,spread
1740787200,60000,60040,59980,60015,5
```

```powershell
python btc.py --csv data.csv --research --slip 1 --fee 0
```

Masukkan biaya nyata. Slippage dalam USD per BTC per eksekusi, komisi per BTC untuk masuk dan keluar digabung. Default 1 dan 0 hanyalah asumsi. Spread MT5 dalam poin dikalikan point. Ekspor CSV mentah MT5 mungkin perlu dikonversi ke skema ini.

## Aturan prototipe

Semua profil memakai candle M5 selesai. Nama profil mewakili jangka waktu pengamatan dan posisi.

| Profil | Kanal sebelumnya | Efisiensi minimum | SL × rentang rata-rata | Target R | Durasi maksimum |
|---|---:|---:|---:|---:|---:|
| Scalp | 12 | 0,48 | 1,3 | 1,4 | 30 menit |
| Intraday | 48 | 0,32 | 2 | 1,8 | 3 jam |
| Swing | 288 | 0,22 | 4 | 2,2 | 48 jam |

Harga penutupan harus melewati high atau low kanal sebelumnya. Efisiensi mengukur perpindahan bersih absolut dibagi total perubahan absolut. Mode adaptif memeriksa swing, intraday lalu scalp. Jika tak ada yang memenuhi syarat hasilnya WAIT. Tolak gap dalam 289 bar, spread nol atau di atas 15% rentang rata-rata 24 bar, serta candle lebih dari tiga kali rentang rata-rata. Jendela entry 60 detik setelah candle selesai dengan pergeseran maksimum setengah rentang rata-rata. Ini hipotesis awal dan perlu validasi.

### Membaca evaluasi

- Setelah pemanasan, 70% pertama untuk memilih kandidat, lalu 30% berikutnya untuk evaluasi terpisah. Setiap bagian mulai tanpa posisi. Kandidat memerlukan minimal 20 transaksi, hasil positif, kemudian diurutkan berdasarkan net R dikurangi drawdown R. Tidak otomatis digunakan oleh EA.
- Entry pada pembukaan bar selanjutnya, sisi BUY masuk ask dan keluar bid, SELL sebaliknya. Jika TP dan SL tersentuh pada bar sama, hitung SL dulu. Posisi yang tersisa ditutup pada akhir bagian. Spread per bar adalah pendekatan. Data yang berlubang dapat melewatkan exit.
- R dihitung terhadap jarak harga entry ke stop. Drawdown hanya dihitung dari transaksi tertutup. Replay tidak menerapkan batas harian watch atau EA. Belum menghitung swap, margin, requote, pengisian parsial dan perubahan spread dalam candle. Gunakan data tick broker untuk pengujian lanjutan.
- Uji pada beberapa periode berbeda dengan biaya yang sesuai. Simpan periode baru yang belum dipakai untuk penyetelan. Tidak ada jaminan hasil.

## EA untuk VPS Windows

**BtcAdaptiveReal.mq5 dapat membuka posisi uang sungguhan.** EA mandiri ini menjalankan aturan breakout M5 pada tick MT5. EA tidak menerima keputusan tujuh agen, audit Python atau hasil dashboard. Menjalankan OpenClaw dan MT5 di VPS yang sama tidak menghubungkan keduanya secara otomatis. Jangan aktifkan EA ini bila syarat Anda adalah persetujuan tujuh agen sebelum setiap order.

1. Di MT5 pilih File → Open Data Folder → MQL5 → Experts. Salin BtcAdaptiveCore.mqh bersama BtcAdaptiveDemo.mq5 dan BtcAdaptiveReal.mq5 ke folder yang sama. Kompilasi masing-masing .mq5 dengan F7 di MetaEditor. Hentikan jika kompilasi gagal. Uji BTCUSD M5 di Strategy Tester dengan Every tick based on real ticks sebelum mempertimbangkan penggunaan uang sungguhan.
2. Pilih satu EA pada satu chart BTCUSD Exness di terminal yang sesuai. Hanya akun hedging. Untuk demo, BtcAdaptiveDemo memakai AllowDemo=false saat awal. Untuk real, BtcAdaptiveReal memakai AllowReal=false, ExpectedLogin=0 dan ExpectedServer kosong. Tidak ada pergantian otomatis antar akun. Masukkan nomor akun dan nama server persis hanya di input lokal MT5. Jangan simpan identitas akun di GitHub.
3. Izin terminal dan EA harus tersedia agar transaksi berjalan. AllowDemo=true hanya berlaku pada demo. AllowReal=true dengan identitas yang cocok mengizinkan order uang sungguhan. Hindari mengaktifkan Algo Trading global tanpa memeriksa EA lain. Jangan menjalankan lebih dari satu instance untuk akun dan simbol yang sama. Periksa Experts, Journal, posisi, hasil fill serta SL dan TP aktual. Mematikan EA tidak menutup posisi terbuka. Exit waktu membutuhkan terminal aktif dan komentar posisi tetap utuh.

Kedua EA tidak menerapkan batas kerugian harian. Kerugian dapat terakumulasi. Batas enam deal masuk per hari server per simbol dan magic tetap berlaku. Satu posisi atau order aktif pada simbol memblokir entry baru. Real memakai 0,06 lot tetap. Demo memakai 0,06 secara default. Order dilewatkan bila estimasi risiko harga ke SL melampaui RiskPercent (default 0,10% ekuitas, parameter maksimal 0,25%), margin melampaui 20% margin bebas, atau volume tidak valid. Biaya, gap dan slippage dapat memperbesar rugi. Penghentian harian simulasi Python tetap terpisah. Tes Python tidak mengompilasi atau menjalankan MQL5.

## Referensi

- [Instalasi skill OpenClaw](https://docs.openclaw.ai/cli/skills)
- [API Python MetaTrader 5](https://www.mql5.com/en/docs/python_metatrader5)
- [Strategy Tester](https://www.metatrader5.com/en/terminal/help/algotrading/testing)
