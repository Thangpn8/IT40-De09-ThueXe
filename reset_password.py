"""Đổi mật khẩu tài khoản VeloGo mà không xóa dữ liệu xe, khách hay phiếu."""
import argparse
import getpass
import hashlib
import secrets
import sqlite3
from pathlib import Path

DB = Path(__file__).resolve().parent / 'velogo.sqlite3'
DEMO_PASSWORDS = {'admin': 'admin123', 'staff': 'staff123', 'viewer': 'view123'}

def encoded(password):
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt, 600_000)
    return salt, digest

def main():
    parser = argparse.ArgumentParser(description='Đổi mật khẩu tài khoản VeloGo')
    parser.add_argument('username', nargs='?', choices=tuple(DEMO_PASSWORDS), help='admin, staff hoặc viewer')
    parser.add_argument('--demo', action='store_true', help='Đặt lại mật khẩu cho các tài khoản demo hiện có')
    args = parser.parse_args()
    if args.demo and args.username:
        parser.error('Dùng --demo hoặc chỉ định một username, không dùng cả hai.')
    if not args.demo and not args.username:
        parser.error('Chỉ định tài khoản (admin/staff/viewer) hoặc dùng --demo.')
    if not DB.exists():
        raise SystemExit('Không tìm thấy velogo.sqlite3. Hãy đặt script cùng thư mục với app.py và cơ sở dữ liệu.')

    try:
        with sqlite3.connect(DB, timeout=10) as conn:
            conn.execute('PRAGMA foreign_keys=ON')
            if args.demo:
                changed=[]
                for username, password in DEMO_PASSWORDS.items():
                    row=conn.execute('SELECT id FROM users WHERE username=?',(username,)).fetchone()
                    if row:
                        salt,digest=encoded(password)
                        conn.execute('UPDATE users SET salt=?,digest=? WHERE id=?',(salt,digest,row[0]))
                        conn.execute('DELETE FROM sessions WHERE uid=?',(row[0],))
                        changed.append(username)
                if not changed:
                    raise SystemExit('Không thấy tài khoản demo trong database.')
                print('Đã đặt lại mật khẩu tài khoản demo hiện có; dữ liệu xe, khách và phiếu được giữ nguyên.')
                for name in changed:
                    print(f'{name}: {DEMO_PASSWORDS[name]}')
                return

            username=args.username
            password1=getpass.getpass('Mật khẩu mới (ít nhất 6 ký tự): ')
            password2=getpass.getpass('Nhập lại mật khẩu mới: ')
            if password1!=password2:
                raise SystemExit('Hai mật khẩu không khớp.')
            if not 6<=len(password1)<=200:
                raise SystemExit('Mật khẩu phải dài từ 6 đến 200 ký tự.')
            row=conn.execute('SELECT id FROM users WHERE username=?',(username,)).fetchone()
            if not row:
                raise SystemExit(f'Không tìm thấy tài khoản {username}.')
            salt,digest=encoded(password1)
            conn.execute('UPDATE users SET salt=?,digest=? WHERE id=?',(salt,digest,row[0]))
            conn.execute('DELETE FROM sessions WHERE uid=?',(row[0],))
            print(f'Đã đổi mật khẩu cho {username}; các phiên đang đăng nhập của tài khoản đã bị đăng xuất.')
    except sqlite3.OperationalError as e:
        if 'locked' in str(e).lower():
            raise SystemExit('Database đang được ứng dụng sử dụng. Hãy dừng VeloGo bằng Ctrl+C rồi thử lại.')
        raise

if __name__=='__main__': main()
