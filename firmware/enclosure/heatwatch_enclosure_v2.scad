/* ====================================================================
   HEATWATCH v2 - VỎ HỘP TRẠM ĐO NÓNG BỨC IoT (NÂNG CẤP TỪ BẢN GỐC)
   Giữ nguyên 100% chuẩn kích thước đã kiểm chứng từ bản gốc:
     - OLED 0.96": 26.5x15.5mm, 4 trụ M2 nguyên vẹn (20x23mm), khe dây 16x4mm
     - ESP32 30pin: 4 trụ ốc 23x47mm, nâng cao 20mm cắm dây đực-cái thoải mái
     - SHT31: khoang cách nhiệt 34x30mm, 5 khe gió vát 45°, 4 lỗ đáy thoát nước, gờ chắn nước
     - Khung giữ Breadboard mini (88x56mm) + Khay dán ăng-ten FPC 4G (42x12mm)
     - 4 ốc nắp M3 vát chìm (countersink) + VIEW_MODE + SECTION_VIEW
   Bổ sung thêm 4 cảm biến mới:
     1. Cảm biến bụi Sharp GP2Y1010AU0F (hông phải + khay 2 ốc M3 + khe giắc 6 chân + lỗ thoát nước)
     2. Tấm cảm biến mưa 54x40mm (bệ nghiêng 15° trên mặt ngoài nắp trái + lỗ Ø8mm xỏ đầu DuPont)
     3. Ăng-ten gốm GPS ATGM336H 25x25mm (ngàm mặt trong nắp phải, tách xa lá đồng & FPC 4G)
     4. Cảm biến UV GUVA-S12SD 27x11mm (cửa sổ Ø7mm + gờ chống tràn + 2 chốt ốc M2 trước-phải nắp)
   ==================================================================== */

// --- 1. CHỌN CHẾ ĐỘ XEM & CẮT BỔ ĐÔI ---
// "exploded" (Tách lớp) | "assembled" (Lắp ráp) | "base_only" (Thân hộp) | "lid_only" (Nắp hộp)
VIEW_MODE    = "exploded";
SECTION_VIEW = false;      // Đổi thành true để cắt bổ đôi soi bên trong

// --- 2. ĐỘ MỊN LƯỚI 3D ---
$fn = 42;

// --- 3. KÍCH THƯỚC TỔNG THỂ HỘP v2 (2 Breadboard MB-102 830 lỗ QUAY DỌC ghép giữa) ---
box_length       = 195.0; // X: 195mm (SHT31 trái + 2 MB-102 quay dọc giữa + Sharp bụi phải)
box_width        = 212.0; // Y: 212mm (dài dọc theo MB-102 165mm + khoảng thoáng OLED phía trước; vẫn vừa bàn in 220x220mm)
box_height       = 68.0;  // Z: cao 68mm dư khoảng cắm dây đực-cái
wall_thick       = 2.8;
corner_radius    = 6.0;
floor_thick      = 2.8;
lid_thick        = 3.2;

// --- 4. THÔNG SỐ ỐC NẮP HỘP (M3 VÁT CHÌM) ---
screw_hole_dia   = 3.2;
screw_head_dia   = 6.2;
boss_dia         = 8.5;
boss_height      = box_height - 3.0;

// --- 5. KHUNG GIỮ 2 BREADBOARD MB-102 830 LỖ QUAY DỌC GHÉP CẠNH (110 ngang x 165 dọc) ---
bb_len           = 111.5; // Theo X: 2 cái MB-102 ghép cạnh (2 x 55mm + 1.5mm dung sai)
bb_wid           = 166.5; // Theo Y: chiều dọc 165mm + 1.5mm dung sai
bb_rail_h        = 5.0;
bb_pos_x         = 0.0;   // Chính giữa hộp (X: -55.75 .. +55.75, không đụng SHT31 hay Sharp)
bb_pos_y         = 18.0;  // Áp sát mặt sau Y+ (Y: -65.25 .. +101.25) để đầu USB-C ESP32 hướng thẳng ra vách sau!

// --- 6. KHAY DÁN ĂNG-TEN FPC 4G MẶT TRONG NẮP (42x12mm giống bản gốc) ---
fpc_antenna_len  = 42.0;
fpc_antenna_wid  = 12.0;
fpc_antenna_dep  = 1.0;

// --- 7. ESP32 30PIN CẮM CHÍNH GIỮA RÃNH 2 BREADBOARD, ĐẦU TYPE-C HƯỚNG THẲNG RA MẶT SAU ---
USE_ESP32_STANDOFFS = false; // ESP32 cắm vắt ngang qua 2 Breadboard ở X = 0
esp32_hole_x     = 23.0;
esp32_hole_y     = 47.0;
esp32_standoff_h = 20.0;
esp32_pos_x      = 0.0;   // Đúng tâm rãnh nối 2 Breadboard!
esp32_pos_y      = 75.0;
usb_z_pos        = 19.5;  // Độ cao cổng Type-C khi ESP32 cắm trên mặt Breadboard MB-102 (đáy 2.8 + BB 8.5 + chân 5 + tâm 3.2)

// --- 8. MÀN HÌNH OLED & 4 TRỤ BẮT ỐC (GIỮ NGUYÊN 100% TỪ BẢN GỐC) ---
oled_w            = 26.5;
oled_h            = 15.5;
oled_z_pos        = 36.0;
oled_hole_x       = 20.0;
oled_hole_z       = 23.0;
oled_pin_rect_w   = 16.0; // Rộng 16mm (giữ nguyên 2 trụ ốc trên tròn đầy 100%)
oled_pin_rect_h   = 4.5;  // Cao 4.5mm cho 4 chân GND/VCC/SCL/SDA cắm thoải mái
oled_pin_offset_z = 11.5;

// --- 9. KHOANG SHT31 (GIỮ NGUYÊN KIỂU BẢN GỐC + LỖ DÂY ĐỦ LỌT ĐẦU DUPONT) ---
sht_w            = 34.0;
sht_d            = 30.0;
sht_standoff_h   = 24.0;
sht_screw_hole   = 2.2;
wire_hole_dia    = 8.5;   // Mở rộng 8.5mm (kèm gờ chắn nước) để xỏ lọt đầu nhựa dây đực-cái không cần cắt
drip_dam_thick   = 1.8;

// --- 10. KHOANG CẢM BIẾN BỤI SHARP GP2Y1010AU0F (HÔNG PHẢI) ---
sharp_hole_y     = 39.0;  // 2 tai ốc M3 cách nhau 39mm
sharp_win_y      = 36.0;  // Cửa thông khí
sharp_win_z      = 20.0;
sharp_z_center   = 34.0;

// --- 11. CỔNG MẶT SAU (DC POWER & TYPE-C) ---
dc_jack_dia      = 11.5;  // Khớp đầu chuyển Domino Jack DC cái 2.1mm
dc_pos_x         = -76.0; // Góc sau-trái hoàn toàn trống (ngoài vùng 2 Breadboard)
usb_w            = 14.0;  // Rộng 14mm x cao 9mm cho mọi đầu cáp USB Type-C cắm dễ
usb_h            = 9.0;

// --- 12. CẢM BIẾN UV GUVA-S12SD (27x11mm) TRÊN NẮP ---
uv_hole_y        = 6.5;


// ====================================================================
// MODULE CẤU TRÚC HÌNH HỌC
// ====================================================================

module rounded_box_2d(l, w, r) {
    offset(r = r) square([l - 2*r, w - 2*r], center = true);
}

module rounded_box_3d(l, w, h, r) {
    linear_extrude(height = h) rounded_box_2d(l, w, r);
}

module rain_visor_right(x_wall, y_center, width_y, z_top, depth = 8.5, drop = 6.5, thick = 2.2) {
    translate([x_wall, y_center, 0])
    rotate([90, 0, 0])
    linear_extrude(height = width_y, center = true)
    polygon([
        [0, z_top],
        [depth, z_top - drop],
        [depth, z_top - drop - thick],
        [0, z_top - thick]
    ]);
}

module base_enclosure() {
    hx = box_length / 2;
    hy = box_width / 2;
    sht_center_x = -hx + wall_thick + sht_w / 2;
    sht_center_y = -hy + wall_thick + sht_d / 2;

    difference() {
        // -------------------------------------------------------------
        // PHẦN 1: KHỐI ĐẶC (VỎ HỘP + VÁCH NGĂN + TRỤ ỐC)
        // -------------------------------------------------------------
        union() {
            // A. Vỏ hộp rỗng chính bo góc
            difference() {
                rounded_box_3d(box_length, box_width, box_height, corner_radius);
                translate([0, 0, floor_thick])
                    rounded_box_3d(
                        box_length - 2*wall_thick,
                        box_width - 2*wall_thick,
                        box_height + 2.0,
                        max(1.0, corner_radius - wall_thick)
                    );
            }

            // B. 4 trụ bắt ốc M3 ở 4 góc nắp hộp
            for (x = [-1, 1]) for (y = [-1, 1]) {
                translate([
                    x * (hx - corner_radius - boss_dia/4),
                    y * (hy - corner_radius - boss_dia/4),
                    0
                ]) cylinder(h = boss_height, d = boss_dia);
            }

            // C. Khung gờ gài giữ Testboard / Bo nguồn (88x56mm)
            translate([bb_pos_x, bb_pos_y, floor_thick + bb_rail_h/2]) {
                difference() {
                    cube([bb_len + 2*wall_thick, bb_wid + 2*wall_thick, bb_rail_h], center = true);
                    cube([bb_len, bb_wid, bb_rail_h + 2.0], center = true);
                }
            }

            // D. 4 trụ bắt ốc M2 cho ESP32 (chỉ tạo khi USE_ESP32_STANDOFFS = true)
            if (USE_ESP32_STANDOFFS) {
                translate([esp32_pos_x, esp32_pos_y, floor_thick]) {
                    for (dx = [-esp32_hole_x/2, esp32_hole_x/2]) {
                        for (dy = [-esp32_hole_y/2, esp32_hole_y/2]) {
                            translate([dx, dy, 0])
                                cylinder(h = esp32_standoff_h, d = 5.2);
                        }
                    }
                }
            }

            // E. Vách ngăn cách ly nhiệt kín cho khoang SHT31 (34x30mm giống bản gốc)
            translate([sht_center_x, sht_center_y, floor_thick + (box_height - floor_thick)/2]) {
                difference() {
                    cube([sht_w, sht_d, box_height - floor_thick], center = true);
                    cube([sht_w - 2*wall_thick, sht_d - 2*wall_thick, box_height - floor_thick + 2.0], center = true);
                }
            }

            // F. 1 trụ bắt ốc M2/M2.5 cho SHT31 (giống bản gốc)
            translate([sht_center_x, sht_center_y, floor_thick])
                cylinder(h = sht_standoff_h, d = 5.0);

            // G. Gờ nhựa cổ tròn chắn nước bao quanh lỗ luồn dây SHT31
            translate([
                -hx + wall_thick + sht_w,
                sht_center_y,
                floor_thick + sht_standoff_h
            ]) rotate([0, 90, 0]) cylinder(h = drip_dam_thick, d = wire_hole_dia + 3.2, center = true);

            // H. 4 TRỤ BẮT ỐC M2 NGUYÊN VẸN ĐỒNG PHẲNG CHO OLED (20x23mm giống bản gốc)
            translate([0, -hy + wall_thick, oled_z_pos]) {
                rotate([-90, 0, 0]) {
                    for (dx = [-oled_hole_x/2, oled_hole_x/2]) {
                        for (dz = [-oled_hole_z/2, oled_hole_z/2]) {
                            translate([dx, dz, 2.0]) cylinder(h = 4.0, d = 5.0, center = true);
                        }
                    }
                }
            }

            // I. Mái che mưa 45° + Khay giữ cảm biến bụi Sharp GP2Y1010AU0F ở hông phải
            rain_visor_right(hx, -4.0, 42.0, sharp_z_center + sharp_win_z/2 + 3.5);
            // Khay kệ dưới + 2 thành dẫn + 2 trụ ốc M3 (khoét khe giắc 6 chân ở vách sau)
            translate([hx - wall_thick - 21.0, -29.0, floor_thick]) cube([21.0, 2.4, 42.0]);
            difference() {
                translate([hx - wall_thick - 21.0,  18.6, floor_thick]) cube([21.0, 2.4, 42.0]);
                translate([hx - wall_thick - 11.0,  20.0, 32.0]) cube([16.0, 8.0, 16.0], center = true);
            }
            translate([hx - wall_thick - 21.0, -29.0, 18.0]) cube([21.0, 50.0, 2.4]);
            for (sy = [-1, 1]) {
                translate([hx - wall_thick - 10.5, -4.0 + sy * (sharp_hole_y/2), 20.4])
                    cylinder(h = 4.0, d = 5.8);
            }
        }

        // -------------------------------------------------------------
        // PHẦN 2: CẮT LỖ KHOÉT, LỖ TARO ỐC & THÔNG GIÓ
        // -------------------------------------------------------------

        // 1. Lỗ taro ốc M2 cho 4 trụ ESP32 (khi bật trụ riêng)
        if (USE_ESP32_STANDOFFS) {
            translate([esp32_pos_x, esp32_pos_y, floor_thick]) {
                for (dx = [-esp32_hole_x/2, esp32_hole_x/2]) {
                    for (dy = [-esp32_hole_y/2, esp32_hole_y/2]) {
                        translate([dx, dy, -1.0])
                            cylinder(h = esp32_standoff_h + 3.0, d = 2.2);
                    }
                }
            }
        }

        // 2. Lỗ taro ốc cho trụ SHT31
        translate([sht_center_x, sht_center_y, floor_thick - 1.0])
            cylinder(h = sht_standoff_h + 3.0, d = sht_screw_hole);

        // 3. Lỗ taro ốc M3 cho 2 trụ cảm biến bụi Sharp
        for (sy = [-1, 1]) {
            translate([hx - wall_thick - 10.5, -4.0 + sy * (sharp_hole_y/2), 19.5])
                cylinder(h = 6.0, d = 2.7);
        }

        // 4. Lỗ taro ốc M3 ở 4 góc nắp
        for (x = [-1, 1]) for (y = [-1, 1]) {
            translate([
                x * (hx - corner_radius - boss_dia/4),
                y * (hy - corner_radius - boss_dia/4),
                floor_thick
            ]) cylinder(h = box_height, d = screw_hole_dia * 0.85);
        }

        // 5. OLED: Cửa sổ 26.5x15.5 + 4 lỗ ốc 20x23 + Khe luồn 4 chân 16x4.5mm (giống hệt bản gốc)
        translate([0, -hy - 1.0, oled_z_pos]) {
            rotate([90, 0, 0]) {
                cube([oled_w, oled_h, wall_thick + 4.0], center = true);
                for (dx = [-oled_hole_x/2, oled_hole_x/2]) {
                    for (dz = [-oled_hole_z/2, oled_hole_z/2]) {
                        translate([dx, dz, 0]) cylinder(h = wall_thick + 8.0, d = 2.2, center = true);
                    }
                }
                translate([0, oled_pin_offset_z, 0])
                    cube([oled_pin_rect_w, oled_pin_rect_h, wall_thick + 8.0], center = true);
            }
        }

        // 6. KHE THÔNG GIÓ SHT31 MẶT TRÁI VÁT CHÉO 45° (GIỐNG HỆT BẢN GỐC)
        for (i = [-2 : 2]) {
            translate([
                -hx,
                -hy + wall_thick + sht_d/2 + (i * 5.0),
                oled_z_pos + 2.0
            ]) rotate([0, 45, 0]) cube([10.0, 3.0, 12.0], center = true);
        }

        // 7. 4 LỖ HÚT GIÓ / THOÁT NƯỚC ĐÁY KHOANG SHT31 (giống bản gốc, mở rộng Ø4mm thoát nước nhanh)
        for (jx = [-1, 1]) for (jy = [-1, 1]) {
            translate([
                sht_center_x + (jx * 6.5),
                sht_center_y + (jy * 6.5),
                -1.0
            ]) cylinder(h = floor_thick + 4.0, d = 4.0);
        }

        // 8. LỖ LUỒN DÂY TÍN HIỆU SHT31 (Ø8.5mm xỏ lọt đầu dây đực-cái)
        translate([
            -hx + wall_thick + sht_w,
            sht_center_y,
            floor_thick + sht_standoff_h
        ]) rotate([0, 90, 0]) cylinder(h = wall_thick + 6.0, d = wire_hole_dia, center = true);

        // 9. CỬA THÔNG GIÓ CẢM BIẾN BỤI SHARP HÔNG PHẢI + 2 LỖ THOÁT NƯỚC ĐÁY
        translate([hx, -4.0, sharp_z_center])
            cube([wall_thick * 3, sharp_win_y, sharp_win_z], center = true);
        for (dy = [-14.0, 6.0]) {
            translate([hx - wall_thick - 10.5, dy, -1.0])
                cylinder(h = floor_thick + 4.0, d = 4.5);
        }

        // 10. CỔNG MẶT SAU: Jack nguồn DC (góc trái) & USB Type-C (chính giữa rãnh 2 Breadboard)
        translate([dc_pos_x, hy + 1.0, 20.0])
            rotate([90, 0, 0])
            cylinder(h = wall_thick + 4.0, d = dc_jack_dia, center = true);

        translate([
            esp32_pos_x,
            hy + 1.0,
            USE_ESP32_STANDOFFS ? (floor_thick + esp32_standoff_h + 3.2) : usb_z_pos
        ]) rotate([90, 0, 0]) cube([usb_w, usb_h, wall_thick + 4.0], center = true);
    }
}

// ====================================================================
// NẮP HỘP: Ăng-ten FPC 4G + Bệ cảm biến mưa 15° + Ngàm GPS + Cửa sổ UV
// ====================================================================
module top_lid() {
    hx = box_length / 2;
    hy = box_width / 2;

    // Bệ nghiêng 15° cho tấm cảm biến mưa (54x40mm) ở nửa trái mặt trên nắp
    rw = 58.0;
    rd = 44.0;
    rx = -42.0;
    ry = -2.0;
    rise = rd * tan(15.0);

    difference() {
        union() {
            // Tấm nắp chính + gờ ngàm kín mặt dưới (giống bản gốc)
            rounded_box_3d(box_length, box_width, lid_thick, corner_radius);
            translate([0, 0, -2.0]) {
                difference() {
                    rounded_box_3d(
                        box_length - 2*wall_thick - 0.4,
                        box_width - 2*wall_thick - 0.4,
                        2.0,
                        max(1.0, corner_radius - wall_thick)
                    );
                    translate([0, 0, -0.5])
                        rounded_box_3d(
                            box_length - 4*wall_thick,
                            box_width - 4*wall_thick,
                            3.0,
                            max(1.0, corner_radius - 2*wall_thick)
                        );
                }
            }

            // Bệ nghiêng 15° gắn tấm cảm biến mưa 54x40mm
            translate([rx - rw/2, ry - rd/2, lid_thick])
            rotate([90, 0, 90])
            linear_extrude(height = rw)
            polygon([[0, 0], [rd, 0], [rd, 2.0 + rise], [0, 2.0]]);

            // Gờ chặn 3 cạnh giữ tấm cảm biến mưa
            for (sx = [-1, 1]) {
                translate([rx + sx*(rw/2 - 1.0) - 1.0, ry - rd/2, lid_thick])
                rotate([90, 0, 90])
                linear_extrude(height = 2.0)
                polygon([[0, 2.0], [rd, 2.0 + rise], [rd, 4.5 + rise], [0, 4.5]]);
            }
            translate([rx, ry + rd/2 - 1.0, lid_thick + 2.0 + rise + 1.25])
                cube([rw, 2.0, 2.5], center = true);

            // Ngàm giữ ăng-ten gốm GPS ATGM336H (25x25mm -> lọt lòng 26.4x26.4mm) ở nửa phải-sau mặt trong
            gx = 38.0;
            gy = 14.0;
            gps_in = 26.4;
            gps_w  = 2.2;
            gps_h  = 6.5;
            difference() {
                translate([gx, gy, -gps_h/2])
                    cube([gps_in + 2*gps_w, gps_in + 2*gps_w, gps_h], center = true);
                translate([gx, gy, -gps_h/2 - 0.5])
                    cube([gps_in, gps_in, gps_h + 1.0], center = true);
                translate([gx, gy + gps_in/2 + gps_w/2, -gps_h/2])
                    cube([8.0, gps_w + 2.0, gps_h + 1.0], center = true);
            }

            // Cảm biến UV GUVA-S12SD (27x11mm) ở góc trước-phải nắp
            // 1) Gờ tròn chống tràn nước trên mặt ngoài nắp
            translate([40.0, -28.0, lid_thick])
                cylinder(h = 2.0, d = 11.0);
            // 2) Khung giữ bo GUVA-S12SD (28x12mm) mặt trong nắp + 2 chốt vít M2
            difference() {
                translate([35.0, -28.0, -3.5])
                    cube([32.0, 16.0, 7.0], center = true);
                translate([35.0, -28.0, -4.0])
                    cube([28.0, 12.0, 8.0], center = true);
                translate([19.0, -28.0, -4.0])
                    cube([6.0, 12.0, 9.0], center = true);
            }
            for (sy = [-1, 1]) {
                translate([46.0, -28.0 + sy*(uv_hole_y/2), -4.5])
                difference() {
                    cylinder(h = 4.5, d = 3.8);
                    translate([0, 0, -0.2]) cylinder(h = 4.9, d = 1.8);
                }
            }
        }

        // Lỗ vít M3 vát chìm ở 4 góc nắp (giống hệt bản gốc)
        for (x = [-1, 1]) for (y = [-1, 1]) {
            translate([
                x * (hx - corner_radius - boss_dia/4),
                y * (hy - corner_radius - boss_dia/4),
                -3.0
            ]) {
                cylinder(h = lid_thick + 6.0, d = screw_hole_dia);
                translate([0, 0, lid_thick + 3.0 - 1.8])
                    cylinder(h = 2.5, d1 = screw_hole_dia, d2 = screw_head_dia);
            }
        }

        // Khay dán ăng-ten FPC 4G mặt dưới nắp (42x12mm, đặt giữa-sau tránh GPS và mưa)
        translate([0, 34.0, -1.0])
            cube([fpc_antenna_len, fpc_antenna_wid, fpc_antenna_dep + 1.0], center = true);

        // Lỗ Ø8mm luồn nguyên 2 đầu dây DuPont cảm biến mưa (bắn keo nến bít kín từ mặt trong)
        translate([rx, ry + rd/2 - 5.0, -1.0])
            cylinder(h = lid_thick + rise + 10.0, d = 8.0);

        // Cửa sổ Ø7mm nhận tia UV xuyên nắp cho GUVA-S12SD
        translate([40.0, -28.0, -1.0])
            cylinder(h = lid_thick + 4.0, d = 7.0);
    }
}

module final_base() {
    if (SECTION_VIEW) {
        difference() {
            base_enclosure();
            translate([0, -box_width/2, box_height/2])
                cube([box_length + 20, box_width, box_height + 20], center = true);
        }
    } else {
        base_enclosure();
    }
}

// ====================================================================
// ĐIỀU HƯỚNG HIỂN THỊ (GIỐNG BẢN GỐC)
// ====================================================================
if (VIEW_MODE == "base_only") {
    color([0.75, 0.88, 0.95]) final_base();
}
else if (VIEW_MODE == "lid_only") {
    color([0.95, 0.55, 0.20]) top_lid();
}
else if (VIEW_MODE == "assembled") {
    color([0.75, 0.88, 0.95]) final_base();
    color([0.95, 0.55, 0.20]) translate([0, 0, box_height]) top_lid();
}
else if (VIEW_MODE == "exploded") {
    color([0.75, 0.88, 0.95]) final_base();
    color([0.95, 0.55, 0.20]) translate([0, 0, box_height + 40]) top_lid();
}
