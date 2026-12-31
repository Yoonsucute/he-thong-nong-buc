# Hướng dẫn cho Claude

## Bắt đầu mỗi phiên làm việc
1. Đọc [TIEN_DO_DU_AN.md](TIEN_DO_DU_AN.md) trước tiên.
2. Báo ngắn gọn cho người dùng những mục còn `[ ]` (chưa làm).
3. Làm tiếp các mục chưa xong theo "Thứ tự ưu tiên đề xuất" trong file, trừ khi người dùng giao việc khác.
4. Làm xong mục nào thì đổi `[ ]` thành `[x]` và cập nhật ngày ở đầu file. Phát sinh việc mới thì thêm vào đúng nhóm.

Những mục cần người dùng tự làm hoặc quyết định (mã bí mật Telegram/Zalo, máy Mac cho iOS, xóa dữ liệu MySQL, triển khai máy chủ, đổi broker MQTT, commit) thì hỏi trước, không tự làm.

## Ghi chú kỹ thuật
- Trả lời người dùng bằng tiếng Việt.
- Test backend: `python -m unittest backend.test_weather backend.test_app backend.test_rain_routes backend.test_admin_auth backend.test_virtual_devices backend.test_virtual_acceptance backend.test_voice_assistant backend.test_voice_corpus backend.test_navigation backend.test_notify_links backend.test_cloud_voice backend.test_station_names backend.test_assistant_examples backend.test_assistant_business backend.test_real_data backend.test_heat_levels backend.test_accounts backend.test_gemini_assistant backend.test_support backend.test_app_updates backend.test_live_transcription backend.test_ngrok_tunnel`
- Nghiệp vụ trợ lý (việc được làm, khi nào hỏi lại, khi nào từ chối) ghi trong [NGHIEP_VU_TRO_LY.md](NGHIEP_VU_TRO_LY.md); sửa quy tắc thì thêm câu mẫu vào `backend/assistant_examples.py`.
- Flutter: `flutter analyze`. Test và build qua `tool/check_flutter.ps1` (đường dẫn có dấu `'` làm Flutter lỗi).
- Không tự dừng tiến trình Flask của người dùng; nhắc họ khởi động lại khi sửa backend.
