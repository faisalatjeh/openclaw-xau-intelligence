# XAU News · 0.1.0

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
