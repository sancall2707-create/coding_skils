---
name: web-performance-audit
description: "Audit performa PWA/PSI: ukur bukti nyata sebelum eksekusi."
version: 1.0.0
author: Hermes (coding profile)
license: MIT
metadata:
  hermes:
    tags: [performance, pagespeed, pwa, laravel, audit]
    related_skills: [laravel-production-safe-change, qa-verification]
---

# Audit performa web/PWA (PageSpeed Insights & Lighthouse)

## When to Use
Dipakai saat user mengirim screenshot PSI/Lighthouse, mengeluh halaman lambat, atau minta "analisis kenapa skornya begini". User (Yohsan) biasanya minta **analisis + penyebab dulu, jangan eksekusi**; laporan Bahasa Indonesia, tanpa emoji, dan sebutkan DB tidak disentuh.

## Prosedur
1. **Jangan jadikan angka screenshot sebagai diagnosis.** Screenshot hanya petunjuk audit mana yang perlu dibuktikan. Ambil bukti dari server dan kode.
2. **Periksa aset yang dituduh.** Untuk setiap gambar: path, ukuran byte, dimensi asli (`php -r 'print_r(getimagesize(...));'` atau Pillow), lalu bandingkan dengan ukuran render (CSS + atribut `width`/`height`). Rumus penyebab: byte besar ÷ piksel tampil kecil = pemborosan.
3. **Ukur transfer nyata halaman** (Chrome/CDP, lihat bagian Teknik). Total byte + byte per resource + durasi + LCP/FCP. Cocokkan: bila satu aset = 90–100% total byte dan angkanya mendekati "penghematan" PSI, penyebabnya aset itu saja.
4. **Simulasi hasil optimasi dengan Pillow**: resize ke `ukuran CSS × DPR` (maks 3), simpan WebP q85 dan PNG `optimize`/palet, cetak KB nyata. Kutip angka hasil ukur, bukan perkiraan.
5. **Cari biaya tersembunyi**: isi `PRECACHE_URLS` di `public/sw.js` (jumlahkan KB-nya), jumlah weight font pihak ketiga, ikon manifest 192/512.
6. **Pisahkan temuan nyata vs by-design**. `robots.txt Disallow: /` + `<meta robots noindex>` pada aplikasi internal membuat skor SEO rendah — itu memang disengaja, jangan sarankan mengejar 100 kecuali ada landing page publik. Chip "Tidak dinilai" di kartu insight PSI = insight tidak diskor, bukan metrik gagal diukur.
7. **Aksesibilitas**: periksa `maximum-scale`/`user-scalable=no` di viewport (memblokir zoom = audit gagal) dan hitung kontras warna dari CSS variable (WCAG: teks normal <4,5:1 gagal; hitung, jangan menebak dari screenshot).
8. **Laporkan bertingkat**: penyebab utama + bukti angka, penyebab pendukung, temuan by-design, lalu rencana prioritas 1–4 dengan file yang akan diubah dan risiko cache. Akhiri dengan pertanyaan persetujuan; jangan eksekusi pada permintaan analisis.

## Teknik pengukuran (tanpa Lighthouse)
PSI API publik sering membalas 429 `quota_limit_value: 0`; `npx lighthouse` juga bisa gagal bila registry npm tidak dapat diakses. Ukur sendiri lewat browser CDP — hasilnya cukup untuk membuktikan penyebab:
- Buka halaman, lalu **wajib** `navigator.serviceWorker.getRegistrations()` → unregister semua + `caches.keys()` → `caches.delete()` + `Network.setCacheDisabled(true)`. Tanpa ini SW menyajikan cache dan `transferSize` jadi 0 sehingga total byte salah.
- Throttle mirip PSI mobile: `Network.emulateNetworkConditions` latency 150 ms, download 1,6 Mbps, upload 750 kbps; `Emulation.setDeviceMetricsOverride` 412×915, DPR 2,6, mobile.
- Rekam LCP/FCP dengan `Page.addScriptToEvaluateOnNewDocument` + `PerformanceObserver({type:'largest-contentful-paint', buffered:true})`, lalu baca `performance.getEntriesByType('resource')` (`transferSize`, `decodedBodySize`, `duration`) dan jumlahkan.
- Simulasi kompresi: Pillow (LANCZOS + `quality=85, method=6` untuk WebP; `quantize(colors=128)` + `optimize=True` untuk PNG).

## Jebakan
- **Header `cache-control: immutable, max-age=1 tahun` + SW `cache-first`**: mengganti isi file di path yang sama tidak akan terlihat oleh user lama. Wajib ganti nama/`?v=` di SEMUA view, naikkan `CACHE_VERSION` di `sw.js`, dan samakan path di `PRECACHE_URLS` (path tanpa query membuat entri cache ganda).
- **Precache SW tidak muncul di audit gambar PSI** tetapi nyata diunduh saat instalasi pertama. Ikon 512 PNG dan logo halaman lain bisa menambah ~1 MB; laporkan sebagai temuan terpisah, jangan hanya mengejar angka PSI.
- **Aset bersama**: satu logo dipakai di banyak titik dengan ukuran berbeda (mis. 96 px login, 38 px header). Optimasi sekali di ukuran render terbesar × DPR, lalu perbarui semua pemakaian.
- **Font**: 2 keluarga × 4 weight dari Google Fonts menyumbang latensi pihak ketiga (~750 ms) walau tidak render-blocking; sampaikan sebagai opsional bila skor performa sudah 100.
- **LCP bukan selalu gambar terbesar**: verifikasi elemen LCP nyata; penghematan byte besar bisa memperbaiki berat halaman tanpa mengubah LCP. Jangan klaim perbaikan LCP tanpa bukti.
- **File proyek milik `www` mode 600**: `search_files`/`read_file` sebagai `ubuntu` bisa "Permission denied". Baca dengan `sudo -n` (tersedia) dan jangan menyimpulkan file tidak ada.

## Rujukan
- Perubahan aset/logo di Laravel PWA + cache-bust produksi: skill `laravel-production-safe-change`.
- Resize + encode + laporan KB: `scripts/optimize_image.py` (`--css 96 --dpr 3`).
