
LOOP & LATTE - PROJECT PAS PBO PYTHON

Cara menjalankan:
1. Ekstrak ZIP.
2. Buka folder ini di VS Code.
3. Buka terminal.
4. Jalankan:
   pip install -r requirements.txt
5. Jalankan:
   python app.py
6. Buka browser:
   http://127.0.0.1:5000

Akun login:
1. Super Admin
   username: superadmin
   password: 12345
   akses: CRUD User, CRUD Menu, Transaksi, Laporan

2. Admin
   username: admin
   password: 12345
   akses: CRUD Menu, Transaksi, Laporan

3. User Biasa
   username: user
   password: 12345
   akses: Transaksi/Pemesanan

Fitur sesuai ketentuan PAS:
- Website berbasis Python Flask
- Database SQLite
- Login leveling: Super Admin, Admin, User Biasa
- CRUD Menu
- CRUD User
- Proses transaksi / pemesanan
- QRIS payment simulation
- Status pembayaran
- Struk transaksi
- Laporan penjualan
- Dashboard
- Tampilan responsif untuk mobile

Struktur:
- app.py
- looplatte.db otomatis dibuat saat app.py dijalankan
- templates/
- static/style.css
- static/assets/
- static/uploads/

Catatan:
Jika database belum muncul, buka:
http://127.0.0.1:5000/init


UPDATE PERBAIKAN PROJECT:
- Menambahkan search/pencarian data pada:
  1. Transaksi pemesanan/menu
  2. CRUD Menu
  3. CRUD User
  4. Laporan Penjualan
- Menambahkan register user biasa.
- Menambahkan hashing password memakai Werkzeug.
- Menambahkan class PBO sederhana:
  1. UserModel
  2. MenuModel
  3. TransactionModel
- Menambahkan SQLite Trigger:
  trg_transaksi_insert
  Trigger ini otomatis membuat log ketika transaksi baru disimpan.
- Folder static/uploads sudah dipastikan ada untuk upload gambar menu.
