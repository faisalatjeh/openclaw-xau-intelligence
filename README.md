# Intelligence Core · Paket Windows 1.0

**[Unduh ZIP lengkap](https://github.com/faisalatjeh/openclaw-xau-intelligence/archive/refs/heads/main.zip)** · **[Panduan instalasi](suite/README.md)**

Ekstrak seluruh ZIP, jalankan **Install.cmd** untuk memasang dashboard lokal, BTCUSD, XAUUSD dan XAU News. Kalender membutuhkan pemasangan NewsWire.mq5 di MT5. Paket ini hanya memulai pemantauan. Panduan di bawah untuk modul XAU terpisah.

---

# OpenClaw XAU Intelligence · 1.2.0

Eksperimen mandiri XAUUSD reguler. Python 3.9+. Analisis sesi memerlukan basis zona waktu IANA. Tidak ada koneksi broker dalam xau.py. Angka bawaan dipilih untuk eksperimen dan belum dioptimalkan.

## v1.2.0 · Eksekusi MT5 demo atau real dengan lot tetap 0,06

**Perintah --on real dapat mengirim order uang sungguhan berulang kali.** Pemasangan saja tidak memulai eksekusi. Hanya execute_mt5.py yang mengirim order. Pengawas orchestrator.py, dashboard dan forward.py tetap khusus simulasi. Tampilan Eksekusi OFF pada dashboard simulasi tidak menunjukkan status proses execute_mt5.py.

1. Pasang versi ini mengikuti bagian Windows di bawah. Siapkan kalender MT5, feed.py dengan kedua simbol yang terverifikasi dan Ollama lokal. Periksa waktu, akun Exness aktif, nama simbol dan izin transaksi otomatis untuk Python di MT5. Gunakan satu terminal yang dituju. Program tidak login ulang atau mengubah izin.
2. Tunggu hingga data makro satu jam tersedia. Jalankan dari PowerShell pada profil Windows terminal tersebut. Ganti NAMA_MODEL_LOKAL dengan model terpasang dan XAUUSD dengan nama persis di Market Watch. Uji demo terlebih dahulu. Versi ini baru diuji dengan broker tiruan.
3. Pilih **satu** perintah --on sesuai akun yang sudah login. Selama berjalan di depan, proses memeriksa ulang kondisi kira-kira setiap 10 detik. Tidak ada layanan otomatis setelah restart.

```powershell
$py = "$HOME\.openclaw-xau-intelligence\venv\Scripts\python.exe"
Set-Location "$HOME\.openclaw\skills\openclaw-xau-intelligence"
& $py .\execute_mt5.py --on demo --symbol XAUUSD --local-model "NAMA_MODEL_LOKAL"
```

Untuk akun real saja, setelah menyiapkan variabel dan folder yang sama pada terminal yang dituju, gunakan perintah berikut sebagai pengganti baris demo.

```powershell
& $py .\execute_mt5.py --on real --symbol XAUUSD --local-model "NAMA_MODEL_LOKAL"
```

### Berhenti dan pemeriksaan order

Dari PowerShell kedua jalankan perintah berikut. Tunggu proses lama keluar. Stop tidak membatalkan permintaan yang sudah terkirim atau menutup posisi. Periksa tab Trade dan History MT5 langsung. Jangan memakai --stop milik orchestrator.py untuk menghentikan transaksi.

```powershell
$py = "$HOME\.openclaw-xau-intelligence\venv\Scripts\python.exe"
Set-Location "$HOME\.openclaw\skills\openclaw-xau-intelligence"
& $py .\execute_mt5.py --stop
& $py .\execute_mt5.py --history
```

Jika terdapat UNRESOLVED, segera cocokkan posisi, deal, volume, SL dan TP di MT5. Periksa juga jika koneksi gagal atau proses berhenti saat pengiriman. Jika perlu, kelola posisi langsung di terminal. Setelah verifikasi manual dan proses berhenti dengan --stop, gunakan `& $py .\execute_mt5.py --acknowledge ID_PERCOBAAN` dengan ID dari --history. Perintah ini hanya menandai catatan sebagai diperiksa. Gunakan `& $py .\execute_mt5.py --resume` untuk melepas penghentian, lalu jalankan kembali perintah --on yang sesuai. Jangan menghapus execution.sqlite3. Untuk berganti akun, hentikan kolektor, arsipkan mt5-macro.json dan bangun kembali data akun baru.

### Batas dan risiko

- Hanya sinyal MARKET dengan dua putaran lengkap dari model lokal, tanpa posisi atau pending XAUUSD yang terdeteksi. Satu kesempatan tiap lima menit. Tidak mengubah LIMIT atau STOP menjadi MARKET. Berkas persetujuan manual tidak digunakan.
- Hanya FOK (seluruh 0,06 lot atau batal). Jika broker tidak mendukungnya, proses menahan order. Tidak menaikkan atau menurunkan lot. Anggaran 0,25% simulasi tidak berlaku. Tidak ada batas rugi harian. Estimasi kerugian yang melebihi ekuitas atau kebutuhan margin di atas 20% margin bebas memblokir order. Risiko aktual dapat lebih besar akibat gap, spread dan slippage.
- SL dan TP disertakan pada permintaan. Program memeriksa respons dan posisi sesudah pengiriman. Jika tidak dapat diverifikasi, proses berhenti tanpa mengirim ulang. Tidak ada trailing, penutupan otomatis karena waktu, partial close atau pengelolaan lanjutan oleh skrip ini. Periksa langsung di MT5.
- Jangan mengganti akun, membuka order paralel atau menjalankan salinan lain selama proses aktif. Pemeriksaan sebelum kirim dan eksekusi server bukan satu transaksi atomik. Batas waktu model dan syarat kuotasi dapat membuat peluang terlewat.

Referensi [pemeriksaan permintaan MT5](https://www.mql5.com/en/docs/python_metatrader5/mt5ordercheck_py) dan [pengiriman order](https://www.mql5.com/en/docs/python_metatrader5/mt5ordersend_py).

## v1.1.0 · Data MT5 dan model lokal

Tidak perlu kunci API atau langganan tambahan. Gunakan terminal Exness yang sudah login. Python dapat dijalankan langsung tanpa model OpenClaw berbayar. Biaya VPS dan koneksi yang sudah ada tetap berlaku. Bagian v1.1.0 ini membahas simulasi.

### Instalasi Windows

Gunakan Python x64 3.9+ yang didukung MetaTrader5 di Windows x64. Dari folder repositori tepercaya jalankan `python .\install.py`. Pemasang membuat lingkungan Python, menginstal MetaTrader5 dan tzdata dari indeks pip aktif, menjalankan tes, lalu menyalin berkas ke profil standar OpenClaw. Pindahkan instalasi lama ke luar folder skills sebelum memasang versi baru. Installer tidak menjalankan terminal, mengubah akun, memasang model, atau memulai proses latar.

Untuk analisis harga saja tanpa DXY, yield, kalender atau AI gunakan PowerShell berikut.

```powershell
$py = "$HOME\.openclaw-xau-intelligence\venv\Scripts\python.exe"
Set-Location "$HOME\.openclaw\skills\openclaw-xau-intelligence"
& $py .\intelligence.py --mt5 XAUUSD --decision
```

### Kalender dan data makro opsional

Salin XauCalendar.mq5 ke MQL5/Scripts di folder data terminal yang sama. Kompilasi di MetaEditor dan jalankan skrip pada chart. Skrip membaca kalender AS dengan kepentingan tinggi tiap lima menit dan menulis MQL5/Files/XauCalendar.json. Skrip menggunakan waktu server dikurangi selisih terhadap UTC saat pengambilan. Periksa jam VPS dan jadwal saat perubahan zona waktu. Label USD_HIGH berlaku untuk semua rilis terpilih. Rilis yang tidak tercatat di kalender tidak dapat terdeteksi.

Periksa Market Watch. Hanya jika tersedia tanpa biaya, gunakan nama persis indeks dolar AS dan yield Treasury 10 tahun dalam persen. Jangan memakai harga obligasi, futures, atau pasangan mata uang sebagai pengganti. Nama pada contoh adalah placeholder. Jika satu simbol tidak ada, hilangkan argumen terkait. Jika keduanya tidak ada cukup jalankan `& $py .\feed.py --watch`.

```powershell
& $py .\feed.py --dxy "NAMA_DXY" --us10y "NAMA_YIELD_10Y" --watch
```

Gunakan satu kolektor per profil. Data bid dibaca tiap 120 detik. Riwayat dua hari memakai waktu penerimaan. Untuk perubahan satu jam tunggu setidaknya satu jam. Untuk berganti akun atau pemetaan simbol, hentikan kolektor lalu arsipkan mt5-macro.json terlebih dahulu. Data kalender kedaluwarsa jika cakupan tersisa kurang dari 30 menit. Kuotasi lebih dari 15 menit tidak dipakai. Data hilang atau kedaluwarsa menahan persetujuan simulasi. Tidak ada pembelian data atau penggantian dengan angka sintetis.

### Penilai AI lokal opsional

Jalankan model yang sudah tersedia secara lokal melalui Ollama. Setel OLLAMA_NO_CLOUD=1 pada proses server Ollama, mulai ulang dan verifikasi mode lokal. Gunakan nama model lokal yang sudah terpasang. Jangan memakai alias model jarak jauh. Pengawas hanya menghubungi 127.0.0.1:11434, tanpa kunci, pengalihan HTTP atau penyedia cadangan. Konfigurasi OpenClaw di luar proyek tetap terpisah. Untuk menghindari biaya, gunakan Python langsung atau pastikan OpenClaw juga hanya memakai model lokal.

Di PowerShell kedua gunakan perintah berikut. Sesuaikan nama simbol dan jenis akun aktif. Argumen real hanya mengizinkan pembacaan. Hapus --local-model beserta nilainya untuk memakai inbox manual. Opsi --reviewer versi lama telah dihapus.

```powershell
$py = "$HOME\.openclaw-xau-intelligence\venv\Scripts\python.exe"
Set-Location "$HOME\.openclaw\skills\openclaw-xau-intelligence"
& $py .\orchestrator.py --mt5 XAUUSD --expect demo --macro "$HOME\.openclaw-xau-intelligence\mt5-macro.json" --local-model "NAMA_MODEL_LOKAL" --watch
```

Delapan peran menggunakan satu model lokal dengan prompt terpisah. Maksimal 16 inferensi per kandidat. Tahap kedua hanya berjalan setelah delapan PASS. Pengawas memeriksa ulang data dan akun. Keterbatasan RAM, CPU atau latensi dapat menggagalkan batas waktu satu menit. Jika gagal, kandidat tertahan. --stop hanya menghentikan pengawas. Hentikan kolektor dengan Ctrl+C dan lepaskan skrip kalender dari chart secara terpisah.

Referensi [kalender MT5](https://www.mql5.com/en/docs/calendar/calendarvaluehistory) dan [mode lokal Ollama](https://docs.ollama.com/faq).

Buka dashboard.html sesuai bagian simulasi. Perubahan kondisi terakhir membandingkan dua observasi valid berurutan pada sumber yang sama tanpa mengubah strategi. Tabel peran menggabungkan manual dan AI dalam 2.000 catatan pengawas terakhir. Setiap snapshot dan peran dihitung sekali per putaran dengan jawaban terakhir. Absen berarti peran tidak menjawab putaran yang memiliki sedikitnya satu jawaban tersimpan. Kegagalan seluruh putaran tidak masuk hitungan. Berubah berarti suara berbeda di antara dua putaran. Tidak ada penilaian akurasi individual karena kandidat yang ditolak tidak memiliki hasil pembanding. Statistik posisi tertutup memakai jendela yang sama. Gunakan forward.py untuk seluruh riwayat.

Untuk evaluasi forward gunakan `& $py .\forward.py`. Laporan menghitung posisi simulasi tertutup saja, jumlah menang, total, rata-rata dan drawdown hasil tertutup dalam R. Hasil digabung menurut jenis akun, simbol dan profil, termasuk beberapa login sejenis dan putaran manual. Daftar kosong berarti belum ada sampel. Laporan ini tidak mengukur laba akun atau membuktikan keunggulan AI.

## Simulasi otomatis v0.9.0

Dari direktori proyek di PowerShell, jalankan `python orchestrator.py --example` untuk sampel terpisah di `$HOME\.openclaw-xau-intelligence\example`. Sampel selalu HOLD. Untuk terminal aktif, siapkan dependensi di bawah dan berkas makro sesuai format proyek. Contoh berikut membaca akun demo.

```powershell
python orchestrator.py --mt5 XAUUSD --expect demo --macro .\macro.json --watch
```

Ganti demo dengan real hanya untuk membaca akun real yang sedang login. Sesuaikan simbol persis dengan Market Watch. Tanpa --watch hanya satu siklus. Proses berjalan di depan, memeriksa ulang tiap 10 detik setelah siklus selesai. Tidak ada layanan startup. Buka PowerShell kedua di direktori yang sama.

```powershell
Start-Process "$HOME\.openclaw-xau-intelligence\dashboard.html"
python orchestrator.py --status
python orchestrator.py --stop
python orchestrator.py --resume
```

Dashboard lokal memuat ulang setiap 10 detik. Cek updated_utc karena layar tetap menampilkan snapshot terakhir setelah proses keluar. Status menyatakan pemeriksaan kandidat terbaru. position menyatakan posisi simulasi terpisah. HOLD dapat muncul selama posisi masih dipantau. --stop menetapkan penghentian persisten, membatalkan rencana tertunda dan membekukan posisi simulasi yang sudah terisi. Tunggu proses keluar sebelum --resume, lalu ulangi perintah --watch. Ctrl+C hanya mengakhiri proses. Tidak ada perintah yang menutup posisi broker.

Setiap siklus menilai candle tertutup M1, M5, M15, H1, H4 dan D1. Pemilihan adaptif membandingkan scalp, intraday dan swing menurut aturan decision.py. Hanya pada menit kelipatan lima UTC tersedia kesempatan membuka satu rencana simulasi. Ada delapan penilai eksternal dan empat fungsi berbasis aturan untuk data pasar, keputusan dewan, pemeriksaan broker dan pengelolaan posisi. OpenClaw perlu menjalankan penilai secara terpisah sesuai SKILL.md. Mode manual ini tidak memanggil model otomatis. Dua putaran harus selesai pada menit yang sama. Jika terlalu lambat, hasil tetap HOLD.

Rencana baru mulai berlaku pada pembukaan menit berikutnya dengan durasi awal dipertahankan. Harga isi dihitung setelah candle itu tutup. Rencana diperiksa ulang sebelum pengisian. Pengelolaan combined memakai biaya 0,10 per ons dan melaporkan hasil dalam R. Estimasi lot broker mengikuti perhitungan risiko v0.8, terpisah dari hasil simulasi. Tidak ada klaim profitabilitas.

Jurnal SQLite menyimpan perubahan dan satu posisi untuk seluruh pengawas di profil Windows tersebut. Setelah restart hanya posisi lama yang diproses ulang dari M1 berurutan yang tersedia. Tidak ada pembukaan retrospektif. Jika riwayat kurang, ada celah termasuk jeda pasar, akun berganti saat ada posisi, atau koneksi gagal, proses keluar dengan HOLD. Periksa penyebab dan pulihkan data sebelum menjalankan ulang. Celah di luar jendela 100 bar memerlukan rekonsiliasi manual. Simpan berkas makro historis yang mencakup periode pemulihan. Hindari dua pengawas bersamaan meski pembaruan posisi dilindungi transaksi SQLite.

## Pemeriksaan broker di VPS Windows

broker.py hanya membaca akun aktif dan menghitung estimasi. Jalankan pada host yang memiliki Python, modul MetaTrader5 dan terminal Exness yang dimaksud. Gunakan nama simbol persis dari Market Watch. Pilih salah satu perintah sesuai jenis akun yang sudah login.

```powershell
python broker.py --symbol XAUUSD --expect demo
python broker.py --symbol XAUUSD --expect real
```

--expect hanya memeriksa jenis akun. Jika ada beberapa terminal, pastikan yang dimaksud terpilih sebelum pemeriksaan. Program tidak meminta identitas akun, mengubah izin atau mengirim order. Perintah dasar menampilkan spesifikasi, spread, waktu kuotasi UTC dan jumlah posisi serta order tertunda dalam kelompok XAUUSD. HOLD dengan inspection_only_no_macro berarti pemeriksaan dasar saja.

### Estimasi untuk usulan dewan

Ikuti alur dua putaran di bawah pada terminal yang sama. Gunakan perintah berikut sebagai pengganti intelligence.py --council --mt5. Setiap panggilan mengambil ulang data. Tambahkan --reviews kemudian --challenges sesuai tahap. Ulasan dari arsip tidak berlaku untuk terminal.

```powershell
python broker.py --symbol XAUUSD --expect demo --macro "$HOME/macro.json" --reviews first.json --challenges second.json
```

- Usulan harus lolos validasi makro dan kedua putaran dalam menit UTC yang sama. Keputusan akhir untuk pemeriksaan ini adalah status terluar. Usulan dewan sendiri belum memeriksa broker. Tanpa PASS lengkap atau bila ada posisi maupun pending XAUUSD pada akun, estimasi ditahan. Ini lebih ketat dari eksperimen portofolio tiga slot yang terpisah.
- --risk 0.0025 menetapkan anggaran simulasi maksimal 0,25% ekuitas, dapat diperkecil. --cost 0.10 adalah biaya normal pulang pergi dalam USD per ons di luar spread. --slip 0.05 menambahkan pergeseran merugikan per sisi dalam USD per ons, kecuali sisi masuk LIMIT. Ini asumsi uji, bukan pengukuran slippage aktual.
- Program menolak harga di luar kelipatan tick, spread lebih dari dua kali acuan, jarak stop tidak cukup atau rasio imbalan terhadap risiko setelah biaya di bawah 1,25. Volume dibulatkan turun ke langkah lot dan dilewatkan bila kurang dari minimum. Kerugian harga ke SL serta margin dihitung ulang untuk lot terpilih dalam mata uang akun. Margin perkiraan dibatasi 20% dari margin bebas. Harga yang melompat, swap atau biaya aktual dapat membuat kerugian lebih besar.
- Gangguan koneksi, akun berbeda, data hilang atau kuotasi lebih tua dari 10 detik menghentikan pemeriksaan. Perubahan harga, inventaris atau anggaran selama evaluasi dapat menghasilkan HOLD. Jalankan ulang dengan data dan penilaian baru. Tidak ada koneksi ulang otomatis, pengiriman transaksi atau penutupan posisi.
- PAPER_CHECK_ONLY berarti estimasi tersedia. Izin global terminal untuk mengirim transaksi, sesi pasar dan penerimaan server tidak diuji. Jangan mengaktifkan Algo Trading untuk pemeriksaan ini. Hanya ID kasus dan waktu pencatatan disimpan di ~/.openclaw-xau-intelligence/checks.sqlite3. Usulan yang sudah lolos pada jenis akun, simbol, menit dan profil pengguna lokal yang sama ditahan saat diulang. Dua akun sejenis yang berbagi folder ini dapat saling memblokir. Ini tidak mengunci terminal lain.

Rujukan teknis MT5 meliputi [detail simbol](https://www.mql5.com/en/docs/python_metatrader5/mt5symbolinfo_py), [posisi](https://www.mql5.com/en/docs/python_metatrader5/mt5positionsget_py), [order tertunda](https://www.mql5.com/en/docs/python_metatrader5/mt5ordersget_py), [estimasi laba/rugi](https://www.mql5.com/en/docs/python_metatrader5/mt5ordercalcprofit_py) dan [margin](https://www.mql5.com/en/docs/python_metatrader5/mt5ordercalcmargin_py).

## Jurnal dan evaluasi kinerja

Versi 0.7.0 menyimpan laporan secara lokal dan menguji usulan exit. Tidak ada pelatihan model atau perubahan parameter aktif. Pasang tzdata jika diperlukan. Jalankan dari folder sumber.

```powershell
python intelligence.py --example --decision --journal
python intelligence.py --example --example-macro --council --journal
python intelligence.py --example --example-macro --learn
python learning.py
python learning.py --id ID_LENGKAP --matched --limit 20
```

Ganti ID_LENGKAP dengan journal.id studi. Tanpa --matched, detail terbaru juga mencakup WAIT, BUSY, pembatalan dan hasil belum lengkap. Untuk evaluasi arsip gunakan --folder dan --asof beserta --macro jika diperlukan, seperti pada --manage. --learn otomatis menyimpan studi dan hanya bekerja pada arsip atau sampel. --journal menyimpan satu laporan --decision atau --council, termasuk hasil ulasan yang tersedia. Letakkan opsi itu pada pemanggilan terakhir dewan.

### Penyimpanan

SQLite di ~/.openclaw-xau-intelligence/journal.sqlite3 menyimpan hasil, bukti, waktu UTC dan ulasan lokal tanpa enkripsi aplikasi. Hindari memasukkan data pribadi dalam ulasan. Database tidak disertakan dalam Git. Perintah learning.py hanya membaca, dengan batas 1 sampai 500 catatan. Laporan identik memakai ID yang sama. Studi dengan periode yang tumpang tindih tidak boleh dijumlahkan. Berkas akan tumbuh seiring penggunaan.

### Interpretasi

- early dan later mengikuti pembagian kronologis --manage. Setiap pemeriksaan M5 disimpan. MATCHED menandai kasus yang selesai untuk kedelapan metode. BUSY berarti usulan terlewat saat membandingkan kasus lain. Tidak ada keuntungan atau kerugian yang diasumsikan untuk kasus tidak lengkap.
- sessions_r memakai sesi pada waktu keputusan dan R bersih exit fixed. Sesi tumpang tindih membentuk satu kelompok. OFF berarti di luar jam riset. repeated_losses menandai minimal tiga hasil negatif dengan profil, arah, sesi dan alasan keluar sama. Pola ini hanya petunjuk untuk penelitian. DECLINE berarti rata-rata 10 kasus terakhir negatif dan turun minimal 0,25R dari 10 kasus sebelumnya dalam periode yang sama.
- reviewers mencocokkan laporan dewan lengkap pertama pada sumber dan bukti analisis yang sama persis dengan keputusan historis M5. Untuk memperoleh kecocokan gunakan --folder --asof pada waktu keputusan yang sama persis dengan arsip, biaya serta kalender identik. Simpan penilaian sebelum membuka hasil masa depan. Laporan terminal MT5 tidak dicocokkan otomatis dengan arsip CSV. Latihan historis bisa dipengaruhi pengetahuan penilai tentang hasil berikutnya.
- agreement mengukur kesesuaian suara dengan tanda hasil fixed pada kasus simulasi yang cocok. Dua PASS selaras dengan hasil positif. VETO selaras dengan hasil negatif. UNCERTAIN dan hasil nol dikeluarkan. Tanpa sampel nilainya null. Angka ini mencakup uji hipotetis atas kandidat ditolak (hypothetical) dan kandidat disetujui untuk simulasi (approved). Ini bukan akurasi prediksi harga, bukti kemampuan agen atau hasil broker.
- retest hanya memilih metode dari sedikitnya 30 pasangan awal. Total R harus positif dan melampaui fixed tanpa memperburuk drawdown tertutup. Metode itu harus kembali memenuhi kriteria pada minimal 15 pasangan berikutnya. NO_CANDIDATE berarti tidak ada pilihan awal. HOLD menandai sampel sintetis atau hambatan kualitas saat ada kandidat, REJECT berarti gagal uji dan REVIEW_ONLY berarti perlu penelitian lebih lanjut. Pemilihan di antara beberapa metode bisa menghasilkan kecocokan kebetulan. Tidak ada promosi otomatis.

## Dewan AI sembilan peran

Contoh permintaan setelah instalasi **“Gunakan openclaw-xau-intelligence untuk latihan dewan dua putaran pada sampel. Tampilkan keberatan tiap peran dan keputusan akhir.”** Tinjauan lengkap dapat menggunakan hingga 16 panggilan penilai ditambah koordinator. Ketersediaan delegasi, izin, biaya dan waktu bergantung pada host OpenClaw. Python hanya menghitung bukti dan memvalidasi jawaban. Tanpa agen, mode RULES_ONLY berakhir WAIT.

```powershell
python intelligence.py --example --example-macro --council
python intelligence.py --example --example-macro --council --reviews first.json
python intelligence.py --example --example-macro --council --reviews first.json --challenges second.json
```

Gunakan --folder dan --asof sebagai pengganti --example untuk arsip atau --mt5 dengan nama simbol untuk terminal. Ganti --example-macro dengan --macro diikuti berkas aktual. Dewan memerlukan data fundamental yang masih berlaku. Sampel sintetis selalu WAIT. Untuk menguji seluruh alur tanpa batas waktu sesi, gunakan arsip. MT5 memakai cutoff awal menit UTC saat pengambilan. Ulasan harus selesai dalam menit yang sama. Jika waktu atau data berubah, mulai ulang penilaian atau gunakan arsip dan laporkan hasil sebagai historis.

### Putaran independen dan kritik

Gunakan array JSON UTF-8 tanpa BOM hingga 32 KiB per berkas. Delapan peran wajib adalah scalp, intraday, swing, fundamental, bull, bear, risk dan execution. Chief adalah koordinator. Isi round_id pertama dengan council.snapshot. Contoh satu elemen awal

```json
{"role":"bull","round_id":"ID_SNAPSHOT","vote":"UNCERTAIN","evidence":"Penutupan M5 belum melewati penghalang terdekat."}
```

Gunakan PASS untuk mendukung peninjauan simulasi, UNCERTAIN untuk bukti kurang atau VETO untuk keberatan material. Masing-masing bukti wajib berisi 1–600 karakter. Pasangan kritik timbal balik adalah scalp dengan swing, intraday dengan fundamental, bull dengan bear, risk dengan execution. Setelah hasil pertama lengkap, gunakan council.challenge_id sebagai round_id kedua. Contoh satu elemen kritik

```json
{"role":"bear","peer":"bull","round_id":"ID_KRITIK","vote":"VETO","evidence":"Argumen kenaikan belum memperhitungkan penolakan harga di H1."}
```

Perubahan input, biaya, atau bukti awal mengubah ID yang relevan. ID mengikat versi data tetapi tidak membuktikan siapa yang menulis jawaban atau independensi model. Format salah atau ID tidak cocok menghentikan perintah. Perlakukan kesalahan sebagai WAIT.

### Membaca hasil

Utamakan council.chief, bukan decision.side atau proposed yang hanya merupakan kandidat aturan. Satu VETO, UNCERTAIN atau jawaban hilang pada salah satu putaran menahan hasil. Bahkan 16 PASS tidak menghapus hambatan teknikal, berita, ketidakcocokan arah atau level yang gagal validasi. Jika lolos, PAPER_REVIEW_ONLY menyertakan arah, profil, jenis, price, sl, tp, net_rr, expires dan aturan pembatalan. Pemeriksaan ulang diperlukan saat data atau kondisi berubah. Tidak ada pemantauan otomatis. Akun, margin, ukuran lot dan eksposur riil tidak dievaluasi. Backtest --compare dan --manage tidak mengukur performa dewan.

## Filter fundamental dan berita

Modul ini bersifat opsional. Tanpa --macro atau --example-macro laporan bertanda OFF dan hanya memakai analisis teknis. Tidak ada unduhan kalender, kuotasi DXY atau yield otomatis. Untuk uji tanpa akun gunakan contoh buatan berikut.

```powershell
python intelligence.py --example --decision --example-macro
python intelligence.py --example --compare --example-macro
python intelligence.py --example --manage --example-macro
```

Untuk harga dari terminal atau arsip, berikan berkas JSON lokal dari sumber tepercaya. Ganti waktu evaluasi sesuai arsip. Bandingkan dengan perintah identik tanpa --macro untuk mengukur dampak filter.

```powershell
python intelligence.py --mt5 XAUUSD --decision --macro "$HOME/macro.json"
python intelligence.py --folder "$HOME/xau-review" --asof 1739577600 --compare --macro "$HOME/macro.json"
```

### Format input

Contoh minimal berikut fiktif dan hanya menggambarkan satu titik evaluasi. Seluruh waktu adalah detik Unix UTC. Gunakan kalender dan kuotasi yang betul-betul tersedia saat itu.

```json
{
  "calendar": [
    {"known":1739491200,"until":1739664000,"events":[
      {"type":"CPI","at":1739578200}
    ]}
  ],
  "dxy": [
    {"observed":1739574000,"known":1739574000,"value":100.0},
    {"observed":1739577600,"known":1739577600,"value":100.12}
  ],
  "us10y": [
    {"observed":1739574000,"known":1739574000,"value":4.20},
    {"observed":1739577600,"known":1739577600,"value":4.23}
  ]
}
```

- known adalah saat data tersedia bagi sistem. Urutkan naik secara ketat per seri. observed adalah saat kuotasi diukur dan tidak boleh mundur atau melampaui known. Koreksi nilai terakhir memakai observed yang sama dengan known lebih baru. Riwayat pada titik evaluasi sebelumnya tidak ditulis ulang.
- Setiap publikasi calendar menggantikan daftar lengkap. until adalah batas cakupan yang benar-benar diperiksa. Sertakan juga berita dari satu jam sebelumnya agar pemeriksaan pascarilis tetap berlaku. Daftar kosong menyatakan periode sudah diperiksa dan tidak ada peristiwa. Modul tidak bisa memverifikasi kelengkapan sumber. Kode yang diterima ialah CPI, NFP, PCE, FOMC, FOMC_PRESS dan USD_HIGH. Catat konferensi pers terpisah.
- dxy adalah level indeks dolar. us10y adalah yield nominal Treasury AS 10 tahun dalam persen, misalnya 4.20. Gunakan riwayat intraday. Nilai harian tidak memadai. Periksa nilai terbaru dan nilai yang sudah diketahui satu jam sebelumnya. Umur maksimal masing-masing 15 menit. Jika tidak ada data atau cakupan kalender kurang dari 30 menit ke depan, entry tertahan.
- Ambang uji per jam berupa kenaikan DXY minimal 0,10% dan yield minimal 2 basis poin untuk menolak BUY. Penurunan keduanya dengan besaran tersebut menolak SELL. Pergerakan lain netral. Ini hipotesis penyaring. Tidak ada sinyal yang dibuka oleh data makro sendiri.
- Tolak entry dari 30 menit sebelum hingga tepat sebelum 15 menit sesudah rilis. Dari menit ke-15 hingga sebelum menit ke-60, periksa ulang M1 dan M5. Tahan jika ada SHOCK, rasio rentang di atas 1,3, rasio spread di atas 0,20 atau frame tidak siap. Ini mengukur kondisi harga di sekitar jadwal, tanpa menyimpulkan berita menyebabkan volatilitas. Tidak membaca angka aktual ataupun konsensus rilis.
- Pending diperiksa tiap M1 untuk perubahan bias, ketersediaan dan jendela berita. Pemeriksaan teknis ulang mengikuti batas lima menit. Posisi yang sudah terisi tetap mengikuti metode exit. Lihat macro_missing_checks di --compare serta macro_blocks dan flags di --manage. Hasil dengan data tidak lengkap jangan dipakai untuk memilih strategi. Filter hanya berlaku pada intelligence.py.

Rujukan jadwal untuk pemeriksaan manual meliputi [BLS CPI](https://www.bls.gov/schedule/news_release/cpi.htm), [BLS Employment Situation](https://www.bls.gov/schedule/news_release/empsit.htm), [BEA Personal Income and Outlays](https://www.bea.gov/data/personal-consumption-expenditures-price-index) dan [Federal Reserve FOMC](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm). Gunakan jam rilis terverifikasi dan konversi zona waktu sesuai tanggal. Kalender yang diperbarui hari ini tidak membuktikan jadwal historis pada saat keputusan.

## Manajemen posisi v0.4.0

Gunakan sumber enam timeframe seperti pada --compare. Perintah --manage hanya menerima sampel atau arsip historis. Contoh waktu perlu diganti dengan cutoff dari eksportir. Siapkan tzdata seperti di bagian analisis pasar.

```powershell
python intelligence.py --example --manage
python intelligence.py --folder "$HOME/xau-review" --asof 1739577600 --manage --cost 0.10
```

### Perbandingan exit berpasangan

Lihat early.exits_r dan later.exits_r. Satu rencana adaptif dipakai untuk delapan metode. R adalah jarak antara harga isi dan SL awal. Penutupan dihitung setelah biaya. Keputusan memakai data yang sudah tutup dan harga pembukaan berikutnya. Jika harga membuka melewati level proteksi, level lama diproses dahulu.

| Metode | Aturan eksperimen |
|---|---|
| fixed | SL dan TP awal serta batas waktu profil |
| breakeven | Setelah +0,8R, geser SL ke harga isi ditambah penutup biaya sesuai arah |
| lock | Setelah +1,25R, coba lindungi +0,5R bersih |
| partial | Setelah +1R, tutup setengah sekali pada pembukaan yang masih untung bersih |
| structure | Setelah +0,5R, ikuti pivot terkonfirmasi dengan jarak satu spread |
| target | Setelah +1R dan BOS searah, perpanjang TP satu kali sejauh 0,5R |
| reversal | Keluar pada pembukaan jika BOS atau CHoCH berlawanan |
| combined | Kombinasikan aturan dan pertahankan SL paling ketat yang valid |

SL tidak boleh dilonggarkan. Sinyal struktur dinilai pada pemeriksaan lima menit ketika timeframe pemicu baru saja tutup. Pemicu M1 hanya diperiksa pada batas lima menit. partials dan extensions menghitung transaksi dengan perubahan tersebut. closed_dd adalah drawdown dari hasil transaksi yang sudah ditutup penuh.

Sistem menunggu semua varian selesai sebelum mengambil kasus berikutnya. Periksa matched serta excluded. Jeda M1 dan akhir periode dapat mengeluarkan kasus yang belum selesai sehingga hasil dapat bias. HOLD berlaku jika ada kasus terputus, portofolio tidak lengkap atau jumlah pasangan kurang dari 30 pada periode awal maupun 15 pada periode akhir. RESEARCH_ONLY hanya untuk peninjauan. Ambang ini merupakan pilihan eksperimen.

### Simulasi portofolio terpisah

portfolio_usd memakai combined, maksimal tiga slot dan satu rencana per profil. Posisi serta order tertunda dihitung bersama. Tambahan hanya ketika tren M5 mendukung, semua posisi lama sudah terisi, searah, dan masing-masing untung bersih minimal 0,5R pada penutupan sebelumnya. Rencana tambahan ditinjau kembali setiap menit untuk syarat posisi dan setiap lima menit untuk tren. Perubahan intrabar tetap dapat terjadi sebelum pengisian.

Anggaran virtual tetap 25 USD per slot, maksimal 75 USD. Ukuran teoritis dalam ons dihitung dengan cadangan pergeseran entry 20% dari jarak rencana ke SL beserta biaya. Cadangan tidak dilepas saat partial close hingga posisi selesai. Angka ini bukan batas kerugian terjamin. Gap bisa melampaui cadangan. Pembulatan lot, margin, swap, ekuitas mengambang dan eksekusi broker belum dimodelkan. Hasil portofolio tidak sebanding langsung dengan hasil R berpasangan. Simulasi ini terpisah dari alokasi persentase saldo pada xau.py.

## Mesin keputusan dan perbandingan strategi

Versi 0.3.0 memakai aturan yang bisa diperiksa. OpenClaw dapat menjelaskan bukti dan kelemahannya. Tidak ada model yang dilatih, penyedia AI yang dipanggil oleh Python atau order yang dikirim. Pastikan basis zona waktu tersedia sesuai bagian berikutnya.

```powershell
python intelligence.py --example --decision
python intelligence.py --example --compare
python intelligence.py --mt5 XAUUSD --decision
```

Untuk pengujian historis di Windows, ekspor ke direktori baru di luar folder skill. --count di mode bundle menyatakan jumlah bar M1. Timeframe lain menyertakan tambahan riwayat untuk pemanasan. Gunakan waktu --asof yang dicetak eksportir untuk mengganti angka contoh. Jangan mencampur simbol, sumber atau tanggal ekspor. Ulangi pengujian dengan biaya yang sesuai dan skenario lebih mahal.

```powershell
python export_mt5.py --bundle --symbol XAUUSD --count 30000 --out "$HOME/xau-review"
python intelligence.py --folder "$HOME/xau-review" --asof 1739577600 --compare --cost 0.10
```

--cost adalah estimasi total komisi dan slippage pulang pergi dalam USD per ons di luar spread. Default 0,10 hanya contoh. Spread historis didekati dengan spread menit sebelumnya. --compare membutuhkan minimal 32 candle selesai per timeframe dan 334 candle M1 setelah pemanasan. Gunakan data historis atau sampel, karena satu snapshot MT5 tidak cukup panjang.

### Membaca keputusan

- BUY dan SELL dinilai terpisah untuk tiga profil. Pemicu dan konteks scalping memakai M1/M5, intraday M5/H1 dan swing M15/H4. Konteks serta struktur H1, H4, D1 harus searah. Hambatan pasar global selalu mengalahkan skor kandidat.
- Satu poin per bukti berupa konteks, struktur, momentum, tren, penembusan dan penolakan ekstrem. Minimal tiga poin. Poin dapat berkorelasi dan tidak mengukur peluang menang. Mode adaptif memilih poin terbanyak lalu RR bersih tertinggi. Urutan terakhir jika sama adalah scalp, intraday lalu swing.
- MARKET mengikuti penembusan atau penolakan. LIMIT menguji titik tengah zona yang masih berada di sisi retracement. STOP menguji kelanjutan di luar rentang. SL melewati pivot atau ekstrem rentang. TP dibatasi oleh dua kali jarak risiko atau penghalang timeframe lebih tinggi yang terdekat. Rasio bersih minimal 1,25 saat perencanaan dan simulasi pengisian. Level teoretis belum disesuaikan ke tick, syarat margin atau jarak minimum broker.
- Periksa decision.side dan decision.plan. candidates hanya menjelaskan penilaian, termasuk alternatif yang ditolak. Jika data tidak lengkap, daftar bisa kosong. Status RESEARCH_ONLY tidak menjamin adanya kandidat.

### Backtest enam timeframe

Setiap lima menit, evaluasi candle yang telah tutup dan simulasikan mulai pembukaan M1 berikutnya. Satu order atau posisi per mode pembanding. Empat mode memakai data dan biaya yang sama. Pengujian ini terpisah dari simulasi portofolio hingga tiga posisi di xau.py.

Order MARKET hanya berlaku pada menit pertama. LIMIT dan STOP berlaku 5, 30 atau 120 menit menurut profil. Setup diperiksa ulang setiap lima menit. Penolakan harga, spread lebih dari dua kali spread rencana, pelanggaran SL dan sinyal yang tidak lagi lolos dapat membatalkan rencana. Posisi terisi menggunakan SL, TP atau batas waktu 30 menit, 6 jam atau 48 jam. Bila jalur intrabar ambigu, stop diprioritaskan dan target pada candle pemicu intrabar tidak diklaim.

Pembagian kronologis 70/30 setelah pemanasan, tanpa optimasi parameter. Setiap bagian mulai tanpa posisi, indikator boleh memakai candle sebelumnya. net_r mengukur hasil setelah biaya dalam satuan jarak fill ke SL awal. drawdown_r hanya memakai transaksi tertutup. UNRESOLVED_GAP dan UNRESOLVED_END tidak dihitung dalam hasil. Jika incomplete bernilai true, hasil bisa bias. Periksa jumlah transaksi, peristiwa dan alasan WAIT sebelum membandingkan hasil. Nol transaksi tidak berarti impas secara teruji. Tidak ada simulasi swap, margin, antrean order, berita atau kondisi tick sesungguhnya.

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

Untuk data historis terpisah, gunakan `python intelligence.py --folder data --asof 1739577600`. Ganti angka dengan waktu evaluasi Unix UTC. Gunakan M1.csv, M5.csv, M15.csv, H1.csv, H4.csv dan D1.csv dengan format kolom yang dijelaskan di bawah. Setiap file harus sesuai timeframe aslinya. Tanpa --bundle, export_mt5.py hanya menulis M5. Sistem tidak menciptakan data M1 dari M5. Contoh sintetis kontinu dipakai untuk uji fungsi tanpa kalender libur.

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
