# Firewall panel VPS, audit port, dan akses dev lewat Tailscale

Kasus 29 Nov 2026 (VPS 43.173.9.113). Semua langkah baca-saja kecuali socat. DB/kode tidak disentuh.

## Konsep untuk user
- Firewall panel penyedia VPS (bawaan: `ALL | ALL | 0.0.0.0/0 Allow All`) = tidak membatasi apa pun.
- Aturan ketat: satu aturan per port. Port lain otomatis tertutup. Urutan aman: tambah 22, 80, 443 dulu, tes SSH dari terminal baru, baru hapus aturan `ALL`. Jalan darurat: `Web Console` panel.
- Port 80 tetap dibuka (Caddy: redirect HTTPS + verifikasi sertifikat). Aplikasi di 127.0.0.1 (8022 Bruder, 8081 portal-kampus, 6379 Redis, 3306/3307 DB, 2019 admin Caddy) tidak perlu aturan.
- Port 22 juga listen di IPv6 `[::]`: tanyakan apakah firewall panel menyaring IPv6.

## Audit port
- `ss -tlnp | awk '{print $4, $6}'`: bedakan `127.0.0.1` (lokal) vs `0.0.0.0`/`*` (publik).
- Kenali proses di port asing: `ls -l /proc/<pid>/cwd`. Port 20128 = `next-server` milik **9router** (`~/.npm-global/lib/node_modules/9router/app`), bukan proyek user. Tidak ada di Caddyfile; listen `0.0.0.0`. Respons lambat (curl timeout 8 s).
- Layanan tanpa login di port publik berisiko (9router menyimpan API key AI). Sarankan batasi ke IP user atau pakai Tailscale.
- Jangan menawarkan membebaskan port milik layanan lain agar proyek baru memakainya. Cek dulu siapa pemiliknya; bila user mengira port itu kosong, koreksi.

## Akses dev dari HP tanpa buka firewall (Tailscale)
Portal Kampus (`/home/ubuntu/portal-kampus`, Laravel, branch `redesign-mobile-first`, MariaDB 127.0.0.1:3307) jalan `php artisan serve --host=127.0.0.1 --port=8081` + cloudflared tunnel ke 8081. Agar bisa dibuka lewat Tailscale TANPA restart dev server:
1. IP Tailscale: `ip -4 addr show tailscale0` (100.66.119.60).
2. Penerus: terminal background `socat TCP-LISTEN:8081,bind=100.66.119.60,fork,reuseaddr TCP:127.0.0.1:8081` (bind ke IP Tailscale saja, bukan 0.0.0.0, supaya tidak bentrok dengan 127.0.0.1:8081).
3. Verifikasi: `curl -m 10 http://100.66.119.60:8081/` -> 200 dan `ss -tlnp | grep :8081` menampilkan dua listener.
4. Syarat HP: app Tailscale aktif, akun sama. Firewall panel tidak perlu aturan 8081.
- socat tidak permanen (hilang saat reboot). Tawarkan unit systemd bila user ingin tetap.
- Alternatif: jalankan `artisan serve --host=0.0.0.0` (mengganti proses, memutus tunnel sesaat) atau buka 8081 ke IP user (tanpa HTTPS).

## Pitfall
- `ps -o ... -p $(ss ... | grep -o ...)` dan perintah gabungan panjang bisa diblokir terminal; pisah per panggilan.
- `curl http://127.0.0.1:20128/` tanpa `-m` menggantung 60 detik: selalu beri `-m 8`.
