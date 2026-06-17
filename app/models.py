from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
from flask_login import UserMixin

db = SQLAlchemy()


# 1. BẢNG DANH MỤC SẢN PHẨM
class DanhMuc(db.Model):
    __tablename__ = 'DanhMuc'
    MaDM = db.Column(db.String(20), primary_key=True)
    TenDM = db.Column(db.String(100), unique=True, nullable=False)
    # Mối quan hệ một - nhiều với Sản Phẩm
    san_phams = db.relationship('SanPham', backref='danh_muc', lazy=True)


# 2. BẢNG SẢN PHẨM (Có trường lưu ảnh)
class SanPham(db.Model):
    __tablename__ = 'SanPham'
    MaSP = db.Column(db.Integer, primary_key=True, autoincrement=True)
    TenSP = db.Column(db.String(100), nullable=False)
    Gia = db.Column(db.Numeric(14, 0), nullable=False)
    HinhAnh = db.Column(db.String(255), nullable=True)  # Lưu đường dẫn/tên file ảnh
    SoLuong = db.Column(db.Integer, nullable=False, default=0)
    MoTa = db.Column(db.Text, nullable=True)
    MaDM = db.Column(db.String(20), db.ForeignKey('DanhMuc.MaDM'), nullable=False)


# 3. BẢNG NGƯỜI DÙNG (Giả lập để liên kết đơn hàng)
class NguoiDung(db.Model, UserMixin):
    __tablename__ = 'NguoiDung'
    MaND = db.Column(db.Integer, primary_key=True, autoincrement=True)
    TenND = db.Column(db.String(50), unique=True, nullable=False)
    MK = db.Column(db.String(255), nullable=False)
    Email = db.Column(db.String(100), unique=True, nullable=False)
    VaiTro = db.Column(db.String(20), default='user') # 'admin' hoặc 'user'
    IsKhoa = db.Column(db.Boolean, default=False)
    LyDoKhoa = db.Column(db.String(255), nullable=True)
    # Hàm bắt buộc của Flask-Login để lấy ID phiên đăng nhập
    def get_id(self):
        return str(self.MaND)


# 4. BẢNG ĐƠN HÀNG
class DonHang(db.Model):
    __tablename__ = 'DonHang'
    MaDH = db.Column(db.Integer, primary_key=True, autoincrement=True)
    MaND = db.Column(db.Integer, db.ForeignKey('NguoiDung.MaND'), nullable=False)
    TongTien = db.Column(db.Float, nullable=False)
    NgayDat = db.Column(db.DateTime, default=db.func.current_timestamp())
    TrangThai = db.Column(db.String(50), default="Chờ xử lý") # Chờ xử lý, Đang giao, Đã giao, Đã hủy
    TenNguoiNhan = db.Column(db.String(100), nullable=False)
    SDTNguoiNhan = db.Column(db.String(15), nullable=False)
    DiaChi = db.Column(db.String(255), nullable=False)
    ThanhToan = db.Column(db.String(50), default="COD")

# 5. BẢNG CHI TIẾT ĐƠN HÀNG
class ChiTietDH(db.Model):
    __tablename__ = 'ChiTietDH'
    MaDH = db.Column(db.Integer, db.ForeignKey('DonHang.MaDH'), primary_key=True)
    MaSP = db.Column(db.Integer, db.ForeignKey('SanPham.MaSP'), primary_key=True)
    SoLuong = db.Column(db.Integer, nullable=False)
    GiaMua = db.Column(db.Numeric(14, 0), nullable=False)


# 6. BẢNG GIAO DỊCH (Lưu nhật ký phản hồi từ MoMo)
class GiaoDich(db.Model):
    __tablename__ = 'GiaoDich'
    MaGD = db.Column(db.String(50), primary_key=True)  # Mã giao dịch của MoMo (transId)
    MaDH = db.Column(db.Integer, db.ForeignKey('DonHang.MaDH'), nullable=False, unique=True)
    KetQua = db.Column(db.String(50), nullable=True)
    ThongBao = db.Column(db.String(255), nullable=True)
    ThoiGian = db.Column(db.DateTime, default=db.func.current_timestamp())
