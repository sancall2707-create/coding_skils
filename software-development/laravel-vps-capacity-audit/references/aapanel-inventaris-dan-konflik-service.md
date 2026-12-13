# aaPanel / BT-Panel di VPS: inventaris baca-saja dan konflik layanan

Dipakai saat user bertanya "sudah terinstall aaPanel, tolong cek" atau saat audit layanan VPS perlu menyertakan status panel.

## Cek terpasang / jalan (baca saja)
```
ls -d /www/server/panel
systemctl is-active btpanel
ps aux | grep -E 'BT-Panel|BT-Task' | grep -v grep
ss -lntp | grep -E 'webserver|python'
```
- Panel info resmi: `sudo bt default` (URL publik + internal, username). Versi 8.0.8 menulis password sebagai `********`; password asli ada di `sudo cat /www/server/panel/data/a_pass.pl`.
- Entrance/keamanan path: `sudo cat /www/server/panel/data/admin_path.pl`; port panel: `sudo cat /www/server/panel/data/port.pl`.
- Semua file di `/www/server/panel/data/` milik root mode 600 → wajib `sudo` untuk membaca. Daftar `ls` yang dipotong bisa menyembunyikan file (mis. `port.pl` berada setelah entri berawalan `m`); jangan simpulkan file tidak ada dari output terpotong, cari langsung: `sudo ls -la /www/server/panel/data/ | grep '\.pl'`.
- CLI menu: `sudo bt` → 1 restart panel, 8 ubah port, 11 on/off IP + User-Agent authenticator, 14 info default, 28 ubah security entrance, 33 lepas limit anti-bruteforce.

## Arsitektur panel v8 (untuk membaca gejala dengan benar)
- Panel dilayani nginx bawaan panel: master `webserver` (`/www/server/panel/webserver/sbin/webserver`, config `webserver/conf/webserver.conf`) listen di port panel (TLS + QUIC) dan proxy ke `unix:/tmp/panel.sock` → Flask `BT-Panel`.
- Karena itu header `server: nginx` dan halaman 404 gaya nginx berasal dari panel, BUKAN dari service `nginx.service` (BT). Jangan simpulkan BT nginx jalan hanya dari header ini.
- `webserver.conf` memuat `error_page 497 https://...`, jadi request HTTP ke port panel dijawab 302 (redirect ke HTTPS). Skema panel = HTTPS.

## Verifikasi akses panel: wajib User-Agent browser
Panel memblokir UA non-browser. `curl` default (UA `curl/x.y`) mendapat 404; request HEAD ke view login mencatat `TypeError: The view function for 'login' did not return a valid response` di `/www/server/panel/logs/error.log` — itu noise, bukan panel rusak.
```
curl -sk -o /dev/null -w "%{http_code}\n" \
  -A "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36" \
  https://<ip>:<port><entrance>
```
200 = panel sehat. Bila 404 tetap muncul dengan UA browser: entrance salah, atau panel perlu restart karena route `/<entrance>` didaftarkan saat proses start dari `data/admin_path.pl`.

## Situs & database di panel
```
sudo sqlite3 /www/server/panel/data/default.db "select id,name,path,status,project_type,ps,addtime from sites;"
sudo ls /www/server/panel/vhost/nginx/
```
`project_type` menentukan jenis situs (Node/PHP/Python). Vhost baru terbentuk setelah web server di panel dijalankan; situs yang terdaftar saat nginx panel mati akan "menggantung" tanpa konfigurasi.

## Konflik layanan yang khas di VPS ini
- Dua web server: Caddy memegang 80/443 untuk produksi (`formatio-fic.com`); `nginx.service` BT gagal start dengan `bind() to 0.0.0.0:80 failed (98: Address already in use)`. Jangan pernah menyalakan keduanya bersamaan. Selama Caddy aktif, situs aaPanel tidak tampil di 80/443.
- Dua MariaDB: unit sistem `mariadb.service` vs instalasi panel `/www/server/mysql` (datadir `/www/server/data`, bin `/www/server/mysql/bin`). `mariadb.service` failed TIDAK berarti data panel hilang — cek `ss -lntp | grep 3306` untuk memastikan tidak ada instance yang listen.
- Footprint panel (ukur sendiri, jangan tebak): BT-Panel python ±160 MB RSS, PHP panel 8.4 ±77 MB, MariaDB panel ±345 MB, nginx/apache panel ±9.4 MB masing-masing. Relevan untuk VPS RAM 3.6 GB.

## Sikap audit
Read-only: `systemctl is-active`, `ss -lntp`, `ps`, `sqlite3` baca. Jangan start/stop/restart layanan panel tanpa persetujuan user. Laporkan dalam Bahasa Indonesia: apa yang terpasang, apa yang jalan, konflik port, dan tawarkan opsi perbaikan. Konflik port dan service mati disebut sebagai masalah performa/pemeliharaan, bukan celah keamanan.

## Project Node di panel: kenapa "Stopped" dan cara mematikannya
- Satu project = satu baris tabel `sites` dengan `project_type='Node'`; detail di kolom `project_config` (JSON): `project_name`, `project_cwd`, `project_script`, `port`, `run_user`, `nodejs_version`, `pkg_manager`, `is_power_on`, `domains`, `bind_extranet`.
- Panel membuat runner `/www/server/nodejs/vhost/scripts/<nama>.sh` berisi `nohup <pkg_manager> run <project_script> &>> /www/wwwlogs/nodejs/<nama>.log &` lalu menyimpan `$!` ke `/www/server/nodejs/vhost/pids/<nama>.pid`. Log project: `/www/wwwlogs/nodejs/<nama>.log`.
- `project_script` harus proses long-running (`node server.js`, `pm2 start`, `npm run dev`). Bila diisi `build`/`vite build`, proses selesai di bawah 1 detik, panel menganggap gagal start, status selalu Stopped, port tidak pernah bind, tetapi daemon tetap mengulang karena `is_power_on` masih 1 (counter di `data/project_daemon_failures/<site_id>_<nama>.pl`). Itu bukan panel rusak — build memang bukan server.
- Jangan daftarkan aplikasi Laravel/PHP sebagai Node project. Pakai PHP project (root `public`, PHP 8.x) atau `php artisan serve --host=127.0.0.1 --port=80xx`; jejak prosesnya `php -S 127.0.0.1:80xx .../vendor/laravel/framework/.../server.php` sebagai user `www`.
- Baca status tanpa UI: `sudo sqlite3 -header /www/server/panel/data/default.db "select id,name,status,project_type,project_config from sites;"`.
- Mematikan autostart: `stop_project` menolak dengan `Project did not start` dan early-return SEBELUM menulis `is_power_on=0` bila proses sudah mati. Pakai `modify_project` dengan `is_power_on: 0` lewat model panel:
```
# skrip dijalankan sebagai root; backup default.db dulu
os.chdir('/www/server/panel')
sys.path.insert(0, '/www/server/panel'); sys.path.insert(0, '/www/server/panel/class_v2'); sys.path.insert(0, '/www/server/panel/class')
from projectModelV2.nodejsModel import main as M
import public
M().modify_project(public.to_dict_obj({**cfg, 'project_ps': ps, 'is_power_on': 0}))
```
- Verifikasi: `is_power_on=0` di JSON, mtime log project tidak berubah setelah 60 detik, counter kegagalan tidak bertambah, `ps aux | grep -E 'vite|npm run'` kosong, port hilang dari `ss -lntp`.

## Alokasi port untuk multi-project
- Ambil gambaran nyata sebelum menjawab: `sudo ss -lntp` (tanpa sudo proses user lain tidak terlihat) dan `sudo ufw status numbered` (hanya port di daftar itu yang bisa diakses dari internet).
- Instalasi panel menambah listener diam-diam: OpenLiteSpeed 7080/8088/8188/8190, Apache panel 8288-8290, PowerDNS 53, pure-ftpd 21, MariaDB project 3307, `php artisan serve` project 8030. Scan ulang tiap kali — daftar port berubah setiap panel dipakai.
- Rentang aman untuk project baru di VPS ini: 8031-8099. Hindari 80/443 (Caddy), 888, 8088/8188/8190, 8288-8290, 30207 (panel), 3307, 6379, 8022.
- Port di luar daftar UFW tidak bisa diakses langsung dari internet. Jangan sarankan membuka port bila cukup bind `127.0.0.1:80xx` + `reverse_proxy` dari Caddy (satu blok domain per project, tanpa port baru terbuka).

## Efek samping instalasi panel pada aplikasi produksi (cek wajib)
- **Kepemilikan berubah jadi `www:www`.** Saat site/project ditambahkan, panel menjalankan `chown -R www:www` pada folder project. Service produksi (`pwa-bruder.service`, `User=ubuntu`) lalu gagal menulis `storage/logs/laravel.log` dan `database/database.sqlite`. Gejala: `curl` 500 dengan body kosong; `journalctl -u pwa-bruder` memuat `The stream or file ".../storage/logs/laravel.log" could not be opened in append mode: Failed to open stream: Permission denied` dari Monolog `StreamHandler`. Ini izin, bukan bug aplikasi.
  Perbaikan minimal (isi berkas tidak disentuh):
  ```
  sudo chown -R ubuntu:ubuntu <app>/storage <app>/bootstrap/cache <app>/database
  sudo chmod 644 <app>/public/.well-known/assetlinks.json
  ```
  `chmod 644` pada `assetlinks.json` wajib: chown massal meninggalkannya mode 600 sehingga server tidak bisa membacanya (verifikasi TWA gagal, request `.well-known` berakhir Permission denied). Verifikasi: `/login` 200, `/` 302 ke login.
- **Binary PHP distro dihapus.** Instalasi panel menghapus `/usr/bin/php8.3` (dpkg masih mencatat `ii`) dan mengarahkan `/usr/bin/php` → `/www/server/php/84/bin/php`. Proses service lama tetap hidup dari inode terhapus: `ls -l /proc/<pid>/exe` menampilkan `-> /usr/bin/php8.3 (deleted)`. Jangan restart buta — uji dulu PHP panel bisa boot aplikasi, lalu pulihkan atau pin:
  ```
  cd <app> && sudo -u ubuntu /www/server/php/84/bin/php artisan --version
  sudo apt-get install --reinstall php8.3-cli        # pulihkan binary distro
  # atau pin ExecStart=/usr/bin/php8.3 di unit systemd + daemon-reload
  ```
- **apt gagal resolve mirror provider.** Bila `apt-get` melaporkan `Something wicked happened resolving 'mirrors.tencentyun.com'` padahal `getent hosts google.com` normal, `resolv.conf` sedang memakai DNS publik (mis. 8.8.8.8) sementara mirror internal Tencent hanya bisa di-resolve lewat DNS internal provider. Pilih salah satu: kembalikan DNS internal provider, atau ganti sumber apt ke mirror publik (`archive.ubuntu.com`). Jangan simpulkan jaringan VPS mati.
