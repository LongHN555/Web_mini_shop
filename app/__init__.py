import os
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from .models import db, NguoiDung
from werkzeug.security import generate_password_hash
from app.models import db, NguoiDung, SanPham, DanhMuc, DonHang, ChiTietDH

def create_app():
    app = Flask(__name__, template_folder='templates')
    app.config['SECRET_KEY'] = 'bi-mat-do-an-2026'

    # Đường dẫn file database SQLite
    basedir = os.path.abspath(os.path.dirname(__file__))
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(basedir, '..', 'instance', 'techshop.db')
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

    db.init_app(app)

    login_manager = LoginManager()
    login_manager.login_view = 'main.login'  # Nếu chưa đăng nhập mà vào trang cấm, sẽ đá về đây
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        return NguoiDung.query.get(int(user_id))

    # Đăng ký Route
    from app.routes.main import main_bp
    from app.routes.momo import momo_bp
    app.register_blueprint(main_bp)
    app.register_blueprint(momo_bp)

    # LOGIC KHỞI TẠO DATABASE VÀ NẠP SẢN PHẨM CÓ ẢNH
    with app.app_context():
        db.create_all()  # Tự động tạo file techshop.db và các bảng nếu chưa có

        from app.models import NguoiDung, DanhMuc, SanPham

        # 1. Tạo người dùng mặc định ID = 1 để kiểm thử đơn hàng
        if not NguoiDung.query.first():
            # Mã hóa mật khẩu mẫu trước khi ghi vào database
            admin_hash = generate_password_hash("admin123", method='pbkdf2:sha256')
            khach_hash = generate_password_hash("khach123", method='pbkdf2:sha256')

            admin = NguoiDung(TenND="admin", MK=admin_hash, Email="admin@techshop.com", VaiTro="admin")
            khach = NguoiDung(TenND="khachhang", MK=khach_hash, Email="khach@gmail.com", VaiTro="user")

            db.session.add_all([admin, khach])
            db.session.commit()

        # 2. Tạo danh mục và sản phẩm mẫu liên kết với file ảnh trong thư mục static
        if not DanhMuc.query.first():
            dm_dt = DanhMuc(MaDM="DT", TenDM="Điện thoại")
            dm_lt = DanhMuc(MaDM="LT", TenDM="Laptop")
            dm_pk = DanhMuc(MaDM="PK", TenDM="Phụ kiện")
            db.session.add_all([dm_dt, dm_lt, dm_pk])
            db.session.commit()  # Lưu danh mục trước để lấy khóa ngoại

            # Thêm sản phẩm và chỉ định trường HinhAnh trỏ vào thư mục static/images/
            sp1 = SanPham(
                TenSP="iPhone 15 Pro Max",
                Gia=29500000,
                SoLuong=10,
                MaDM="DT",
                MoTa="Chip Apple A17 Pro cực mạnh, thiết kế khung Titan siêu bền.",
                HinhAnh="images/iphone15.jpg"  # Đường dẫn tương đối trong static
            )
            sp2 = SanPham(
                TenSP="Samsung Galaxy S24 Ultra",
                Gia=23900000,
                SoLuong=8,
                MaDM="DT",
                MoTa="Tích hợp trí tuệ nhân tạo Galaxy AI, camera 200MP siêu nét.",
                HinhAnh="images/samsung24.jpg"
            )
            db.session.add_all([sp1, sp2])
            db.session.commit()

    return app