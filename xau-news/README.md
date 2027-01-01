# XAU News · 0.2.0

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
