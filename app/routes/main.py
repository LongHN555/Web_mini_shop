from flask_login import login_user, logout_user, login_required, current_user
from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from app.models import db, SanPham, DanhMuc, DonHang, ChiTietDH, NguoiDung
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
from app import db

main_bp = Blueprint('main', __name__)


# CHỨC NĂNG ĐĂNG KÝ TÀI KHOẢN MỚI
@main_bp.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')

        # Kiểm tra xem tài khoản đã tồn tại trong DB chưa
        user_exists = NguoiDung.query.filter_by(TenND=username).first()
        if user_exists:
            flash('Tên tài khoản này đã tồn tại!', 'danger')
            return redirect(url_for('main.register'))

        # 🔥 TIẾN HÀNH MÃ HÓA MẬT KHẨU THÀNH CHUỖI BĂM BẢO MẬT
        hashed_password = generate_password_hash(password, method='pbkdf2:sha256')

        # Lưu người dùng mới vào database (Vai trò mặc định là khách hàng 'user')
        new_user = NguoiDung(TenND=username, Email=email, MK=hashed_password, VaiTro='user')
        db.session.add(new_user)
        db.session.commit()

        flash('Đăng ký tài khoản thành công! Hãy đăng nhập.', 'success')
        return redirect(url_for('main.login'))

    return render_template('register.html')

# TRANG ĐĂNG NHẬP
@main_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        # Lấy username từ ô nhập liệu của Form đăng nhập
        username = request.form.get('username')
        password = request.form.get('password')

        # Tìm kiếm người dùng trong Database theo TenND hoặc Username
        user = NguoiDung.query.filter_by(TenND=username).first()

        if user and check_password_hash(user.MK, password):
            # 1. Kiểm tra nếu tài khoản đang bị Admin khóa
            if user.IsKhoa:
                ly_do = user.LyDoKhoa if user.LyDoKhoa else "Vi phạm điều khoản hệ thống"
                flash(f"Tài khoản của bạn đã bị khóa do: '{ly_do}'. Vui lòng liên hệ Admin Long đẹp troai để biết thêm chi tiết!",
                      "danger")
                return render_template('login.html')

            # 2. Đăng nhập thành công nếu trạng thái hoạt động bình thường
            login_user(user)
            return redirect(url_for('main.index'))
        else:
            flash("Sai tài khoản hoặc mật khẩu!", "danger")
            return render_template('login.html')

    return render_template('login.html')


#  ĐĂNG XUẤT
@main_bp.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('main.index'))

@main_bp.route('/')
def index():
    # 1. Tự động thêm dữ liệu mẫu nếu database trống
    if not DanhMuc.query.first():
        dm = DanhMuc(MaDM="DT", TenDM="Điện thoại")
        db.session.add(dm)
        db.session.commit() # Commit danh mục trước để sản phẩm bên dưới không bị lỗi khóa ngoại

        sp1 = SanPham(TenSP="iPhone 15 Pro Max", Gia=29500000, SoLuong=10, MaDM="DT", MoTa="Chip A17 Pro", HinhAnh="images/iphone15.jpg")
        sp2 = SanPham(TenSP="Samsung Galaxy S24", Gia=23900000, SoLuong=5, MaDM="DT", MoTa="AI Phone", HinhAnh="images/samsung24.jpg")
        db.session.add_all([sp1, sp2])
        db.session.commit()

    # 2. Xử lý lấy tham số Tìm kiếm & Lọc từ thanh URL
    search_query = request.args.get('search', '')     # Lấy chữ gõ ở ô tìm kiếm
    category_query = request.args.get('category', '') # Lấy mã danh mục khi bấm nút

    # Khởi tạo câu lệnh query gốc
    query = SanPham.query

    # Nếu người dùng có tìm kiếm -> Lọc theo tên gần đúng
    if search_query:
        query = query.filter(SanPham.TenSP.like(f"%{search_query}%"))

    # Nếu người dùng có bấm danh mục -> Lọc theo mã danh mục
    if category_query:
        query = query.filter(SanPham.MaDM == category_query)

    # Lấy dữ liệu ra sau khi đã lọc xong
    ds_san_pham = query.all()
    ds_danh_muc = DanhMuc.query.all()

    return render_template('index.html',
                           san_phams=ds_san_pham,
                           danh_mucs=ds_danh_muc,
                           selected_category=category_query,
                           search_value=search_query)


@main_bp.route('/checkout/<int:sp_id>', methods=['GET', 'POST'])
@login_required
def buy_now(sp_id):
    san_pham = SanPham.query.get_or_404(sp_id)

    # TRƯỜNG HỢP 1: KHÁCH BẤM CHỐT ĐƠN (Gửi dữ liệu Form lên)
    if request.method == 'POST':
        # Lấy thông tin thực tế khách nhập từ Form của trang buy_now.html
        ten_nhan = request.form.get('TenNguoiNhan')
        sdt_nhan = request.form.get('SDTNguoiNhan')
        diachi_nhan = request.form.get('DiaChi')
        pttt = request.form.get('ThanhToan')

        # Kiểm tra bảo vệ nếu bỏ trống trường dữ liệu
        if not ten_nhan or not sdt_nhan or not diachi_nhan:
            flash("Vui lòng điền đầy đủ thông tin giao hàng!", "error")
            return render_template('buy_now.html', san_pham=san_pham)

        # Khởi tạo đơn hàng mới vào Database
        don_hang = DonHang(
            MaND=current_user.MaND,
            TongTien=san_pham.Gia,
            NgayDat=datetime.now(),
            TrangThai="Chờ xử lý",
            TenNguoiNhan=ten_nhan,
            SDTNguoiNhan=sdt_nhan,
            DiaChi=diachi_nhan,
            ThanhToan=pttt
        )
        db.session.add(don_hang)
        db.session.commit()

        # Thêm sản phẩm vào bảng chi tiết đơn hàng
        chi_tiet = ChiTietDH(
            MaDH=don_hang.MaDH,
            MaSP=san_pham.MaSP,
            SoLuong=1,
            GiaMua=san_pham.Gia
        )
        db.session.add(chi_tiet)
        db.session.commit()

        # Điều hướng theo phương thức thanh toán khách chọn
        if pttt == 'MOMO':
            return redirect(url_for('main.momo_payment', order_id=don_hang.MaDH))

        return render_template('checkout_success.html', order_id=don_hang.MaDH)

    # TRƯỜNG HỢP 2: KHÁCH VỪA BẤM "MUA NGAY" (Hiển thị trang điền thông tin)
    return render_template('buy_now.html', san_pham=san_pham)


@main_bp.route('/admin/products')
@login_required  # Bắt buộc phải đăng nhập mới được chạy hàm này
def admin_products():
    if current_user.VaiTro != 'admin':
        return "<h1>Lỗi 403: Bạn không có quyền truy cập vào trang quản trị!</h1>", 403

    ds_san_pham = SanPham.query.all()
    ds_danh_muc = DanhMuc.query.all()
    return render_template('admin_products.html', san_phams=ds_san_pham, danh_mucs=ds_danh_muc)

# CHỨC NĂNG THÊM SẢN PHẨM
@main_bp.route('/admin/product/add', methods=['POST'])
def add_product():
    if request.method == 'POST':
        ten = request.form.get('ten')
        gia = request.form.get('gia')
        soluong = request.form.get('soluong')
        mota = request.form.get('mota')
        madm = request.form.get('madm')
        hinhanh = request.form.get('hinhanh')  # Nhập tên file ảnh, ví dụ: images/iphone15.jpg

        new_sp = SanPham(TenSP=ten, Gia=gia, SoLuong=soluong, MoTa=mota, MaDM=madm, HinhAnh=hinhanh)
        db.session.add(new_sp)
        db.session.commit()
        return redirect(url_for('main.admin_products'))


# CHỨC NĂNG SỬA SẢN PHẨM
@main_bp.route('/admin/product/edit/<int:sp_id>', methods=['POST'])
def edit_product(sp_id):
    sp = SanPham.query.get_or_404(sp_id)
    if request.method == 'POST':
        sp.TenSP = request.form.get('ten')
        sp.Gia = request.form.get('gia')
        sp.SoLuong = request.form.get('soluong')
        sp.MoTa = request.form.get('mota')
        sp.MaDM = request.form.get('madm')
        if request.form.get('hinhanh'):
            sp.HinhAnh = request.form.get('hinhanh')

        db.session.commit()
        return redirect(url_for('main.admin_products'))


# CHỨC NĂNG XÓA SẢN PHẨM
@main_bp.route('/admin/product/delete/<int:sp_id>')
def delete_product(sp_id):
    sp = SanPham.query.get_or_404(sp_id)
    db.session.delete(sp)
    db.session.commit()
    return redirect(url_for('main.admin_products'))


# XEM TRANG GIỎ HÀNG
@main_bp.route('/cart')
def view_cart():
    # Lấy giỏ hàng từ session, nếu chưa có thì khởi tạo dict trống
    cart = session.get('cart', {})

    cart_products = []
    total_price = 0

    # Duyệt qua từng sản phẩm trong giỏ để lấy thông tin từ DB hiển thị ra
    for sp_id, item in cart.items():
        sp = SanPham.query.get(int(sp_id))
        if sp:
            subtotal = sp.Gia * item['quantity']
            total_price += subtotal
            cart_products.append({
                'product': sp,
                'quantity': item['quantity'],
                'subtotal': subtotal
            })

    return render_template('cart.html', cart_products=cart_products, total_price=total_price)


# THÊM SẢN PHẨM VÀO GIỎ HÀNG
@main_bp.route('/cart/add/<int:sp_id>')
def add_to_cart(sp_id):
    sp = SanPham.query.get_or_404(sp_id)

    # Lấy giỏ hàng hiện tại, nếu chưa có thì tạo mới
    cart = session.get('cart', {})

    sp_id_str = str(sp_id)  # Chuyển ID thành chuỗi để lưu vào key của JSON Session

    if sp_id_str in cart:
        cart[sp_id_str]['quantity'] += 1
    else:
        cart[sp_id_str] = {'quantity': 1}

    session['cart'] = cart  # Cập nhật lại session
    session.modified = True

    flash(f"Đã thêm {sp.TenSP} vào giỏ hàng!", "success")
    return redirect(request.referrer or url_for('main.index'))


# XÓA SẢN PHẨM KHỎI GIỎ HÀNG
@main_bp.route('/cart/delete/<int:sp_id>')
def delete_from_cart(sp_id):
    cart = session.get('cart', {})
    sp_id_str = str(sp_id)

    if sp_id_str in cart:
        del cart[sp_id_str]
        session['cart'] = cart
        session.modified = True

    return redirect(url_for('main.view_cart'))


# CẬP NHẬT SỐ LƯỢNG TRONG GIỎ HÀNG
@main_bp.route('/cart/update/<int:sp_id>', methods=['POST'])
def update_cart(sp_id):
    quantity = int(request.form.get('quantity', 1))
    cart = session.get('cart', {})
    sp_id_str = str(sp_id)

    if sp_id_str in cart and quantity > 0:
        cart[sp_id_str]['quantity'] = quantity
        session['cart'] = cart
        session.modified = True

    return redirect(url_for('main.view_cart'))


@main_bp.route('/cart/checkout', methods=['POST'])
def cart_checkout():
    cart = session.get('cart', {})
    if not cart:
        flash("Giỏ hàng của bạn đang trống!", "danger")
        return redirect(url_for('main.index'))

    # 1. Lấy thông tin người nhận từ form giỏ hàng (hoặc dùng mặc định nếu chưa làm form điền)
    ten_nhan = request.form.get('ten_nhan', 'Khách vãng lai')
    sdt_nhan = request.form.get('sdt_nhan', '0123456789')
    diachi_nhan = request.form.get('diachi_nhan', 'Chưa cung cấp')
    pttt = request.form.get('pttt', 'COD')

    # Định danh User ID (nếu chưa đăng nhập thì mặc định là 1)
    user_id = current_user.MaND if current_user.is_authenticated else 1

    # 2. Tính tổng tiền của cả giỏ hàng và kiểm tra tính hợp lệ của sản phẩm
    tong_tien = 0
    items_to_create = []

    for sp_id, item in cart.items():
        sp = SanPham.query.get(int(sp_id))
        if sp:
            subtotal = sp.Gia * item['quantity']
            tong_tien += subtotal
            items_to_create.append((sp, item['quantity']))

    if not items_to_create:
        flash("Sản phẩm trong giỏ không hợp lệ!", "danger")
        return redirect(url_for('main.view_cart'))

    # 3. Tạo Đơn hàng mới (DonHang)
    don_hang = DonHang(
        MaND=user_id,
        TongTien=tong_tien,
        NgayDat=datetime.now(),  # Sử dụng datetime.now() để lấy thời gian thực tế
        TrangThai="Chờ xử lý",
        TenNguoiNhan=ten_nhan,
        SDTNguoiNhan=sdt_nhan,
        DiaChi=diachi_nhan,
        ThanhToan=pttt
    )
    db.session.add(don_hang)
    db.session.commit()

    # 4. Vòng lặp bóc tách từng món trong giỏ để tạo Chi tiết đơn hàng (ChiTietDH)
    for sp, quantity in items_to_create:
        ct = ChiTietDH(
            MaDH=don_hang.MaDH,
            MaSP=sp.MaSP,
            SoLuong=quantity,
            GiaMua=sp.Gia
        )
        db.session.add(ct)

        # (Tùy chọn) Trừ bớt số lượng tồn kho của sản phẩm
        if sp.SoLuong >= quantity:
            sp.SoLuong -= quantity

    db.session.commit()

    # Xóa sạch giỏ hàng trong session sau khi mua thành công
    # 1. Nếu khách chọn MoMo -> KHÔNG xóa giỏ hàng vội (để nếu họ hủy thanh toán vẫn còn giỏ)
    if pttt == 'MOMO':
        return redirect(url_for('main.momo_payment', order_id=don_hang.MaDH))

    # 2. Nếu khách chọn COD -> Đặt hàng thành công luôn, tiến hành xóa sạch giỏ hàng
    session['cart'] = {}
    session.modified = True

    # 3. Trả về giao diện thông báo thành công cho luồng COD
    return render_template('checkout_success.html', order_id=don_hang.MaDH)

@main_bp.route('/order-history')
def order_history():
    # Kiểm tra nếu khách chưa đăng nhập thì bắt đăng nhập hoặc dùng tạm UserID = 1 để test
    user_id = current_user.MaND if current_user.is_authenticated else 1

    # Lấy danh sách đơn hàng của User này, sắp xếp đơn mới nhất lên đầu
    ds_don_hang = DonHang.query.filter_by(MaND=user_id).order_by(DonHang.NgayDat.desc()).all()
    return render_template('order_history.html', ds_don_hang=ds_don_hang)


# TRANG DANH SÁCH ĐƠN HÀNG TRÊN ADMIN
@main_bp.route('/admin/orders')
def admin_orders():
    # 1. Hứng cả 2 tham số: Trạng thái (status) và Từ khóa tìm kiếm (search_name)
    status_filter = request.args.get('status', 'all')
    search_name = request.args.get('search_name', '').strip()

    # 2. Khởi tạo câu lệnh truy vấn gốc cho bảng DonHang
    query = DonHang.query

    # Điều kiện 1: Nếu có tìm theo tên người nhận
    if search_name:
        # Lọc không phân biệt chữ hoa chữ thường (ilike)
        query = query.filter(DonHang.TenNguoiNhan.ilike(f"%{search_name}%"))

    # Điều kiện 2: Nếu có lọc theo trạng thái cụ thể
    if status_filter and status_filter != 'all':
        query = query.filter_by(TrangThai=status_filter)

    # 3. Sắp xếp đơn hàng mới nhất lên đầu và lấy tất cả kết quả
    ds_don_hang = query.order_by(DonHang.NgayDat.desc()).all()

    # 4. Truyền current_status và search_name quay lại giao diện để giữ trạng thái ô nhập
    return render_template(
        'admin/admin_orders.html',
        ds_don_hang=ds_don_hang,
        current_status=status_filter,
        search_name=search_name
    )


# XỬ LÝ CẬP NHẬT TRẠNG THÁI ĐƠN HÀNG
@main_bp.route('/admin/orders/update/<int:dh_id>', methods=['POST'])
def admin_update_order(dh_id):
    don_hang = DonHang.query.get_or_404(dh_id)
    trang_thai_moi = request.form.get('trang_thai')

    if trang_thai_moi:
        don_hang.TrangThai = trang_thai_moi
        db.session.commit()
        flash(f"Đã cập nhật trạng thái đơn hàng #{dh_id} thành '{trang_thai_moi}'!", "success")

    return redirect(url_for('main.admin_orders'))


# XEM CHI TIẾT SẢN PHẨM
@main_bp.route('/product/<int:sp_id>')
def product_detail(sp_id):
    # Tìm sản phẩm theo ID, nếu không tồn tại tự động trả về trang lỗi 404
    san_pham = SanPham.query.get_or_404(sp_id)

    # Gợi ý thêm các sản phẩm khác cùng danh mục (bỏ qua sản phẩm hiện tại)
    sp_lien_quan = SanPham.query.filter(SanPham.MaDM == san_pham.MaDM, SanPham.MaSP != sp_id).limit(4).all()

    return render_template('detail.html', san_pham=san_pham, sp_lien_quan=sp_lien_quan)


# TRANG HIỂN THỊ MÃ QR MOMO GIẢ LẬP
@main_bp.route('/momo-payment/<int:order_id>')
def momo_payment(order_id):
    don_hang = DonHang.query.get_or_404(order_id)
    return render_template('momo_pay.html', don_hang=don_hang)


# XỬ LÝ KHI KHÁCH BẤM NÚT "XÁC NHẬN ĐÃ THANH TOÁN"
@main_bp.route('/momo-callback/<int:order_id>', methods=['POST'])
def momo_callback(order_id):
    don_hang = DonHang.query.get_or_404(order_id)

    # Giả lập cập nhật trạng thái đơn hàng sau khi quét QR thành công
    don_hang.ThanhToan = "MoMo (Đã thanh toán)"
    don_hang.TrangThai = "Chờ xử lý"
    db.session.commit()

    # Xóa sạch giỏ hàng trong session (nếu chưa xóa ở bước trước)
    session['cart'] = {}
    session.modified = True

    flash("Thanh toán qua Ví MoMo thành công!", "success")
    # Trả về trang thông báo đặt hàng thành công chuẩn chỉ
    return render_template('checkout_success.html', order_id=don_hang.MaDH)

# ĐƯỜNG DẪN KHI ĐIỆN THOẠI QUÉT TRÚNG QR
@main_bp.route('/momo-scan-success')
def momo_scan_success():
    return render_template('momo_success.html')


# TÍNH NĂNG: HỦY ĐƠN HÀNG
@main_bp.route('/order/cancel/<int:order_id>', methods=['POST'])
@login_required
def cancel_order(order_id):
    don_hang = DonHang.query.get_or_404(order_id)

    # Bảo mật: Đảm bảo người dùng chỉ có thể hủy đơn của chính họ
    if don_hang.MaND != current_user.MaND:
        flash("Bạn không có quyền thực hiện thao tác này!", "error")
        return redirect(url_for('main.order_history'))  # Sửa lại đúng tên route trang lịch sử của bạn

    # Cập nhật trạng thái đơn hàng thành Hủy
    don_hang.TrangThai = "Đã hủy"
    don_hang.ThanhToan = "Đã hủy đơn"
    db.session.commit()

    flash(f"Đã hủy đơn hàng #{order_id} thành công!", "success")
    return redirect(url_for('main.order_history'))


# TÍNH NĂNG: THANH TOÁN TIẾP ĐƠN MOMO CHƯA HOÀN TẤT
@main_bp.route('/order/repay/<int:order_id>')
@login_required
def repay_order(order_id):
    don_hang = DonHang.query.get_or_404(order_id)

    # Chuyển hướng thẳng người dùng quay lại trang quét mã QR MoMo của đơn hàng đó
    return redirect(url_for('main.momo_payment', order_id=don_hang.MaDH))


# TRANG DANH SÁCH THÀNH VIÊN
@main_bp.route('/admin/users')
def admin_users():
    # Lấy toàn bộ người dùng ra, loại trừ tài khoản admin
    ds_nguoi_dung = NguoiDung.query.all()
    return render_template('admin/admin_users.html', ds_nguoi_dung=ds_nguoi_dung)


# XỬ LÝ KHÓA TÀI KHOẢN
@main_bp.route('/admin/users/lock/<int:user_id>', methods=['POST'])
def lock_user(user_id):
    user = NguoiDung.query.get_or_404(user_id)
    ly_do = request.form.get('ly_do_khoa', '').strip()

    user.IsKhoa = True
    user.LyDoKhoa = ly_do if ly_do else "Vi phạm chính sách"
    db.session.commit()

    flash(f"Đã khóa tài khoản {user.TenND} thành công!", "success")
    return redirect(url_for('main.admin_users'))


#  XỬ LÝ MỞ KHÓA TÀI KHOẢN
@main_bp.route('/admin/users/unlock/<int:user_id>', methods=['POST'])
def unlock_user(user_id):
    user = NguoiDung.query.get_or_404(user_id)

    user.IsKhoa = False
    user.LyDoKhoa = None
    db.session.commit()

    flash(f"Đã mở khóa tài khoản {user.TenND}!", "success")
    return redirect(url_for('main.admin_users'))


@main_bp.route('/change-password', methods=['GET', 'POST'])
@login_required  # Bắt buộc phải đăng nhập mới được vào trang này
def change_password():
    if request.method == 'POST':
        mat_khau_cu = request.form.get('old_password')
        mat_khau_moi = request.form.get('new_password')
        xac_nhan_mat_khau = request.form.get('confirm_password')

        # 1. Kiểm tra mật khẩu cũ nhập vào có đúng với mật khẩu trong DB không
        if not check_password_hash(current_user.MK, mat_khau_cu):
            flash("Mật khẩu cũ không chính xác!", "danger")
            return render_template('change_password.html')

        # 2. Kiểm tra mật khẩu mới và xác nhận mật khẩu có khớp nhau không
        if mat_khau_moi != xac_nhan_mat_khau:
            flash("Mật khẩu mới và xác nhận mật khẩu không trùng khớp!", "danger")
            return render_template('change_password.html')

        # 3. Kiểm tra mật khẩu mới có trùng mật khẩu cũ không (bảo mật thêm)
        if mat_khau_cu == mat_khau_moi:
            flash("Mật khẩu mới không được trùng với mật khẩu cũ!", "warning")
            return render_template('change_password.html')

        # 4. Tiến hành mã hóa mật khẩu mới và lưu vào cơ sở dữ liệu
        current_user.MK = generate_password_hash(mat_khau_moi)
        db.session.commit()

        flash("Đổi mật khẩu thành công! Vui lòng đăng nhập lại bằng mật khẩu mới.", "success")
        return redirect(url_for('main.login'))  # Đổi xong bắt đăng nhập lại cho an toàn

    return render_template('change_password.html')