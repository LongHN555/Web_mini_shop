import hmac, hashlib, json, requests
from flask import Blueprint, redirect, request, jsonify
from app.models import db, DonHang, GiaoDich

momo_bp = Blueprint('momo', __name__)


@momo_bp.route('/momo/payment/<int:order_id>')
def payment(order_id):
    order = DonHang.query.get_or_404(order_id)

    # Các tham số cấu hình tài khoản thử nghiệm MoMo
    endpoint = "https://test-payment.momo.vn/v2/gateway/api/create"
    partner_code = "MOMOBKUN20260315"
    access_key = "klm83271903821ak"
    secret_key = "at62819301827419aslkfjha"

    order_info = f"Thanh toan don hang #{order.MaDH}"
    amount = str(int(order.TongTien))
    order_id_string = f"DH-{order.MaDH}"
    redirect_url = "http://127.0.0.1:5000/"  # Xong quay về trang chủ
    ipn_url = "http://127.0.0.1:5000/momo/webhook"  # Đường dẫn nhận kết quả ngầm

    # Xếp chuỗi thô để tạo chữ ký bảo mật theo quy tắc MoMo
    raw_signature = f"accessKey={access_key}&amount={amount}&extraData=&ipnUrl={ipn_url}&orderId={order_id_string}&orderInfo={order_info}&partnerCode={partner_code}&redirectUrl={redirect_url}&requestId={order_id_string}&requestType=captureWallet"

    signature = hmac.new(secret_key.encode('utf-8'), raw_signature.encode('utf-8'), hashlib.sha256).hexdigest()

    payload = {
        "partnerCode": partner_code, "partnerName": "Test", "storeId": "Test",
        "requestId": order_id_string, "amount": amount, "orderId": order_id_string,
        "orderInfo": order_info, "redirectUrl": redirect_url, "ipnUrl": ipn_url,
        "lang": "vi", "extraData": "", "requestType": "captureWallet", "signature": signature
    }

    headers = {'Content-Type': 'application/json; charset=UTF-8'}
    response = requests.post(endpoint, data=json.dumps(payload), headers=headers)
    res_json = response.json()

    if res_json.get('resultCode') == 0:
        return redirect(res_json.get('payUrl'))  # Đẩy khách sang trang quét mã MoMo
    return f"Lỗi gọi cổng MoMo: {res_json.get('message')}"


@momo_bp.route('/momo/webhook', methods=['POST'])
def momo_webhook():
    """MoMo sẽ tự động gọi ngầm vào hàm này để trả kết quả"""
    data = request.json
    if not data:
        return jsonify({"message": "Không nhận được dữ liệu"}), 400

    result_code = data.get('resultCode')  # 0 là thành công
    order_id_momo = data.get('orderId')  # Chuỗi dạng "DH-MãDH"

    try:
        # Tách chuỗi "DH-5" để lấy lại con số 5 (MaDH)
        order_id = int(order_id_momo.split('-')[1])
    except:
        return jsonify({"message": "Mã đơn hàng lỗi"}), 400

    # Nếu thành công, cập nhật Database
    if result_code == 0:
        don_hang = DonHang.query.get(order_id)
        if don_hang:
            don_hang.TrangThai = 'Đã thanh toán qua MoMo'

            # Lưu lịch sử vào bảng GiaoDich
            new_gd = GiaoDich(
                MaGD=str(data.get('transId')),
                MaDH=order_id,
                KetQua="Thành công",
                ThongBao=data.get('message')
            )
            db.session.add(new_gd)
            db.session.commit()

    return jsonify({"status": "Success"}), 200