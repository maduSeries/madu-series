# madu Series — โปรเจกต์เว็บดูซีรีส์

เว็บตัวอย่าง Full-stack ใช้ Flask + SQLite ธีมดำ-ม่วง รองรับมือถือ

## ความสามารถ
- สมัครสมาชิก / เข้าสู่ระบบ / ออกจากระบบ (เก็บรหัสผ่านแบบ hash)
- หน้ารายละเอียดซีรีส์และรายการตอน
- เล่นวิดีโอจาก URL ที่ได้รับอนุญาต (MP4 หรือแหล่ง HLS ที่เบราว์เซอร์รองรับ)
- บันทึกประวัติการรับชมและรายการโปรด
- แอดมินเพิ่ม/แก้ไข/ลบซีรีส์ อัปโหลดโปสเตอร์ เพิ่ม/ลบตอน และปรับสิทธิ์สมาชิก
- ฐานข้อมูล SQLite สร้างให้อัตโนมัติเมื่อรันครั้งแรก

## เริ่มใช้งาน (Windows / macOS / Linux)
1. ติดตั้ง Python 3.10 ขึ้นไป
2. เปิด Terminal ในโฟลเดอร์โปรเจกต์ แล้วสร้าง virtual environment:
   - Windows: `py -m venv .venv` แล้ว `.venv\\Scripts\\activate`
   - macOS/Linux: `python3 -m venv .venv` แล้ว `source .venv/bin/activate`
3. ติดตั้งแพ็กเกจ: `pip install -r requirements.txt`
4. ตั้งค่าตัวแปรแวดล้อมจาก `.env.example` (ดูรายละเอียดด้านล่าง)
5. รัน: `python app.py`
6. เปิด `http://127.0.0.1:5000`

## บัญชีแอดมินเริ่มต้นสำหรับทดสอบ
- อีเมล: `admin@madu.local`
- รหัสผ่าน: `ChangeMe123!`

**ก่อนนำขึ้นออนไลน์ ต้องเปลี่ยนรหัสผ่านแอดมินและ SECRET_KEY** โดยกำหนด environment variables `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `SECRET_KEY` ก่อนเริ่มแอปครั้งแรก หากฐานข้อมูลมีบัญชีแอดมินอยู่แล้ว การเปลี่ยน env จะไม่เปลี่ยนรหัสผ่านเดิม

## เพิ่มซีรีส์และวิดีโอ
1. เข้าสู่ระบบด้วยบัญชีแอดมิน แล้วเปิดเมนู “จัดการเว็บ”
2. เพิ่มซีรีส์ ใส่รายละเอียด หมวดหมู่ ปี และโปสเตอร์
3. เลือก “จัดการตอน” เพื่อเพิ่มตอน พร้อม URL วิดีโอที่คุณมีสิทธิ์เผยแพร่
4. URL ต้องเป็นไฟล์หรือสตรีมที่เข้าถึงได้จากเบราว์เซอร์และอนุญาตให้ฝัง/เล่นบนเว็บไซต์นี้

## หมายเหตุด้านความปลอดภัยก่อน production
โปรเจกต์นี้เป็น starter project สำหรับพัฒนาและทดสอบ ไม่ใช่ระบบ production ที่ผ่านการตรวจสอบความปลอดภัยแล้ว ก่อนเปิดให้คนทั่วไปใช้ ควรเพิ่ม CSRF protection, rate limiting, secure cookie/HTTPS, การจัดการ reset password, การตรวจสอบ URL วิดีโอ, backup ฐานข้อมูล และจัดเก็บไฟล์บน object storage ที่เหมาะสม ควรใช้ reverse proxy และ WSGI server เช่น Gunicorn แทน Flask development server

## โครงสร้าง
- `app.py` — routes, authentication, database และ admin
- `madu_series.db` — SQLite database (สร้างอัตโนมัติ)
- `templates/` — หน้าเว็บ
- `static/style.css` — ธีมและ responsive layout
- `static/uploads/` — โปสเตอร์ที่อัปโหลด
