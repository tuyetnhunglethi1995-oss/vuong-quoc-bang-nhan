VƯƠNG QUỐC BẢNG NHÂN - BẢN TRIỂN KHAI TRỰC TUYẾN THỬ NGHIỆM

1. Giải nén. Tải cả 5 tệp trong thư mục này lên thư mục gốc của một kho GitHub riêng tư (Private). Không tải nguyên file ZIP lên GitHub.
2. Vào https://dashboard.render.com/ > New > Blueprint > Connect kho GitHub vừa tạo. Nhánh main, Blueprint Path render.yaml. Kiểm tra chỉ có 1 Web Service, gói Free, khu vực Singapore. Deploy Blueprint.
3. Khi dịch vụ Live, mở URL HTTPS thực tế Render cấp. Không mở file index.html trực tiếp. Chọn Chơi cùng bạn > Tạo phòng. Học sinh dùng link chung, biệt danh và mã 6 số hoặc quét QR. Không cần dùng chung Wi-Fi, Python hay MacBook của giáo viên.
4. Mật khẩu giáo viên là VQB_ADMIN_PIN trong Environment của dịch vụ Render, được tạo tự động. Không chia sẻ mật khẩu hay đưa lên GitHub.

Nếu triển khai thủ công Web Service: Python; Build Command: pip install -r requirements.txt; Start Command: python server.py; Health Check: /healthz; Instance Type: Free; Region: Singapore. Đặt VQB_ADMIN_PIN là bí mật ngẫu nhiên ít nhất 16 ký tự trong Environment.

Bản thử nghiệm: gói Free có thể ngủ sau 15 phút không sử dụng; khởi động lại làm mất phòng đang chơi và các thay đổi danh mục trò chơi lưu ở máy chủ. Lịch sử cá nhân lưu trong trình duyệt. Không yêu cầu tên thật. Link truy cập công khai với bất kỳ ai có link; nên chỉ chia sẻ nhóm phụ huynh. Cần thử chơi thật bằng 2 thiết bị khác mạng trước khi gửi cả lớp. Không đăng ký gói trả phí nếu chưa đồng ý.
