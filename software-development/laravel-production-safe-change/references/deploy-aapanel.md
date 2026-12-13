# Deploy / migrasi PWA Bruder FIC ke aaPanel (Nginx + PHP-FPM)

Konteks yang sudah diverifikasi: Laravel 12.69.2, PHP ^8.2 (produksi 8.3), DB SQLite ~532 KB, 98 rute, tanpa Job/Queue/scheduler terpakai, aset Vite di `public/build` (~100 KB), `public/storage` symlink, `public/.well-known/assetlinks.json` (TWA `com.formatio_fic.twa`), VAPID key di `.env`.
Karena queue dan cache tidak dipakai kode, di server baru cukup `CACHE_STORE=file` dan `QUEUE_CONNECTION=sync` — tidak perlu MySQL/Redis (hemat RAM).

## Aturan pemilihan server
- aaPanel WAJIB di OS bersih (README resmi: tidak boleh ada Nginx/Apache/PHP/MySQL lain). Di VPS yang sama dengan Caddy produksi, aaPanel akan tabrakan port 80/443 (blok `:80 { abort }`) dan instalasinya bisa menimpa paket PHP sistem. Default: VPS baru.
- Kalau user tetap ingin di VPS yang sama: snapshot dulu, `systemctl stop caddy` + disable, hapus blok `:80`, siapkan rollback, dan sampaikan downtime 15-30 menit.
- Alternatif tanpa panel: Caddy + rsync/git pull tetap lebih hemat RAM; tawarkan sebagai opsi ketiga, jangan paksakan aaPanel.

## Langkah deploy (VPS baru)
1. Install panel (root, Ubuntu 22.04/24.04, >=2 GB RAM):
   `URL=https://www.aapanel.com/script/install_6.0_en.sh && if [ -f /usr/bin/curl ];then curl -ksSO "$URL" ;else wget --no-check-certificate -O install_6.0_en.sh "$URL";fi;bash install_6.0_en.sh`
   Buka port 8888 (panel), 80, 443.
2. App Store: Nginx 1.24+ dan PHP 8.3. Ekstensi: `fileinfo pdo_sqlite sqlite3 gd intl zip mbstring bcmath openssl opcache`.
3. Add site: domain `formatio-fic.com`, root `/www/wwwroot/pwa-bruder/public`, PHP 8.3, tanpa database MySQL.
4. Kode: `git clone git@github.com:sancall2707-create/PWA_Bruder-Muda.git pwa-bruder` lalu `composer install --no-dev --optimize-autoloader` (repo publik; deploy key read-only bila diprivatkan).
5. Pindahkan data saat maintenance aktif: `database/database.sqlite`, `storage/app/public/` (foto profil, lampiran), `.env`, `public/build/`. Verifikasi `md5sum` DB lama vs baru sama dan `sqlite3 database.sqlite "pragma integrity_check;"` = ok.
6. Permission: `chown -R www:www storage bootstrap/cache database`, `chmod -R 775 storage bootstrap/cache`, buat ulang symlink `ln -s /www/wwwroot/pwa-bruder/storage/app/public public/storage`. Matikan open_basedir/anti cross-site untuk site ini atau tambahkan path storage.
7. Nginx: `location / { try_files $uri $uri/ /index.php?$query_string; }`, `location ~ /\.(env|git) { deny all; }`, `location = /sw.js` no-cache, aset statis `immutable`, `client_max_body_size 12m`, `server_tokens off`, plus header keamanan yang sekarang ada di Caddy (X-Frame-Options SAMEORIGIN, X-Content-Type-Options nosniff, Referrer-Policy, HSTS, CSP).
8. php.ini: `upload_max_filesize=12M` (validasi foto profil `max:10240` KB), `post_max_size=14M`, `memory_limit=256M`, `max_execution_time=60`, `date.timezone=Asia/Jakarta`. Jangan jalankan `php artisan serve` di panel — pakai PHP-FPM.
9. SSL Let's Encrypt untuk `formatio-fic.com` + `www`, paksa HTTPS.
10. Cron panel: `* * * * * cd /www/wwwroot/pwa-bruder && php artisan schedule:run >> /dev/null 2>&1`; pindahkan cron backup DB 01:00 WIB ke server baru.
11. Uji sebelum DNS pindah: `/etc/hosts` -> `IP_BARU formatio-fic.com`, login semua role, upload foto, push notif, install PWA, cek `/sw.js` dan `/.well-known/assetlinks.json` 200.
12. Pindah A record (TTL 300 sebelumnya). Rollback = kembalikan A ke IP lama; Caddy lama hidup 2-3 hari.

## Jebakan yang mematikan
- Jangan regenerate `APP_KEY` — sesi dan data terenkripsi (token push) rusak.
- VAPID key harus sama persis, kalau beda semua langganan notifikasi lama mati dan bruder harus daftar ulang.
- `assetlinks.json` jangan hilang, TWA langsung invalid.
- `DB_DATABASE` pakai path absolut; jangan taruh SQLite di bawah `public/`.
- `.env` wajib tertutup dari web (rule deny), dan jangan `config:cache` dengan path relatif.
- Backup DB + storage sebelum semua langkah; laporkan "DB tidak disentuh" bila migrasi hanya menyalin.
