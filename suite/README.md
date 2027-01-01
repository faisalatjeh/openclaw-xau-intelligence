# OpenClaw Intelligence Core 1.0

Satu ZIP privat untuk Windows x64. Tiga skill memakai folder terpisah agar modul Python bernama sama tidak saling menimpa. Dashboard berbahasa Inggris mengambil data Exness MT5 lokal dan laporan skill. Tidak perlu langganan atau API key dashboard.

## Pasang satu paket

1. Login GitHub, unduh **Code → Download ZIP** dari repositori utama, ekstrak seluruh ZIP ke folder lokal. Jangan menjalankan dari dalam ZIP.
2. Siapkan Python x64 3.9+ yang didukung paket MetaTrader5, pip dan OpenClaw CLI di PATH. Buka satu terminal Exness MT5 dengan akun yang sudah login. Tampilkan BTCUSD dan XAUUSD di Market Watch.
3. Klik dua kali **Install.cmd** di akar hasil ekstraksi. Installer membuat venv, memasang MetaTrader5 dan tzdata dari indeks pip aktif, memasang tiga skill, lalu membuka [dashboard lokal](http://127.0.0.1:8787/). Tidak meminta password. Gunakan sesi OpenClaw baru agar daftar skill diperbarui.
4. Untuk kalender, sekali saja salin **xau-news/NewsWire.mq5** ke **MQL5/Scripts** melalui File → Open Data Folder pada MT5. Kompilasi di MetaEditor, jalankan sebagai Script pada chart XAUUSD reguler tersendiri. Jalankan lagi setelah terminal dimulai ulang. Dashboard mendeteksi MQL5/Files/XauNews.txt. Tanpa ekspor segar panel akan menandai data tidak tersedia. Lihat [panduan kalender](../xau-news/README.md).
5. Untuk membuka kembali jalankan **%USERPROFILE%\.openclaw-intelligence\Start.cmd**. Tutup dengan Ctrl+C. Jangan pasang ulang setiap kali membuka dashboard.

Jika simbol memakai akhiran, hentikan dashboard dan jalankan dari PowerShell dengan nama persis yang terlihat.

```powershell
& "$HOME\.openclaw-intelligence\Start.cmd" --btc BTCUSDm --xau XAUUSDm
```

Folder skill standar di **%USERPROFILE%\.openclaw\skills** berisi openclaw-btc-mt5, openclaw-xau-intelligence dan xau-news. Untuk contoh perintah Python di panduan tiap skill gunakan interpreter **%USERPROFILE%\.openclaw-intelligence\venv\Scripts\python.exe**. Jika OPENCLAW_STATE_DIR atau profil kustom digunakan, sesuaikan lokasi sebelum instalasi. Installer ini untuk profil standar.

## Apa yang berjalan

- Server hanya mendengarkan 127.0.0.1 port 8787. Gunakan pada VPS yang sama atau lewat Remote Desktop. Desain responsif. Tidak membuka port internet, tidak menyediakan autentikasi multiuser. Gunakan host pribadi. Waktu mengikuti perangkat yang menjalankan browser, termasuk VPS bila memakai RDP.
- Interval sekitar tiga detik untuk saldo, ekuitas, posisi dan kuotasi. Grafik berisi maksimal 72 bar M15 tertutup. P&L trading 24 jam seluruh akun dalam mata uang akun menghitung profit, komisi, fee dan swap deal beli/jual. Bukan laba bot saja. Setoran dan penyesuaian terpisah tidak masuk. Nilai tidak tersedia berbeda dari nol.
- Setiap sekitar satu menit BTC dan XAU menyiapkan review aturan dari kedua perintah --council. Tanpa ulasan yang disyaratkan hasil bisa WAIT. Tidak menjalankan model AI atau order secara otomatis. Animasi jaringan dan pusaran bersifat ilustratif. Mode ini tidak membaca status EA eksternal, tidak mengubah izin, tidak menjalankan feed makro XAU atau menyuntikkan berita ke mesin eksekusi.
- Kalender memakai monitor.py --offline lokal sekitar tiap 10 detik. Bila monitor sudah berjalan terpisah, termasuk dengan Ollama lokal, gunakan Start.cmd --external-news agar dashboard hanya membaca laporan, tanpa penulis ganda. Hentikan dashboard sebelum memulai monitor terpisah. Dukungan [model dan sumber publik opsional](../xau-news/README.md).
- Dashboard dan ketiga skill berbagi satu terminal aktif. Jangan berganti akun saat berjalan. Tutup proses lebih dulu, pastikan data dan profil terpisah antar akun. Tidak ada pekerjaan terjadwal, login broker baru, kompilasi otomatis atau aktivasi EA. Kode eksekusi BTC dan XAU disertakan terpisah sesuai repositori sumber. Menghentikan dashboard tidak menutup posisi atau menghentikan EA lain.

## Upgrade atau hapus

Installer menjaga instalasi lama. Folder skill dengan berkas yang sama bisa dipakai ulang. Jika versi berbeda, hentikan proses terkait, cadangkan konfigurasi, pindahkan folder skill yang berbeda dan .openclaw-intelligence ke lokasi cadangan di luar folder skills sebelum instalasi. Untuk menghapus cukup pindahkan folder aplikasi dan hanya tiga folder skill yang dipasang paket ini. Pertahankan jurnal dan data rekonsiliasi di profil lama, termasuk execution.sqlite3. Jangan menjalankan beberapa salinan pada profil yang sama.

## Versi dan pengujian

BTC 1.3.0 merupakan snapshot [openclaw-btc-mt5](https://github.com/faisalatjeh/openclaw-btc-mt5/tree/1c03bd3e707d641b9db7ae8a4046010854cefed9). XAU 1.2.0 dan News 0.7.0 berasal dari repositori ini. Untuk menguji dari akar ZIP tanpa mengakses broker gunakan `python suite/setup_suite.py --check`. Pemeriksaan mencakup staging sementara, kontrak laporan, feed contoh, respons HTTP dalam memori, dan akun tiruan. Uji Windows yang masih diperlukan meliputi pip, MT5, kompilasi NewsWire, browser, dan validasi terhadap riwayat deal.

### BTCUSD demo diagnostics

The read-only panel compares the installed NewsWire feed with an optional independent 48-hour US/USD query. Compile CalendarProbe.mq5 under MQL5/Scripts and run it on a separate, unused chart. It only writes CouncilCalendar.txt. Restart it after MT5 restarts. Zero returned events does not prove there are no releases. Never infer entry permission from the panel.

For a parallel preview with the original monitor running, use the installed venv interpreter with server.py --port 8788 --external-news. The BTC check estimates default risk for 0.06 lot and shows zero margin separately from failed API calls. Extreme leverage is a possible explanation, not a confirmed account setting. Keep the executing EA and publisher independent. No new order permissions or changes to the 0.10% baseline.
