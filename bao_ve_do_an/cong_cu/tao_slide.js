// Dựng bao_ve_do_an/Bao_Cao_Bao_Ve_Do_An.pptx (29 slide) bằng pptxgenjs.
// Chạy: node bao_ve_do_an/cong_cu/tao_slide.js
// Mọi số liệu lấy từ mã nguồn, MySQL và cong_cu/ket_qua_danh_gia.json (xem danh_gia_lai.py).
const path = require("path");
const pptxgen = require("pptxgenjs");
const React = require("react");
const RDS = require("react-dom/server");
const sharp = require("sharp");
const fa = require("react-icons/fa6");
const { applyTheme } = require("./apply_theme.js");

const ROOT = path.resolve(__dirname, "..");
const A = (f) => path.join(ROOT, "anh", f);
const BD = (f) => path.join(ROOT, "bieu_do", f);
const CT = (f) => path.join(ROOT, "cong_thuc", f);
const LK = (f) => path.join(ROOT, "..", "firmware", "so_do_chan", "hinh_linh_kien", f);
const OUT = path.join(ROOT, "Bao_Cao_Bao_Ve_Do_An.pptx");
const SIZES = require(path.join(ROOT, "cong_thuc", "kich_thuoc.json"));

const NAVY = "0D2545", BLUE = "0F5696", TEAL = "176B87", ORANGE = "EA620E", BG = "F4F8FC";
const WHITE = "FFFFFF", INK = "1E2B3A", MUTED = "566679", LINE = "D3DEEA";
const LBLUE = "E4EEF8", LTEAL = "E2F0F2", LOR = "FDEDE1", GREEN = "2E9E6A", AMBER = "E2A21B", RED = "C8372D";
const SOFT = "A9C6E4"; // chữ phụ trên nền tối
const HEAD = "Cambria", BODY = "Calibri", MONO = "Courier New";

const THEME = {
  name: "HeatWatch",
  headFontFace: HEAD,
  bodyFontFace: BODY,
  colors: {
    dk1: NAVY, lt1: WHITE, dk2: BLUE, lt2: BG,
    accent1: BLUE, accent2: TEAL, accent3: ORANGE, accent4: GREEN, accent5: RED, accent6: AMBER,
    hlink: BLUE, folHlink: TEAL,
  },
};

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.333 x 7.5 in
pres.theme = { headFontFace: HEAD, bodyFontFace: BODY };
pres.author = "Lê Đức Tiến";
pres.title = "Bảo vệ đồ án tốt nghiệp – HeatWatch";
const S = pres.shapes;

// ---------- Layout ----------
pres.defineSlideMaster({
  title: "NOI_DUNG",
  background: { color: BG },
  objects: [
    { placeholder: { options: { name: "tag", type: "body", x: 0.6, y: 0.26, w: 9, h: 0.3, fontFace: BODY, fontSize: 11, bold: true, color: ORANGE, charSpacing: 2, margin: 0, valign: "middle" }, text: "" } },
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.56, w: 12.13, h: 0.66, fontFace: HEAD, fontSize: 26, bold: true, color: NAVY, margin: 0, valign: "middle", align: "left" }, text: "" } },
    { line: { x: 0.6, y: 6.98, w: 12.13, h: 0, line: { color: LINE, width: 0.75 } } },
    { text: { text: "Lê Đức Tiến · D22CNTT03 · Hệ thống dự báo chỉ số nóng bức bằng học sâu kết hợp IoT", options: { x: 0.6, y: 7.04, w: 9, h: 0.28, fontFace: BODY, fontSize: 9.5, color: MUTED, margin: 0, valign: "middle" } } },
  ],
  slideNumber: { x: 12.03, y: 7.04, w: 0.7, h: 0.28, fontFace: BODY, fontSize: 10, bold: true, color: NAVY, align: "right" },
});
pres.defineSlideMaster({ title: "NEN_TOI", background: { color: NAVY }, objects: [] });

// ---------- Tiện ích ----------
const iconCache = {};
async function icon(name, color) {
  const key = name + color;
  if (!iconCache[key]) {
    const svg = RDS.renderToStaticMarkup(React.createElement(fa[name], { color: "#" + color, size: "256" }));
    const buf = await sharp(Buffer.from(svg)).png().toBuffer();
    iconCache[key] = "image/png;base64," + buf.toString("base64");
  }
  return iconCache[key];
}
const shadow = () => ({ type: "outer", color: "000000", blur: 6, offset: 1.5, angle: 90, opacity: 0.12 });

// Không cho xuống dòng giữa số và đơn vị, giữa dấu so sánh và số.
function nb(t) {
  return t.replace(/(\d) (°C|°F|%|s\b|h\b|km|giờ|phút|byte|mV|µs|ms|V\b|mẫu|bản ghi)/g, "$1\u00A0$2")
    .replace(/([≤≥<>≈]) (?=[\d−-])/g, "$1\u00A0").replace(/HTTP (\d)/g, "HTTP\u00A0$1").replace(/(lr|ε) = /g, "$1\u00A0=\u00A0");
}
// "T_F", "HI_S", "x_min" -> chữ sau dấu _ thành chỉ số dưới.
function sub(str, base = {}) {
  const out = [];
  const re = /([A-Za-z])_([A-Za-zε]+)/g;
  let last = 0, m;
  while ((m = re.exec(str))) {
    if (m.index > last) out.push({ text: str.slice(last, m.index), options: { ...base } });
    out.push({ text: m[1], options: { ...base } });
    out.push({ text: m[2], options: { ...base, subscript: true } });
    last = re.lastIndex;
  }
  if (last < str.length) out.push({ text: str.slice(last), options: { ...base } });
  return out;
}
function T(s, text, x, y, w, h, o = {}) {
  text = typeof text === "string" ? nb(text) : text.map((r) => ({ ...r, text: nb(r.text) }));
  s.addText(text, { x, y, w, h, isTextBox: true, margin: 0, fontFace: BODY, fontSize: 12, color: INK, valign: "top", ...o });
}
function card(s, x, y, w, h, o = {}) {
  s.addShape(S.ROUNDED_RECTANGLE, {
    x, y, w, h, rectRadius: o.r ?? 0.08,
    fill: { color: o.fill || WHITE }, line: { color: o.line || LINE, width: o.lw ?? 0.75 },
    shadow: o.flat ? undefined : shadow(),
  });
}
function rect(s, x, y, w, h, fill, o = {}) {
  s.addShape(o.round ? S.ROUNDED_RECTANGLE : S.RECTANGLE, {
    x, y, w, h, fill: { color: fill }, line: { color: o.line || fill, width: o.lw ?? 0.75 },
    ...(o.round ? { rectRadius: o.round } : {}),
  });
}
async function badge(s, name, x, y, d, bg, fg = WHITE) {
  s.addShape(S.OVAL, { x, y, w: d, h: d, fill: { color: bg }, line: { color: bg, width: 0.5 } });
  s.addImage({ data: await icon(name, fg), x: x + d * 0.24, y: y + d * 0.24, w: d * 0.52, h: d * 0.52 });
}
function num(s, n, x, y, d, bg, o = {}) {
  s.addShape(S.OVAL, { x, y, w: d, h: d, fill: { color: bg }, line: { color: o.line || bg, width: o.lw ?? 0.5 } });
  T(s, String(n), x, y, d, d, { align: "center", valign: "middle", bold: true, color: o.color || WHITE, fontSize: o.size || 12 });
}
function arrow(s, x1, y1, x2, y2, color = MUTED, o = {}) {
  s.addShape(S.LINE, {
    x: Math.min(x1, x2), y: Math.min(y1, y2), w: Math.abs(x2 - x1), h: Math.abs(y2 - y1),
    flipH: x2 < x1, flipV: y2 < y1,
    line: { color, width: o.width ?? 1.5, endArrowType: o.noEnd ? undefined : "triangle", beginArrowType: o.both ? "triangle" : undefined, dashType: o.dash },
  });
}
// Ảnh giữ đúng tỉ lệ, đặt vừa trong khung (x, y, w, h), căn giữa.
function fitImage(s, file, pw, ph, x, y, w, h, o = {}) {
  const r = pw / ph;
  let iw = w, ih = w / r;
  if (ih > h) { ih = h; iw = h * r; }
  const ix = x + (w - iw) / 2, iy = o.top ? y : y + (h - ih) / 2;
  if (o.frame) s.addShape(S.RECTANGLE, { x: ix - 0.03, y: iy - 0.03, w: iw + 0.06, h: ih + 0.06, fill: { color: o.frame }, line: { color: o.frame, width: 0.5 }, shadow: shadow() });
  s.addImage({ path: file, x: ix, y: iy, w: iw, h: ih });
  return { x: ix, y: iy, w: iw, h: ih };
}
// Công thức: ảnh PNG 300 dpi, phóng theo hệ số k (1 = cỡ chữ 30 pt).
function formula(s, name, x, y, k) {
  const sz = SIZES[name];
  const w = (sz.w / 300) * k, h = (sz.h / 300) * k;
  s.addImage({ path: CT(name + ".png"), x, y, w, h });
  return { w, h };
}
function content(title, tag, section) {
  const s = pres.addSlide({ masterName: "NOI_DUNG", sectionTitle: section });
  s.addText(tag, { placeholder: "tag" });
  s.addText(title, { placeholder: "title" });
  return s;
}
const bullets = (items, o = {}) => items.map((t, i) => ({
  text: t, options: { bullet: { indent: o.indent ?? 14 }, breakLine: i < items.length - 1, paraSpaceAfter: o.gap ?? 5 },
}));

const SEC = ["Mở đầu", "Thiết kế hệ thống", "Mô hình học sâu", "Ứng dụng", "Kết quả và kết luận"];

async function build() {
  // ===== 1. Trang bìa =====
  pres.addSection({ title: SEC[0] });
  let s = pres.addSlide({ masterName: "NEN_TOI", sectionTitle: SEC[0] });
  s.addShape(S.OVAL, { x: 8.2, y: 0.5, w: 6.4, h: 6.4, fill: { color: TEAL, transparency: 82 }, line: { color: TEAL, transparency: 60, width: 1 } });
  T(s, "BẢO VỆ ĐỒ ÁN TỐT NGHIỆP", 0.75, 0.8, 7.6, 0.4, { fontSize: 14, bold: true, color: ORANGE, charSpacing: 3 });
  T(s, "XÂY DỰNG HỆ THỐNG DỰ BÁO CHỈ SỐ NÓNG BỨC BẰNG PHƯƠNG PHÁP HỌC SÂU KẾT HỢP IoT", 0.75, 1.3, 7.7, 2.2,
    { fontFace: HEAD, fontSize: 31, bold: true, color: WHITE, valign: "top", lineSpacingMultiple: 1.05 });
  rect(s, 0.75, 3.72, 1.3, 0.06, ORANGE);
  const info = [["Sinh viên thực hiện", "Lê Đức Tiến"], ["MSSV", "2224802010896"], ["Lớp", "D22CNTT03"], ["Giảng viên hướng dẫn", "ThS. Trần Nhật Nam"]];
  info.forEach(([k, v], i) => {
    T(s, k, 0.75, 4.05 + i * 0.48, 2.7, 0.4, { fontSize: 13, color: SOFT, valign: "middle" });
    T(s, v, 3.45, 4.05 + i * 0.48, 4.9, 0.4, { fontSize: 16, bold: true, color: WHITE, valign: "middle" });
  });
  T(s, "Tháng 12/2026", 0.75, 6.6, 4, 0.35, { fontSize: 12, color: SOFT });
  fitImage(s, A("app_ban_do.png"), 1030, 2230, 8.7, 1.5, 2.4, 5.0, { frame: "1B3A63" });
  fitImage(s, A("app_mo_dau.png"), 1030, 2230, 10.15, 0.85, 2.75, 5.95, { frame: "24507F" });
  s.addNotes("Kính chào Hội đồng. Em là Lê Đức Tiến, lớp D22CNTT03. Đề tài của em là xây dựng hệ thống dự báo chỉ số nóng bức bằng phương pháp học sâu kết hợp IoT, dưới sự hướng dẫn của ThS. Trần Nhật Nam. Sản phẩm có tên HeatWatch, gồm trạm đo ESP32, máy chủ, website và ứng dụng di động.");

  // ===== 2. Bối cảnh =====
  s = content("1. Bối cảnh và lý do chọn đề tài", "MỞ ĐẦU", SEC[0]);
  const ctx = [
    ["FaSun", "Nắng nóng kết hợp độ ẩm cao", "Làm tăng cảm giác nóng bức, ảnh hưởng trực tiếp đến sức khỏe con người."],
    ["FaTrafficLight", "Khu vực đèn tín hiệu giao thông", "Người tham gia giao thông phải dừng chờ ngoài trời, tiếp xúc trực tiếp với nắng nóng."],
    ["FaTemperatureHigh", "Nhiệt độ chưa phản ánh đủ mức nóng cảm nhận", "Cần kết hợp nhiệt độ và độ ẩm để tính Chỉ số nóng bức (Heat Index)."],
    ["FaCloudSun", "Ứng dụng thời tiết phổ thông có phạm vi rộng", "Chưa phản ánh vi khí hậu tại từng điểm đo cụ thể."],
    ["FaBrain", "Hướng giải quyết: IoT kết hợp học sâu LSTM", "Đo tại chỗ, dự báo chỉ số nóng bức, cung cấp qua Website và ứng dụng di động."],
  ];
  for (let i = 0; i < ctx.length; i++) {
    const y = 1.5 + i * 1.04;
    await badge(s, ctx[i][0], 0.6, y + 0.08, 0.66, i === 4 ? ORANGE : (i % 2 ? TEAL : BLUE));
    T(s, ctx[i][1], 1.5, y, 6.4, 0.38, { fontSize: 15.5, bold: true, color: NAVY, valign: "middle" });
    T(s, ctx[i][2], 1.5, y + 0.4, 6.4, 0.5, { fontSize: 12.5, color: MUTED });
  }
  card(s, 8.3, 1.5, 4.43, 5.25, { fill: NAVY, line: NAVY });
  rect(s, 8.7, 1.85, 0.78, 2.0, "081629", { round: 0.12 });
  [RED, AMBER, GREEN].forEach((c, i) => s.addShape(S.OVAL, { x: 8.84, y: 1.98 + i * 0.62, w: 0.5, h: 0.5, fill: { color: c }, line: { color: c } }));
  T(s, "Điểm đặt trạm đo", 9.7, 1.9, 2.85, 0.4, { fontSize: 15, bold: true, color: WHITE });
  T(s, "Khu vực đèn tín hiệu giao thông, nơi người đi đường phải dừng chờ dưới nắng.", 9.7, 2.35, 2.85, 1.3, { fontSize: 12.5, color: "D6E4F2" });
  s.addShape(S.LINE, { x: 8.6, y: 4.08, w: 3.83, h: 0, line: { color: "2C4A70", width: 1 } });
  T(s, "Ví dụ tính bằng công thức Heat Index của hệ thống", 8.6, 4.2, 3.9, 0.32, { fontSize: 11, color: SOFT });
  [["32 °C", "Nhiệt độ", 8.6], ["70 %", "Độ ẩm", 9.78]].forEach(([v, k, x]) => {
    rect(s, x, 4.62, 1.08, 0.88, "16365E", { round: 0.08 });
    T(s, v, x, 4.68, 1.08, 0.45, { fontSize: 18, bold: true, color: WHITE, align: "center" });
    T(s, k, x, 5.12, 1.08, 0.3, { fontSize: 10.5, color: SOFT, align: "center" });
  });
  arrow(s, 10.95, 5.06, 11.3, 5.06, SOFT);
  T(s, "40,4 °C", 11.33, 4.66, 1.32, 0.48, { fontSize: 21, bold: true, color: ORANGE, align: "center" });
  T(s, "cảm nhận", 11.33, 5.12, 1.32, 0.3, { fontSize: 10.5, color: SOFT, align: "center" });
  T(s, "Cao hơn nhiệt độ đo 8,4 °C, thuộc mức «Rất thận trọng» (32–41 °C) theo thang NOAA dùng trong hệ thống.", 8.6, 5.72, 3.9, 0.85, { fontSize: 11.5, color: "D6E4F2" });
  s.addNotes("Có năm lý do. Nắng nóng cộng độ ẩm cao làm cơ thể cảm thấy nóng hơn nhiệt độ thật. Tại các nút giao có đèn tín hiệu, người đi đường phải dừng chờ dưới nắng. Nhiệt độ một mình chưa đủ, nên em dùng chỉ số nóng bức kết hợp nhiệt độ và độ ẩm. Ví dụ 32 độ và độ ẩm 70 phần trăm thì chỉ số nóng bức là 40,4 độ, thuộc mức Rất thận trọng theo thang NOAA. Các ứng dụng thời tiết phổ thông chỉ cho số liệu vùng rộng, nên em kết hợp IoT đo tại chỗ với mô hình LSTM để dự báo.");

  // ===== 3. Nội dung nghiên cứu =====
  s = content("2. Nội dung nghiên cứu", "MỞ ĐẦU", SEC[0]);
  const nd = [
    ["01", "FaMicrochip", "Thiết bị IoT thu thập dữ liệu", "Đo nhiệt độ, độ ẩm (mở rộng mưa, bụi mịn, GPS) theo thời gian thực tại khu vực đèn tín hiệu giao thông."],
    ["02", "FaTemperatureHigh", "Tính chỉ số nóng bức tại chỗ", "Tính Heat Index, xác định mức cảnh báo và hiển thị trực tiếp trên màn hình OLED của thiết bị."],
    ["03", "FaTowerCell", "Truyền, lưu trữ và dự báo", "Gửi qua 4G/MQTT, lưu MySQL, huấn luyện LSTM dự báo từng giờ trong 5 giờ tiếp theo."],
    ["04", "FaDesktop", "Website công khai và quản trị", "Quản lý thiết bị, theo dõi số đo, biểu đồ, dự báo và cảnh báo."],
    ["05", "FaMobileScreen", "Ứng dụng di động Flutter", "Danh sách, bản đồ điểm đo, chỉ số nóng bức, dự báo, cảnh báo; mở rộng tìm đường, dẫn đường, trợ lý giọng nói."],
    ["06", "FaChartLine", "Đánh giá và kiểm thử", "MAE, RMSE, R² và tỷ lệ |sai số| ≤ 1 °C trên tập kiểm tra độc lập; kiểm thử toàn bộ quy trình."],
  ];
  for (let i = 0; i < 6; i++) {
    const x = 0.6 + (i % 3) * 4.115, y = 1.45 + Math.floor(i / 3) * 2.43, w = 3.9, h = 2.25;
    card(s, x, y, w, h);
    T(s, nd[i][0], x + 0.25, y + 0.18, 1.0, 0.55, { fontFace: HEAD, fontSize: 28, bold: true, color: ORANGE });
    await badge(s, nd[i][1], x + w - 0.83, y + 0.2, 0.58, LBLUE, BLUE);
    T(s, nd[i][2], x + 0.25, y + 0.85, w - 0.5, 0.36, { fontSize: 14.5, bold: true, color: NAVY });
    T(s, nd[i][3], x + 0.25, y + 1.25, w - 0.5, 0.9, { fontSize: 12, color: MUTED });
  }
  rect(s, 0.6, 6.33, 12.13, 0.46, LOR, { round: 0.06 });
  T(s, [
    { text: "Phần mở rộng đã hoàn thiện:  ", options: { bold: true, color: ORANGE } },
    { text: "tìm đường tránh nóng · dẫn đường từng bước · trợ lý giọng nói Gemini · tài khoản & cảnh báo Telegram/Zalo", options: { color: NAVY } },
  ], 0.85, 6.33, 11.7, 0.46, { fontSize: 12.2, valign: "middle" });
  s.addNotes("Đề tài có sáu nội dung, từ 01 đến 06: thiết bị thu thập, tính chỉ số nóng bức trên thiết bị, truyền và lưu trữ cùng mô hình dự báo, website, ứng dụng di động và cuối cùng là đánh giá, kiểm thử. Ngoài phạm vi đề cương, em đã hoàn thiện thêm tìm đường tránh nóng, dẫn đường từng bước, trợ lý giọng nói dùng Gemini API và tài khoản nhận cảnh báo qua Telegram, Zalo.");

  // ===== 4. Phạm vi =====
  s = content("3. Phạm vi nghiên cứu", "MỞ ĐẦU", SEC[0]);
  T(s, "THEO ĐỀ CƯƠNG", 3.5, 1.4, 4.0, 0.3, { fontSize: 11, bold: true, color: MUTED, charSpacing: 1 });
  T(s, "THỰC TẾ TRIỂN KHAI", 8.0, 1.4, 4.5, 0.3, { fontSize: 11, bold: true, color: ORANGE, charSpacing: 1 });
  const pv = [
    ["FaMicrochip", "Thiết bị", "Quản lý nhiều thiết bị đặt tại các khu vực khác nhau", "1 trạm thật ESP32_01 + 8 trạm mô phỏng ESP32_11…18 (gắn nhãn rõ, dừng khi trạm thật tắt)"],
    ["FaDesktop", "Website", "Xem vị trí, số đo hiện tại, lịch sử, biểu đồ, dự báo, cảnh báo", "Trang công khai “/” và trang quản trị “/admin” (đăng nhập, CSRF, xuất CSV, quản lý người dùng)"],
    ["FaMobileScreen", "Ứng dụng di động", "Xem danh sách, bản đồ điểm đo, chỉ số nóng bức, dự báo, cảnh báo", "Flutter đa nền tảng: tìm đường tránh nóng, dẫn đường, trợ lý Gemini, tài khoản cảnh báo"],
    ["FaBrain", "Mô hình dự báo", "LSTM dự báo chỉ số nóng bức theo từng giờ trong 5 giờ tới", "LSTM v1 đang chạy (12h → +1h…+5h); thử nghiệm riêng LSTM v2 trên ERA5-Land 5 năm để đối chứng"],
    ["FaLocationDot", "Khu vực thực nghiệm", "Khu vực đèn tín hiệu giao thông", "Phú Hòa – Thủ Dầu Một; dữ liệu trạm thật ESP32_01 thu thập thực tế từ 29/10/2026"],
  ];
  for (let i = 0; i < pv.length; i++) {
    const y = 1.78 + i * 0.99;
    card(s, 0.6, y, 12.13, 0.86);
    await badge(s, pv[i][0], 0.78, y + 0.17, 0.52, i % 2 ? TEAL : BLUE);
    T(s, pv[i][1], 1.45, y, 1.95, 0.86, { fontSize: 13.5, bold: true, color: NAVY, valign: "middle" });
    T(s, pv[i][2], 3.5, y, 4.0, 0.86, { fontSize: 12, color: MUTED, valign: "middle" });
    s.addImage({ data: await icon("FaArrowRight", ORANGE), x: 7.58, y: y + 0.3, w: 0.26, h: 0.26 });
    T(s, pv[i][3], 8.0, y, 4.55, 0.86, { fontSize: 12, color: NAVY, valign: "middle" });
  }
  s.addNotes("Phạm vi theo đề cương gồm năm mặt. Thực tế em triển khai một trạm thật ESP32_01 và tám trạm mô phỏng để minh họa mạng lưới. Website có trang công khai và trang quản trị. Ứng dụng Flutter chạy được trên Android, Web và iOS. Mô hình LSTM dự báo 5 giờ tới. Khu vực thực nghiệm là Phú Hòa, Thủ Dầu Một.");

  // ===== 5. Phương pháp =====
  s = content("4. Phương pháp nghiên cứu", "MỞ ĐẦU", SEC[0]);
  const pp = [
    ["FaBookOpen", "Nghiên cứu tài liệu", "Chỉ số nóng bức, IoT, học sâu LSTM", "Cơ sở lý thuyết Heat Index, thang NOAA, LSTM"],
    ["FaScrewdriverWrench", "Thiết kế thiết bị IoT", "Đấu nối, lập trình ESP32, vỏ in 3D", "Trạm ESP32_01 với 6 khối cảm biến, hiển thị, truyền thông"],
    ["FaDatabase", "Thu thập dữ liệu", "Số đo thực tế và dữ liệu khí tượng dài hạn", "MySQL sensor_logs; 279.660 giờ nền; 1.080 giờ mô phỏng; 43.183 giờ ERA5-Land"],
    ["FaBroom", "Làm sạch, chuẩn hóa", "Loại ngoại lệ, gom theo giờ, Min-Max", "Chuỗi giờ liên tục, cửa sổ 12 → 5, giá trị trong [0, 1]"],
    ["FaBrain", "Huấn luyện, tinh chỉnh", "Pre-train rồi fine-tune LSTM", "Mô hình v1 (.keras) và nghiên cứu v2 ERA5-Land tách biệt"],
    ["FaListCheck", "Kiểm thử, đánh giá", "Đánh giá mô hình, kiểm thử toàn hệ thống", "MAE, RMSE, R², tỷ lệ ≤ 1 °C; 410 test backend, 272 test Flutter"],
  ];
  s.addShape(S.LINE, { x: 1.61, y: 2.3, w: 10.11, h: 0, line: { color: LINE, width: 2.5 } });
  for (let i = 0; i < 6; i++) {
    const cx = 0.6 + i * 2.022 + 1.011;
    await badge(s, pp[i][0], cx - 0.55, 1.75, 1.1, i === 5 ? ORANGE : (i % 2 ? TEAL : BLUE));
    num(s, i + 1, cx + 0.25, 1.6, 0.4, NAVY, { size: 12, line: WHITE, lw: 1.5 });
    T(s, pp[i][1], cx - 0.97, 3.0, 1.94, 0.4, { fontSize: 14, bold: true, color: NAVY, align: "center" });
    T(s, pp[i][2], cx - 0.97, 3.45, 1.94, 0.75, { fontSize: 12, color: MUTED, align: "center" });
    card(s, cx - 0.93, 4.35, 1.86, 1.55, { fill: i === 5 ? LOR : WHITE });
    T(s, "KẾT QUẢ", cx - 0.8, 4.47, 1.6, 0.28, { fontSize: 10, bold: true, color: ORANGE, charSpacing: 1 });
    T(s, pp[i][3], cx - 0.82, 4.77, 1.7, 1.08, { fontSize: 11.5, color: NAVY });
  }
  rect(s, 0.6, 6.12, 12.13, 0.6, LBLUE, { round: 0.06 });
  T(s, [{ text: "Nguyên tắc: ", options: { bold: true, color: BLUE } }, { text: "mỗi bước có sản phẩm kiểm chứng được; dữ liệu kiểm tra tách riêng theo thời gian, không dùng khi huấn luyện.", options: { color: NAVY } }], 0.85, 6.12, 11.7, 0.6, { fontSize: 12.5, valign: "middle" });
  s.addNotes("Em làm theo sáu bước: nghiên cứu tài liệu, thiết kế thiết bị, thu thập dữ liệu, làm sạch và chuẩn hóa, huấn luyện rồi tinh chỉnh mô hình, cuối cùng kiểm thử và đánh giá. Hàng dưới là sản phẩm cụ thể của từng bước.");

  // ===== 6. Thiết bị và công nghệ =====
  s = content("5. Thiết bị và công nghệ sử dụng", "MỞ ĐẦU", SEC[0]);
  const tech = [
    ["FaMicrochip", "Phần cứng IoT", BLUE, ["ESP32 DevKit V1 (vi điều khiển)", "SHT31: nhiệt độ, độ ẩm", "OLED SSD1306 0,96\"", "SIM 4G LTE A7680C", "GPS ATGM336H", "Mưa LM393 + tấm FC-37", "Bụi Sharp GP2Y1010 (chưa hiệu chuẩn)", "Vỏ in 3D, nguồn 12 V / 5 V"]],
    ["FaServer", "Truyền thông và máy chủ", TEAL, ["Firmware Arduino C++ (không dùng WiFi)", "MQTT qua broker.emqx.io", "Python Flask: REST API, SSE", "MySQL: 6 bảng (trạm, số đo, tài khoản)", "Bot Telegram / Zalo (theo tài khoản)", "Werkzeug băm mật khẩu, CSRF, Bearer"]],
    ["FaBrain", "Học sâu và AI", ORANGE, ["TensorFlow / Keras (LSTM)", "scikit-learn (MinMaxScaler)", "Pandas, NumPy, matplotlib", "Gemini API (gemini-3.5-flash-lite)", "Bộ luật kiểm tra (_enforce) & dự phòng", "ERA5-Land & NOAA (ngoại tuyến v2)"]],
    ["FaMobileScreen", "Ứng dụng và dịch vụ", NAVY, ["Flutter: Android / Web / iOS", "HTML, CSS, JavaScript, Chart.js", "Leaflet, flutter_map, ảnh vệ tinh Esri", "Valhalla: định tuyến xe máy OSM", "speech_to_text, flutter_tts", "Edge TTS, Piper TTS (máy chủ)", "Workmanager, flutter_secure_storage"]],
  ];
  for (let i = 0; i < 4; i++) {
    const x = 0.6 + i * 3.083, w = 2.88;
    card(s, x, 1.45, w, 5.3);
    await badge(s, tech[i][0], x + 0.22, 1.65, 0.6, tech[i][2]);
    T(s, tech[i][1], x + 0.95, 1.65, w - 1.1, 0.6, { fontSize: 14.5, bold: true, color: NAVY, valign: "middle" });
    s.addShape(S.LINE, { x: x + 0.22, y: 2.43, w: w - 0.44, h: 0, line: { color: LINE, width: 1 } });
    T(s, bullets(tech[i][3], { gap: 9 }), x + 0.22, 2.6, w - 0.36, 4.05, { fontSize: 13, color: INK });
  }
  s.addNotes("Công nghệ chia bốn nhóm. Phần cứng gồm ESP32 và sáu khối cảm biến, hiển thị, truyền thông; cảm biến bụi chưa hiệu chuẩn chỉ hiển thị tham khảo, cảm biến UV đã gỡ bỏ. Máy chủ dùng Flask, MySQL 6 bảng, MQTT và bot Telegram, Zalo gắn với tài khoản người dùng. Phần AI dùng TensorFlow Keras cho LSTM và Gemini API (gemini-3.5-flash-lite) cho trợ lý giọng nói; không còn dùng Open-Meteo trong luồng vận hành thực tế. Ứng dụng viết bằng Flutter, bản đồ Leaflet, định tuyến Valhalla, giọng đọc Edge TTS và Piper.");

  // ===== 7. Kiến trúc tổng thể =====
  pres.addSection({ title: SEC[1] });
  s = content("Kiến trúc tổng thể hệ thống", "THIẾT KẾ HỆ THỐNG", SEC[1]);
  const layers = [["Thiết bị", 1.45, 1.15], ["Máy chủ", 2.98, 1.27], ["Dịch vụ", 4.62, 0.98], ["Người dùng", 5.92, 0.86]];
  layers.forEach(([t, y, h], i) => {
    rect(s, 0.6, y, 1.18, h, [NAVY, BLUE, TEAL, ORANGE][i], { round: 0.06 });
    T(s, t, 0.6, y, 1.18, h, { fontSize: 12.5, bold: true, color: WHITE, align: "center", valign: "middle" });
  });
  const r1 = [["Cảm biến & OLED", "SHT31 · GPS · Mưa · Bụi · OLED", 2.45], ["ESP32", "đọc 2 s · tính HI · JSON 10 s", 1.85], ["SIM 4G A7680C", "AT+CMQTT, chia cụm 64 byte", 1.85], ["Internet 4G LTE", "không phụ thuộc WiFi", 1.75], ["MQTT Broker", "broker.emqx.io", 2.08]];
  let x = 1.95;
  const r1x = [];
  r1.forEach(([t, sub, w], i) => {
    card(s, x, 1.45, w, 1.15, { line: BLUE, lw: 1 });
    T(s, t, x + 0.1, 1.55, w - 0.2, 0.36, { fontSize: 13, bold: true, color: NAVY, align: "center" });
    T(s, sub, x + 0.1, 1.93, w - 0.2, 0.6, { fontSize: 10.5, color: MUTED, align: "center" });
    r1x.push([x, w]);
    if (i < r1.length - 1) arrow(s, x + w + 0.02, 2.02, x + w + 0.18, 2.02, BLUE);
    x += w + 0.2;
  });
  const mq = r1x[4][0] + r1x[4][1] / 2;
  arrow(s, mq, 2.62, mq, 2.96, BLUE);
  rect(s, 1.95, 2.98, 10.78, 1.27, BLUE, { round: 0.06 });
  T(s, "Backend Flask (Python)", 2.15, 3.06, 5, 0.36, { fontSize: 14, bold: true, color: WHITE });
  ["Nhận MQTT, lọc nhiễu, chẩn đoán", "MySQL: số đo & tài khoản", "SSE: đẩy thời gian thực", "Telegram / Zalo (theo tài khoản)"].forEach((t, i) => {
    rect(s, 2.15 + i * 2.62, 3.5, 2.5, 0.58, "2A74BA", { round: 0.06 });
    T(s, t, 2.15 + i * 2.62, 3.5, 2.5, 0.58, { fontSize: 11, color: WHITE, align: "center", valign: "middle" });
  });
  const r3 = [["Mô hình LSTM", "dự báo chỉ số nóng bức 5 giờ"], ["Valhalla + Trạm IoT", "tìm đường tránh nóng (không Open-Meteo)"], ["Trợ lý AI (Gemini)", "bộ luật + Gemini API + Edge/Piper TTS"]];
  r3.forEach(([t, sub], i) => {
    const bx = 1.95 + i * 3.66;
    rect(s, bx, 4.62, 3.46, 0.98, TEAL, { round: 0.06 });
    T(s, t, bx, 4.68, 3.46, 0.4, { fontSize: 13, bold: true, color: WHITE, align: "center" });
    T(s, sub, bx, 5.08, 3.46, 0.4, { fontSize: 11, color: "D8EEF2", align: "center" });
    arrow(s, bx + 1.73, 4.27, bx + 1.73, 4.6, TEAL, { both: true });
  });
  [5.51, 9.17].forEach((gx) => arrow(s, gx, 4.27, gx, 5.9, ORANGE, { both: true, width: 1.25 }));
  [["Website công khai “/”"], ["Web quản trị “/admin”"], ["Ứng dụng Flutter (Android/Web/iOS)"]].forEach(([t], i) => {
    const bx = 1.95 + i * 3.66;
    card(s, bx, 5.92, 3.46, 0.86, { line: ORANGE, lw: 1.25 });
    T(s, t, bx, 5.92, 3.46, 0.86, { fontSize: 13, bold: true, color: NAVY, align: "center", valign: "middle" });
  });
  s.addNotes("Đây là luồng dữ liệu đầu cuối. Cảm biến nối vào ESP32, ESP32 đọc mỗi 2 giây, tính chỉ số nóng bức, mỗi 10 giây đóng gói JSON gửi qua SIM 4G đến MQTT broker EMQX. Backend Flask nhận bản tin, lọc nhiễu, lưu MySQL gồm cả bảng tài khoản người dùng, đẩy dữ liệu thời gian thực qua SSE và gửi cảnh báo Telegram, Zalo theo tài khoản. Lớp dịch vụ gồm mô hình LSTM dự báo 5 giờ, Valhalla kết hợp trực tiếp số đo trạm IoT để tìm đường tránh nóng (không còn phụ thuộc Open-Meteo), và trợ lý AI dùng bộ luật kết hợp Gemini API. Website và ứng dụng gọi REST API và nhận SSE từ backend.");

  // ===== 8. Phần cứng =====
  s = content("Thiết kế phần cứng IoT: 6 khối hoạt động ổn định", "THIẾT KẾ HỆ THỐNG", SEC[1]);
  const hwL = [
    ["sht31.png", 274, 320, "SHT31", "I²C 0x44 · SDA 21 / SCL 22\nNhiệt độ, độ ẩm", BLUE],
    ["oled.png", 316, 320, "OLED SSD1306", "I²C 0x3C · chung bus SDA 21 / SCL 22", BLUE],
    ["mua_fc37.png", 320, 213, "Mưa LM393 + FC-37", "DO 25 · AO 34 (ADC)", ORANGE],
  ];
  const hwR = [
    ["a7680c.png", 320, 300, "SIM 4G A7680C", "UART2 RX 16 / TX 17\n115200 baud", TEAL],
    ["atgm336h.png", 320, 300, "GPS ATGM336H", "UART1 RX 32 / TX 33\n9600 baud", TEAL],
    ["gp2y1010.png", 320, 282, "Bụi Sharp GP2Y1010", "LED 14 · Vo 27 (cầu chia áp 0,6 · tham khảo)", ORANGE],
  ];
  const espX = 3.76, espW = 1.84;
  [[hwL, 0.6], [hwR, 5.88]].forEach(([list, cx]) => list.forEach((c, i) => {
    const y = 1.45 + i * 1.4;
    card(s, cx, y, 2.87, 1.22);
    fitImage(s, LK(c[0]), c[1], c[2], cx + 0.1, y + 0.13, 0.95, 0.95);
    T(s, c[3], cx + 1.13, y + 0.12, 1.66, 0.34, { fontSize: 12.5, bold: true, color: NAVY });
    T(s, c[4], cx + 1.1, y + 0.47, 1.73, 0.7, { fontSize: 10.5, color: MUTED });
    const cy = y + 0.61;
    if (cx < 3) s.addShape(S.LINE, { x: cx + 2.87, y: cy, w: espX - cx - 2.87 + 0.05, h: 0, line: { color: c[5], width: 2 } });
    else s.addShape(S.LINE, { x: espX + espW - 0.05, y: cy, w: cx - espX - espW + 0.05, h: 0, line: { color: c[5], width: 2 } });
  }));
  fitImage(s, LK("esp32.png"), 171, 320, espX, 1.5, espW, 3.45);
  T(s, "ESP32 DevKit V1", 3.47, 5.0, 2.42, 0.3, { fontSize: 12.5, bold: true, color: NAVY, align: "center" });
  [["I²C", BLUE], ["UART", TEAL], ["Số / analog", ORANGE]].forEach(([t, c], i) => {
    s.addShape(S.LINE, { x: 0.65 + i * 1.55, y: 5.7, w: 0.4, h: 0, line: { color: c, width: 2.5 } });
    T(s, t, 1.12 + i * 1.55, 5.57, 1.05, 0.26, { fontSize: 10.5, color: MUTED, valign: "middle" });
  });
  rect(s, 0.6, 5.95, 8.15, 0.8, LBLUE, { round: 0.06 });
  s.addImage({ data: await icon("FaBolt", ORANGE), x: 0.78, y: 6.18, w: 0.34, h: 0.34 });
  T(s, "Nguồn: adapter 12 V cấp A7680C; ESP32 nhận 5 V (mạch hạ áp hoặc USB-C); chân 3V3 cấp SHT31, OLED, LM393, GPS; Sharp dùng 5 V; GND chung. Firmware không bật WiFi.", 1.25, 5.95, 7.35, 0.8, { fontSize: 11.5, color: NAVY, valign: "middle" });
  card(s, 9.0, 1.45, 3.73, 5.3);
  T(s, "Vỏ hộp in 3D v2", 9.2, 1.58, 3.3, 0.36, { fontSize: 14, bold: true, color: NAVY });
  fitImage(s, A("vo_hop_mat_truoc.png"), 1050, 930, 9.2, 2.05, 3.33, 2.95);
  T(s, bullets(["Buồng riêng cho SHT31: 5 khe gió vát 45°, gờ chắn nước", "Cửa sổ gió cho cảm biến bụi, có mái che mưa", "Bệ nghiêng 15° cho tấm mưa trên nắp", "Khay GPS dưới nắp, xa ăng-ten 4G"], { gap: 5 }), 9.2, 5.12, 3.4, 1.55, { fontSize: 11.5, color: INK });
  s.addNotes("Trạm thật ESP32_01 có ESP32 ở trung tâm và sáu khối đang hoạt động ổn định: SHT31 và OLED dùng chung bus I2C chân 21, 22; SIM 4G A7680C dùng UART2; GPS dùng UART1; cảm biến mưa đọc chân 25 và 34; cảm biến bụi Sharp dùng chân 14 và 27. Cảm biến UV bị hỏng nên em đã loại khỏi hệ thống. Vỏ hộp in 3D có buồng riêng cho SHT31 với khe gió vát 45 độ để tránh nắng trực tiếp và nước mưa.");

  // ===== 9. Thu thập, lọc nhiễu, chẩn đoán =====
  s = content("Thu thập, lọc nhiễu và tự chẩn đoán trên ESP32", "THIẾT KẾ HỆ THỐNG", SEC[1]);
  const chev = [["Đọc cảm biến mỗi 2 s", NAVY], ["Lọc nhiễu", BLUE], ["Tự chẩn đoán từng module", TEAL], ["OLED: chỉ vẽ lại khi số đổi", BLUE], ["Gói JSON + khối hw mỗi 10 s", ORANGE]];
  chev.forEach(([t, c], i) => {
    s.addShape(S.CHEVRON, { x: 0.6 + i * 2.395, y: 1.45, w: 2.55, h: 0.85, fill: { color: c }, line: { color: c } });
    T(s, t, 0.6 + i * 2.395 + 0.42, 1.45, 1.75, 0.85, { fontSize: 11.5, bold: true, color: WHITE, align: "center", valign: "middle" });
  });
  const dg = [
    ["FaTemperatureHigh", "SHT31", "Lỗi đọc ≥ 3 lần liên tiếp → khởi tạo lại I²C, thử lại mỗi 10 s. Khi lỗi không gửi số đo, không có giá trị 0 °C giả."],
    ["FaFilter", "Lọc tín hiệu analog", "Mưa (AO): đọc 15 mẫu, lấy trung vị để loại gai nhiễu. Bụi: trung bình 20 xung LED, mỗi xung cách 10 ms."],
    ["FaCloudRain", "Cảm biến mưa LM393", "Ngưỡng trễ: AO < 2500 → có mưa, AO > 3000 → hết mưa; cần 3 lần xác nhận liên tiếp mới đổi trạng thái."],
    ["FaSmog", "Bụi Sharp GP2Y1010", "Bật LED 280 µs rồi đọc Vo; báo lỗi khi bão hòa ≥ 3150 mV. Chưa hiệu chuẩn nên chỉ hiển thị tham khảo, không cảnh báo."],
    ["FaSatelliteDish", "GPS ATGM336H", "Bỏ tọa độ (0, 0) và bản tin chưa định vị. Gửi kèm số vệ tinh, HDOP để máy chủ đánh giá chất lượng vị trí."],
    ["FaStethoscope", "Khối hw trong JSON", "Mỗi module gửi ok và chi tiết (CSQ, số vệ tinh, HDOP…). Mưa/bụi báo lỗi → máy chủ lưu NULL thay vì số sai."],
  ];
  for (let i = 0; i < 6; i++) {
    const x2 = 0.6 + (i % 3) * 4.115, y = 2.55 + Math.floor(i / 3) * 2.15, w = 3.9;
    card(s, x2, y, w, 2.0);
    await badge(s, dg[i][0], x2 + 0.2, y + 0.2, 0.55, i % 2 ? TEAL : BLUE);
    T(s, dg[i][1], x2 + 0.9, y + 0.2, w - 1.05, 0.55, { fontSize: 13.5, bold: true, color: NAVY, valign: "middle" });
    T(s, dg[i][2], x2 + 0.22, y + 0.88, w - 0.42, 1.05, { fontSize: 12.5, color: INK });
  }
  s.addNotes("ESP32 đọc cảm biến mỗi 2 giây và gửi mỗi 10 giây. SHT31 lỗi ba lần liên tiếp thì tự khởi tạo lại bus I2C; khi lỗi, thiết bị không gửi số đo chứ không gửi số 0 giả. Tín hiệu analog được lọc bằng trung vị và trung bình. Cảm biến mưa dùng ngưỡng trễ và xác nhận ba lần để không bật tắt liên tục. Mỗi bản tin có khối hw cho biết từng module có ổn không, nên máy chủ biết số nào đáng tin. OLED chỉ vẽ lại khi giá trị thay đổi để tránh nháy.");

  // ===== 10. 4G / MQTT / mất kết nối =====
  s = content("Truyền dữ liệu qua 4G A7680C, MQTT và xử lý mất kết nối", "THIẾT KẾ HỆ THỐNG", SEC[1]);
  card(s, 0.6, 1.45, 6.0, 5.3);
  T(s, "Chuỗi lệnh AT trên module A7680C", 0.85, 1.6, 5.5, 0.36, { fontSize: 14, bold: true, color: NAVY });
  const at = [
    ["AT+CPIN?", "Kiểm tra SIM"], ["AT+CSQ", "Đo cường độ sóng"], ["AT+CEREG?", "Đăng ký mạng LTE"],
    ["AT+CGDCONT / CGACT", "Mở kết nối dữ liệu (PDP)"], ["AT+CMQTTSTART → CONNECT", "Kết nối broker.emqx.io"], ["AT+CMQTTPAYLOAD → PUB", "Gửi bản tin, chia cụm 64 byte"],
  ];
  at.forEach(([c, d], i) => {
    const y = 2.1 + i * 0.6;
    num(s, i + 1, 0.85, y + 0.06, 0.36, i === 5 ? ORANGE : BLUE, { size: 11 });
    rect(s, 1.35, y, 2.85, 0.48, LBLUE, { round: 0.05 });
    T(s, c, 1.42, y, 2.75, 0.48, { fontFace: MONO, fontSize: 10.5, bold: true, color: BLUE, valign: "middle" });
    T(s, d, 4.32, y, 2.15, 0.48, { fontSize: 11.5, color: INK, valign: "middle" });
  });
  rect(s, 0.85, 5.82, 5.5, 0.75, LOR, { round: 0.06 });
  T(s, "Mất mạng: tự thử lại kết nối mạng và MQTT mỗi 30 s. Chia payload thành cụm 64 byte để không tràn bộ đệm UART.", 1.0, 5.82, 5.25, 0.75, { fontSize: 11, color: NAVY, valign: "middle" });
  const lost = [
    ["FaSatelliteDish", "Mất GPS (trong nhà, bị che)", "Giữ tọa độ cuối cùng (last_known) khi bản tin GPS cũ hơn 120 s; vị trí ước lượng LBS không được ghi đè GPS."],
    ["FaRotate", "Thiếu giờ đầu vào LSTM", "Mặc định KHÔNG nội suy (FORECAST_IMPUTATION=0); bật =1 chỉ nội suy khe trống ≤ 2 giờ, không bù nguồn ngoài."],
    ["FaClock", "Dữ liệu cũ > 2 giờ", "Ngừng trả dự báo LSTM và báo rõ chưa đủ 12 giờ liên tục (đã bỏ hoàn toàn bù dữ liệu bằng Open-Meteo)."],
    ["FaPlugCircleXmark", "Không nhận bản tin > 120 s", "Trạm tự chuyển trạng thái Offline trên Web và App."],
    ["FaTriangleExclamation", "Module mưa/bụi báo lỗi", "Lưu NULL vào sensor_logs; nhiệt độ, độ ẩm ngoài khoảng hợp lệ bị loại."],
  ];
  for (let i = 0; i < lost.length; i++) {
    const y = 1.45 + i * 1.07;
    card(s, 6.85, y, 5.88, 0.97);
    await badge(s, lost[i][0], 7.0, y + 0.2, 0.55, i < 3 ? TEAL : (i === 3 ? BLUE : ORANGE));
    T(s, lost[i][1], 7.7, y + 0.08, 4.9, 0.32, { fontSize: 12.5, bold: true, color: NAVY });
    T(s, lost[i][2], 7.7, y + 0.41, 4.9, 0.54, { fontSize: 11, color: MUTED });
  }
  s.addNotes("Thiết bị dùng 4G nên không phụ thuộc WiFi tại ngã tư. Firmware chạy lần lượt các lệnh AT: kiểm tra SIM, đo sóng, đăng ký LTE, mở kết nối dữ liệu, rồi kết nối MQTT và gửi bản tin, chia thành cụm 64 byte. Bên phải là cách xử lý mất kết nối: mất GPS thì giữ vị trí cuối; đầu vào LSTM mặc định không nội suy và đã bỏ hoàn toàn việc bù bằng Open-Meteo để giữ trung thực số đo (chỉ nội suy khe tối đa 2 giờ khi bật cờ cấu hình); quá 120 giây không có bản tin thì trạm chuyển Offline.");

  // ===== 11. Backend, bảo mật, MySQL =====
  s = content("Backend Flask, bảo mật quản trị và cơ sở dữ liệu MySQL", "THIẾT KẾ HỆ THỐNG", SEC[1]);
  const cols = [
    ["FaServer", "Backend Flask", BLUE, ["Nhận MQTT (on_message): kiểm tra JSON, lọc nhiễu, lưu số đo và chẩn đoán", "REST API cho Web/App: trạm, lịch sử, dự báo, thời tiết, tìm đường, trợ lý Gemini", "SSE: đẩy số đo và cảnh báo trạm thật ngay lập tức", "8 trạm mô phỏng ESP32_11…18 gắn nhãn rõ, tự dừng khi trạm thật tắt, không gửi bot"]],
    ["FaShieldHalved", "Bảo mật & tài khoản", ORANGE, ["Trang /admin: mật khẩu băm Werkzeug, cookie HttpOnly + SameSite=Lax, CSRF token (sai → 403)", "Tài khoản người dùng (SĐT + mật khẩu ≥ 8 ký tự, Bearer token 30 ngày) cho cảnh báo Telegram/Zalo", "Chống dò mật khẩu: sai 10 lần/15 phút → HTTP 429; không lộ SĐT đã đăng ký", "Quên mật khẩu qua mã 6 số từ bot hoặc admin đặt lại mật khẩu tạm"]],
  ];
  for (let i = 0; i < 2; i++) {
    const cx = 0.6 + i * 4.12;
    card(s, cx, 1.45, 3.92, 5.3);
    await badge(s, cols[i][0], cx + 0.22, 1.62, 0.58, cols[i][2]);
    T(s, cols[i][1], cx + 0.95, 1.62, 2.85, 0.58, { fontSize: 14.5, bold: true, color: NAVY, valign: "middle" });
    T(s, bullets(cols[i][3], { gap: 10 }), cx + 0.22, 2.42, 3.52, 4.2, { fontSize: 12.2, color: INK });
  }
  card(s, 8.84, 1.45, 3.89, 5.3);
  await badge(s, "FaDatabase", 9.06, 1.62, 0.58, TEAL);
  T(s, "MySQL: 6 bảng", 9.79, 1.62, 2.8, 0.58, { fontSize: 14.5, bold: true, color: NAVY, valign: "middle" });
  const tbls = [
    ["devices", ["device_id (PK), name, enabled", "latitude, longitude, location_source, gps_valid"]],
    ["sensor_logs", ["id (PK), device_id → devices, created_at", "temperature, humidity, heat_index, rain, dust"]],
    ["device_diagnostics", ["device_id (PK), payload (JSON hw), updated_at"]],
    ["user_accounts · sessions · notify_links", ["Tài khoản SĐT (hash), phiên Bearer 30 ngày", "Liên kết kênh Telegram / Zalo theo tài khoản"]],
  ];
  let ty = 2.34;
  tbls.forEach(([n, f]) => {
    const h = 0.28 + f.length * 0.2 + 0.08;
    rect(s, 9.06, ty, 3.45, h, WHITE, { line: TEAL });
    rect(s, 9.06, ty, 3.45, 0.28, TEAL);
    T(s, n, 9.15, ty, 3.3, 0.28, { fontFace: MONO, fontSize: 9.8, bold: true, color: WHITE, valign: "middle" });
    T(s, f.join("\n"), 9.15, ty + 0.31, 3.3, f.length * 0.2, { fontSize: 9.5, color: INK });
    ty += h + 0.1;
  });
  rect(s, 9.06, 5.82, 3.45, 0.78, LTEAL, { round: 0.06 });
  T(s, [{ text: "71.103+", options: { bold: true, color: TEAL } }, { text: " bản ghi sensor_logs\n", options: {} }, { text: "5.962+", options: { bold: true, color: TEAL } }, { text: " bản ghi trạm thật ESP32_01", options: {} }],
    9.18, 5.82, 3.25, 0.78, { fontSize: 11, color: NAVY, valign: "middle" });
  s.addNotes("Backend Flask nhận bản tin MQTT, kiểm tra và lọc nhiễu trước khi lưu, cung cấp REST API và đẩy SSE thời gian thực; 8 trạm mô phỏng tự dừng khi trạm thật tắt. Về bảo mật, trang quản trị dùng mật khẩu băm, cookie HttpOnly, CSRF và giới hạn đăng nhập sai; ngoài ra hệ thống bổ sung tài khoản người dùng bằng số điện thoại và token Bearer 30 ngày cho tính năng nhận cảnh báo Telegram, Zalo. Cơ sở dữ liệu gồm 6 bảng chính trên MySQL.");

  // ===== 12. Heat Index =====
  pres.addSection({ title: SEC[2] });
  s = content("Công thức tính chỉ số nóng bức Heat Index", "MÔ HÌNH HỌC SÂU", SEC[2]);
  card(s, 0.6, 1.42, 7.95, 5.33);
  const k = 0.58;
  const step = (n, t, y) => { num(s, n, 0.82, y, 0.36, BLUE, { size: 12 }); T(s, t, 1.3, y, 7.1, 0.36, { fontSize: 13, bold: true, color: NAVY, valign: "middle" }); };
  step(1, "Đổi đơn vị (công thức gốc tính theo °F)", 1.58);
  formula(s, "f_doi_don_vi", 1.3, 2.0, k);
  step(2, "Ước lượng nhanh theo Steadman", 2.72);
  formula(s, "f_steadman", 1.3, 3.14, k);
  step(3, sub("Nếu HI_S ≥ 80 °F: hồi quy Rothfusz 9 hạng tử (T theo °F, RH theo %)"), 3.6);
  formula(s, "f_rothfusz_1", 1.0, 4.02, k);
  formula(s, "f_rothfusz_2", 1.0, 4.34, k);
  formula(s, "f_rothfusz_3", 1.0, 4.68, k);
  step(4, "Đổi về °C, làm tròn 0,1 °C", 5.18);
  T(s, "Cùng một hàm chạy trên ESP32 (hiển thị OLED) và trên máy chủ (ml_service), nên thiết bị và Web/App cho cùng kết quả.", 1.3, 5.6, 7.0, 0.9, { fontSize: 12, color: MUTED });
  card(s, 8.8, 1.42, 3.93, 5.33, { fill: NAVY, line: NAVY });
  T(s, "VÍ DỤ", 9.05, 1.6, 3.4, 0.3, { fontSize: 11, bold: true, color: ORANGE, charSpacing: 2 });
  T(s, "T = 32 °C, RH = 70 %", 9.05, 1.92, 3.45, 0.42, { fontSize: 17, bold: true, color: WHITE });
  const ex = ["T_F = 1,8 × 32 + 32 = 89,6 °F", "HI_S = 91,55 °F ≥ 80 → dùng Rothfusz", "HI_R ≈ 104,74 °F", "HI_C = (104,74 − 32) / 1,8"];
  ex.forEach((t, i) => T(s, sub(t), 9.05, 2.5 + i * 0.47, 3.5, 0.4, { fontSize: 12.5, color: "D6E4F2", valign: "middle" }));
  T(s, "≈ 40,4 °C", 9.05, 4.45, 3.45, 0.8, { fontFace: HEAD, fontSize: 40, bold: true, color: ORANGE });
  T(s, "Thuộc mức 32–41 °C: Rất thận trọng theo thang NOAA (cảm nhận cao hơn nhiệt độ đo 8,4 °C).", 9.05, 5.4, 3.45, 0.9, { fontSize: 11.5, color: SOFT });
  s.addNotes("Chỉ số nóng bức được tính bốn bước. Đổi nhiệt độ sang độ F, tính nhanh theo Steadman. Nếu kết quả từ 80 độ F trở lên thì dùng phương trình hồi quy Rothfusz 9 hạng tử của Cơ quan Khí tượng Mỹ. Cuối cùng đổi lại độ C. Ví dụ 32 độ C và độ ẩm 70 phần trăm cho kết quả khoảng 40,4 độ C. Cùng một hàm chạy trên ESP32 và trên máy chủ.");

  // ===== 13. Hai nguồn dữ liệu =====
  s = content("Hai nguồn dữ liệu huấn luyện và bài toán thích nghi địa phương", "MÔ HÌNH HỌC SÂU", SEC[2]);
  const src = [
    ["NGUỒN 1 · PRE-TRAINING (V1)", TEAL, "279.660 giờ", "Dữ liệu khí tượng dài hạn do GVHD cung cấp (không rõ khung thời gian gốc)", "220.867", "55.217", "Học quy luật chu kỳ ngày – đêm, mùa và quán tính nhiệt."],
    ["NGUỒN 2 · TẬP MÔ PHỎNG PHÚ HÒA", ORANGE, "1.080 giờ (45 ngày)", "Tập mô phỏng Open-Meteo + dao động AR(1) (KHÔNG phải đo thật SHT31)", "851", "213", "723 mẫu cập nhật + 128 val nội bộ; 213 test đối chứng (chưa kiểm chứng trạm thật)."],
  ];
  src.forEach(([tag, c, big, sub, tr, te, note], i) => {
    const cx = 0.6 + i * 6.17;
    card(s, cx, 1.45, 5.96, 3.55);
    rect(s, cx + 0.25, 1.65, 3.9, 0.36, c, { round: 0.06 });
    T(s, tag, cx + 0.25, 1.65, 3.9, 0.36, { fontSize: 11, bold: true, color: WHITE, align: "center", valign: "middle", charSpacing: 1 });
    T(s, big, cx + 0.25, 2.12, 5.5, 0.66, { fontFace: HEAD, fontSize: 30, bold: true, color: NAVY, valign: "middle" });
    T(s, sub, cx + 0.25, 2.8, 5.5, 0.62, { fontSize: 12, color: MUTED });
    [[tr, "mẫu train"], [te, "mẫu test"]].forEach(([v, l], j) => {
      rect(s, cx + 0.25 + j * 2.8, 3.5, 2.6, 0.72, i ? LOR : LTEAL, { round: 0.06 });
      T(s, v, cx + 0.25 + j * 2.8, 3.52, 2.6, 0.4, { fontSize: 18, bold: true, color: c, align: "center" });
      T(s, l, cx + 0.25 + j * 2.8, 3.9, 2.6, 0.28, { fontSize: 10.5, color: MUTED, align: "center" });
    });
    T(s, note, cx + 0.25, 4.35, 5.5, 0.55, { fontSize: 11.5, color: INK });
  });
  card(s, 0.6, 5.18, 5.96, 1.57, { fill: LBLUE, line: LBLUE });
  T(s, "Vì sao phải thích nghi địa phương?", 0.85, 5.28, 5.5, 0.34, { fontSize: 13, bold: true, color: NAVY });
  T(s, "Mô hình nền đưa thẳng vào tập test Phú Hòa: R² giảm từ 0,77 (+1h) xuống 0,23 (+3h) và −0,28 (+5h). Phân phối khí hậu địa phương khác dữ liệu nền.", 0.85, 5.64, 5.5, 1.05, { fontSize: 11.5, color: INK });
  card(s, 6.77, 5.18, 5.96, 1.57, { fill: LOR, line: LOR });
  T(s, "Dữ liệu trạm thật ESP32_01 & nghiên cứu v2", 7.02, 5.28, 5.5, 0.34, { fontSize: 13, bold: true, color: NAVY });
  T(s, "ESP32_01 mới có ≈ 41 giờ rời rạc (tối đa 6 giờ liên tục; cần ≥ 152 cửa sổ 17 giờ để chấm thật qua script đánh giá). Đã huấn luyện riêng v2 trên 5 năm ERA5-Land (43.183 giờ), giữ tách biệt chưa thay v1.", 7.02, 5.64, 5.5, 1.05, { fontSize: 10.6, color: INK });
  s.addNotes("Em dùng hai nguồn dữ liệu cho mô hình v1 đang chạy. Nguồn một là 279.660 giờ dữ liệu khí tượng dài hạn do thầy hướng dẫn cung cấp để huấn luyện mô hình nền. Nguồn hai là 1.080 giờ mô phỏng từ Open-Meteo cộng dao động AR(1) tại tọa độ Phú Hòa, không phải số đo thật SHT31. Ngoài ra em đã nghiên cứu thu thập 5 năm tái phân tích ERA5-Land (43.183 giờ) và đối chiếu NOAA Tân Sơn Nhất để huấn luyện thử nghiệm LSTM v2 tách biệt, chưa thay v1 cho đến khi ESP32_01 chạy liên tục đủ 7 ngày để kiểm định trực tiếp bằng evaluate_real_station.py.");

  // ===== 14. Transfer Learning =====
  s = content("Phương pháp Transfer Learning: Pre-training → Fine-tuning", "MÔ HÌNH HỌC SÂU", SEC[2]);
  const tl = [
    ["FaDatabase", "Pre-train", "Huấn luyện trên 279.660 giờ dữ liệu nền (Adam, EarlyStopping patience 6)", TEAL],
    ["FaKey", "Lưu trọng số và scaler", "Lưu mô hình nền .keras; giữ nguyên MinMaxScaler, không fit lại", BLUE],
    ["FaSliders", "Fine-tune", "Học tiếp trên tập mô phỏng 45 ngày (723 train / 128 val): lr = 3·10⁻⁴, patience 5", ORANGE],
    ["FaListCheck", "Đánh giá", "Đối chiếu trên 213 cửa sổ test mô phỏng; khi đủ 7 ngày thật sẽ chấm lại bằng evaluate_real_station.py", NAVY],
  ];
  for (let i = 0; i < 4; i++) {
    const cx = 0.6 + i * 3.0933;
    card(s, cx, 1.45, 2.85, 1.8);
    await badge(s, tl[i][0], cx + 0.2, 1.62, 0.55, tl[i][3]);
    T(s, `${i + 1}. ${tl[i][1]}`, cx + 0.85, 1.62, 1.95, 0.55, { fontSize: 13, bold: true, color: NAVY, valign: "middle" });
    T(s, tl[i][2], cx + 0.2, 2.28, 2.48, 0.95, { fontSize: 12, color: INK });
    if (i < 3) arrow(s, cx + 2.87, 2.35, cx + 3.07, 2.35, ORANGE, { width: 2 });
  }
  const why = [
    ["Vì sao không huấn luyện từ đầu bằng 1.080 giờ?", TEAL, ["Mạng có 29.925 tham số, chỉ 851 cửa sổ huấn luyện → dễ quá khớp", "45 ngày chưa đủ chu kỳ mùa; mô hình nền đã học sẵn quy luật ngày – đêm và quán tính nhiệt", "Fine-tune với tốc độ học nhỏ chỉ điều chỉnh nhẹ trọng số đã học"]],
    ["Vì sao không dùng thẳng mô hình nền?", ORANGE, ["Khí hậu địa phương khác dữ liệu nền: trên Phú Hòa, R² tổng thể chỉ 0,24, mốc +4h và +5h âm", "Sau fine-tune trên cùng tập test: MAE 2,69 → 1,90 °C; R² 0,24 → 0,61", "Phải giữ nguyên scaler để trọng số nền còn đúng thang đo"]],
  ];
  why.forEach(([t, c, items], i) => {
    const cx = 0.6 + i * 6.17;
    card(s, cx, 3.5, 5.96, 3.25);
    s.addImage({ data: iconCache["FaLightbulb" + c], x: cx + 0.25, y: 3.7, w: 0.4, h: 0.4 });
    T(s, t, cx + 0.78, 3.65, 5.0, 0.5, { fontSize: 14.5, bold: true, color: NAVY, valign: "middle" });
    T(s, bullets(items, { gap: 12 }), cx + 0.25, 4.35, 5.5, 2.3, { fontSize: 13.5, color: INK });
  });
  s.addNotes("Transfer Learning gồm bốn bước: huấn luyện mô hình nền trên dữ liệu lớn, lưu trọng số và giữ nguyên bộ chuẩn hóa, tinh chỉnh với tốc độ học nhỏ 3 nhân 10 mũ trừ 4 trên dữ liệu Phú Hòa, rồi đánh giá trên tập test độc lập. Em không huấn luyện từ đầu vì mạng có gần 30 nghìn tham số mà chỉ có 851 cửa sổ, dễ quá khớp. Em cũng không dùng thẳng mô hình nền vì trên dữ liệu Phú Hòa, R² của nó chỉ 0,24.");

  // ===== 15. LSTM =====
  s = content("Mạng học sâu LSTM: nguyên lý và kiến trúc triển khai", "MÔ HÌNH HỌC SÂU", SEC[2]);
  card(s, 0.6, 1.45, 6.75, 5.3);
  T(s, "Nguyên lý một tế bào LSTM", 0.85, 1.58, 6.2, 0.36, { fontSize: 14, bold: true, color: NAVY });
  const eq = [["Cổng quên: bỏ bớt thông tin cũ", "f_forget"], ["Cổng vào: chọn thông tin mới", "f_input"], ["Cập nhật trạng thái ô nhớ (cell state)", "f_cell"], [sub("Cổng ra: trạng thái ẩn h_t"), "f_output"]];
  eq.forEach(([t, f], i) => {
    const y = 2.05 + i * 0.84;
    T(s, t, 0.85, y, 6.2, 0.3, { fontSize: 12, bold: true, color: TEAL });
    formula(s, f, 0.95, y + 0.34, 0.58);
  });
  rect(s, 0.85, 5.48, 6.25, 1.12, LBLUE, { round: 0.06 });
  T(s, "Vì sao chọn LSTM: các cổng giữ thông tin qua nhiều bước thời gian, giảm triệt tiêu gradient của RNN thường; học được quan hệ phi tuyến theo thời gian mà hồi quy tuyến tính không mô tả được.", 1.0, 5.48, 6.0, 1.12, { fontSize: 11.5, color: NAVY, valign: "middle" });
  const layersL = [
    ["Input", "12 giờ HI gần nhất · (12, 1)", LBLUE, NAVY],
    ["LSTM 64", "return_sequences · 16.896 tham số", TEAL, WHITE],
    ["Dropout 0,2", "chống quá khớp", "E7ECF2", MUTED],
    ["LSTM 32", "12.416 tham số", TEAL, WHITE],
    ["Dropout 0,2", "chống quá khớp", "E7ECF2", MUTED],
    ["Dense 16, ReLU", "528 tham số", BLUE, WHITE],
    ["Dense 5", "85 tham số → HI +1h … +5h", ORANGE, WHITE],
  ];
  s.addShape(S.LINE, { x: 10.14, y: 1.6, w: 0, h: 4.4, line: { color: LINE, width: 2 } });
  layersL.forEach(([n, d, f, c], i) => {
    const y = 1.45 + i * 0.67;
    rect(s, 7.6, y, 5.13, 0.54, f, { round: 0.06 });
    T(s, n, 7.78, y, 1.75, 0.54, { fontSize: 13, bold: true, color: c, valign: "middle" });
    T(s, d, 9.5, y, 3.1, 0.54, { fontSize: 11, color: c, valign: "middle", align: "right" });
  });
  T(s, [{ text: "Tổng 29.925 tham số", options: { bold: true, color: NAVY } }, { text: " · tối ưu Adam · hàm mất mát MSE", options: { color: MUTED } }], 7.6, 6.2, 5.13, 0.4, { fontSize: 12, align: "center", valign: "middle" });
  s.addNotes("LSTM là mạng hồi quy có ô nhớ và ba cổng: cổng quên quyết định bỏ bớt thông tin cũ, cổng vào chọn thông tin mới, cổng ra tạo trạng thái ẩn. Nhờ vậy LSTM nhớ được xu hướng nhiều giờ trước, tốt hơn RNN thường. Mô hình của em nhận 12 giờ chỉ số nóng bức gần nhất, qua hai tầng LSTM 64 và 32 đơn vị xen Dropout 0,2, rồi hai tầng Dense, cho ra 5 giá trị từ +1 đến +5 giờ. Tổng cộng 29.925 tham số. HeatWatch không dự báo mưa; LSTM chỉ dự báo chỉ số nóng bức, còn cảm biến mưa chỉ báo mưa thực tế tại trạm thật.");

  // ===== 16. Tiền xử lý & huấn luyện =====
  s = content("Tiền xử lý, chuẩn hóa Min-Max và huấn luyện", "MÔ HÌNH HỌC SÂU", SEC[2]);
  const prep = [
    ["Làm sạch", "Giữ T ∈ [−20; 80] °C, RH ∈ [0; 100] %; loại bản ghi lỗi"],
    ["Gom theo giờ", "Trung bình mỗi giờ; runtime mặc định KHÔNG nội suy (chỉ nội suy khe ≤ 2 giờ khi bật cờ)"],
    ["Cửa sổ trượt liên tục", "12 giờ vào → 5 giờ ra; bỏ cửa sổ có giờ bị đứt"],
    ["Chia theo thời gian", "80 % train / 20 % test (v1); nghiên cứu v2 ERA5-Land chia trên giờ gốc 70/15/15, 0 rò rỉ"],
    ["Chuẩn hóa Min-Max", "Fit trên tập train rồi áp cho test; fine-tune giữ scaler của pre-train"],
    ["Huấn luyện", "MSE + Adam, EarlyStopping (patience 6 / 5), validation_split 0,15, shuffle = False"],
  ];
  prep.forEach(([t, d], i) => {
    const y = 1.45 + i * 0.88;
    card(s, 0.6, y, 6.45, 0.78);
    num(s, i + 1, 0.78, y + 0.17, 0.44, i === 5 ? ORANGE : BLUE, { size: 13 });
    T(s, t, 1.4, y + 0.06, 5.5, 0.3, { fontSize: 13, bold: true, color: NAVY });
    T(s, d, 1.4, y + 0.37, 5.5, 0.38, { fontSize: 11, color: MUTED });
  });
  card(s, 7.3, 1.45, 5.43, 2.05);
  T(s, "Cửa sổ trượt: 12 giờ vào → 5 giờ ra", 7.5, 1.55, 5.0, 0.34, { fontSize: 13, bold: true, color: NAVY });
  for (let row = 0; row < 2; row++) {
    for (let j = 0; j < 17; j++) {
      const bx = 7.55 + (j + row) * 0.28, by = 2.05 + row * 0.42;
      if (bx > 12.5) continue;
      rect(s, bx, by, 0.24, 0.3, j < 12 ? (row ? "9CC3E6" : BLUE) : (row ? "F6B68C" : ORANGE));
    }
  }
  T(s, "12 giờ quá khứ (đầu vào)", 7.55, 2.95, 3.3, 0.28, { fontSize: 10.5, color: BLUE });
  T(s, "+1h … +5h (đầu ra)", 10.9, 2.95, 1.75, 0.28, { fontSize: 10.5, color: ORANGE });
  T(s, "Hàng dưới: cửa sổ kế tiếp dịch 1 giờ", 7.55, 3.2, 5.0, 0.25, { fontSize: 10, color: MUTED, italic: true });
  card(s, 7.3, 3.65, 5.43, 1.45);
  T(s, "Chuẩn hóa Min-Max", 7.5, 3.75, 5.0, 0.32, { fontSize: 13, bold: true, color: NAVY });
  formula(s, "f_minmax", 7.55, 4.18, 0.58);
  T(s, sub("x_min, x_max lấy từ tập train"), 10.25, 4.2, 2.35, 0.7, { fontSize: 11, color: MUTED, valign: "middle" });
  card(s, 7.3, 5.25, 5.43, 1.5);
  T(s, "Hàm mất mát MSE", 7.5, 5.35, 5.0, 0.32, { fontSize: 13, bold: true, color: NAVY });
  formula(s, "f_mse", 7.55, 5.75, 0.5);
  T(s, "Tối ưu Adam; dừng sớm khi val_loss không giảm", 10.05, 5.75, 2.55, 0.7, { fontSize: 11, color: MUTED, valign: "middle" });
  s.addNotes("Dữ liệu được làm sạch theo khoảng hợp lệ, gom trung bình theo giờ, nội suy khe trống tối đa 2 giờ. Sau đó cắt cửa sổ trượt 12 giờ vào, 5 giờ ra và chỉ lấy cửa sổ liên tục. Tập dữ liệu chia 80/20 theo thời gian, không xáo trộn, để mô hình không nhìn thấy tương lai. Min-Max chỉ fit trên tập train. Huấn luyện bằng hàm mất mát MSE, tối ưu Adam và dừng sớm khi sai số kiểm định không giảm.");

  // ===== 17. Công thức đánh giá =====
  s = content("Công thức đánh giá: MAE, RMSE, R² và tỷ lệ đạt ngưỡng", "MÔ HÌNH HỌC SÂU", SEC[2]);
  const ev = [
    ["MAE", "°C", "f_mae", "Sai lệch tuyệt đối trung bình giữa dự báo và thực tế: «trung bình lệch bao nhiêu độ». Càng nhỏ càng tốt."],
    ["RMSE", "°C", "f_rmse", "Căn bậc hai sai số bình phương trung bình; phạt nặng các lần lệch lớn. Luôn ≥ MAE, càng nhỏ càng tốt."],
    ["R²", "không đơn vị", "f_r2", "Tỷ lệ biến thiên được mô hình giải thích. 1 là hoàn hảo, 0 bằng đoán giá trị trung bình, có thể âm. Không phải «độ chính xác %»."],
    ["Tỷ lệ đạt ngưỡng P_ε", "%", "f_nguong", "Ngưỡng chính ε = 1 °C, tham chiếu 1,5 °C và 2 °C. Luôn ghi kèm ε vì đây là bài toán hồi quy liên tục."],
  ];
  ev.forEach(([n, u, f, d], i) => {
    const cx = 0.6 + (i % 2) * 6.17, cy = 1.45 + Math.floor(i / 2) * 2.67, w = 5.96, h = 2.5;
    card(s, cx, cy, w, h);
    T(s, sub(n), cx + 0.25, cy + 0.15, 3.6, 0.4, { fontSize: 16, bold: true, color: NAVY, valign: "middle" });
    rect(s, cx + w - 1.65, cy + 0.2, 1.4, 0.32, i === 3 ? ORANGE : LBLUE, { round: 0.05 });
    T(s, u, cx + w - 1.65, cy + 0.2, 1.4, 0.32, { fontSize: 11, bold: true, color: i === 3 ? WHITE : BLUE, align: "center", valign: "middle" });
    if (i < 3) {
      const sz = SIZES[f], kk = 0.55, fw = (sz.w / 300) * kk, fh = (sz.h / 300) * kk;
      formula(s, f, cx + 0.25 + (2.9 - fw) / 2, cy + 0.65 + (1.75 - fh) / 2, kk);
      T(s, d, cx + 3.28, cy + 0.65, 2.55, 1.75, { fontSize: 11.5, color: INK, valign: "middle" });
    } else {
      formula(s, f, cx + 0.3, cy + 0.68, 0.55);
      T(s, d, cx + 0.25, cy + 1.4, 5.45, 0.95, { fontSize: 11.5, color: INK });
    }
  });
  s.addNotes("Em dùng bốn chỉ số. MAE là sai lệch tuyệt đối trung bình, đơn vị độ C. RMSE phạt nặng các lần lệch lớn. R² cho biết mô hình giải thích được bao nhiêu phần biến thiên của dữ liệu; R² không phải là độ chính xác phần trăm. Tỷ lệ đạt ngưỡng là phần trăm số điểm dự báo có sai số tuyệt đối không quá epsilon; em luôn nói kèm epsilon, ngưỡng chính là 1 độ C. Mốc so sánh tối thiểu là Persistence: dự báo các giờ tới bằng đúng giá trị giờ hiện tại.");

  // ===== 18. Kết quả mô hình nền =====
  s = content("Kết quả mô hình nền (Pre-train) và trước Fine-tuning", "KẾT QUẢ THỰC NGHIỆM", SEC[2]);
  [["1,01 °C", "MAE"], ["1,40 °C", "RMSE"], ["0,7682", "R²"]].forEach(([v, l], i) => {
    const cx = 0.6 + i * 2.45;
    card(s, cx, 1.45, 2.3, 1.15);
    T(s, v, cx, 1.5, 2.3, 0.6, { fontFace: HEAD, fontSize: 26, bold: true, color: TEAL, align: "center", valign: "middle" });
    T(s, l + " · tập test nền 55.217 mẫu", cx + 0.1, 2.1, 2.1, 0.4, { fontSize: 10.5, color: MUTED, align: "center", valign: "middle" });
  });
  card(s, 7.95, 1.45, 4.78, 1.15, { fill: LOR, line: LOR });
  s.addImage({ data: await icon("FaTriangleExclamation", ORANGE), x: 8.12, y: 1.68, w: 0.4, h: 0.4 });
  T(s, "Đưa thẳng vào tập test Phú Hòa: R² giảm từ 0,77 (+1h) xuống −0,28 (+5h) → cần thích nghi địa phương.", 8.65, 1.45, 3.95, 1.15, { fontSize: 12, color: NAVY, valign: "middle" });
  fitImage(s, BD("c4_mo_hinh_nen.png"), 2469, 886, 0.6, 2.8, 12.13, 3.9, { frame: WHITE });
  s.addNotes("Trên tập test của dữ liệu nền với 55.217 mẫu, mô hình đạt MAE 1,01 độ, RMSE 1,40 độ, R² 0,7682. Sai số tăng dần theo mốc dự báo, mốc +1 giờ R² 0,92. Nhưng khi đưa thẳng mô hình này vào dữ liệu Phú Hòa, R² giảm mạnh và âm ở mốc +4, +5 giờ. Đó là lý do phải fine-tune.");

  // ===== 19. Fine-tune vs Persistence =====
  s = content("Kết quả Fine-tuning so với Persistence", "KẾT QUẢ THỰC NGHIỆM", SEC[2]);
  const hd = (t) => ({ text: t, options: { bold: true, color: WHITE, fill: { color: NAVY }, align: "center" } });
  const rowOpt = (fill, bold = false, color = INK, italic = false) => (t, i) => ({ text: t, options: { fill: { color: fill }, bold, color, italic, align: i ? "center" : "left" } });
  const rows19 = [
    ["Mô hình (tập test mô phỏng Phú Hòa, 1.065 điểm)", "MAE (°C)", "RMSE (°C)", "R²", "≤ 1 °C", "≤ 1,5 °C", "≤ 2 °C"].map(hd),
    [{ text: [{ text: "Persistence (ŷ = y" }, { text: "t", options: { subscript: true } }, { text: ")" }], options: { fill: { color: WHITE }, color: INK } },
      ...["2,82", "3,86", "0,0939", "32,30 % (344)", "43,38 % (462)", "52,11 % (555)"].map((t) => ({ text: t, options: { fill: { color: WHITE }, color: INK, align: "center" } }))],
    ["LSTM chưa fine-tune (pre-train)", "2,69", "3,54", "0,2371", "26,76 % (285)", "36,71 % (391)", "47,51 % (506)"].map(rowOpt("F7FAFD")),
    ["LSTM v1 sau fine-tune (đang chạy)", "1,90", "2,52", "0,6132", "35,02 % (373)", "50,89 % (542)", "64,04 % (682)"].map(rowOpt(LOR, true, NAVY)),
    ["(Tham chiếu) Nghiên cứu v2 trên test ERA5 2026", "1,49", "2,01", "0,7770", "46,86 %", "61,07 %", "72,41 %"].map(rowOpt(WHITE, false, MUTED, true)),
  ];
  s.addTable(rows19, { x: 0.6, y: 1.42, w: 12.13, colW: [4.0, 1.15, 1.15, 1.05, 1.6, 1.6, 1.58], rowH: 0.34, fontFace: BODY, fontSize: 11.5, valign: "middle", border: { type: "solid", pt: 0.75, color: LINE }, margin: [0.02, 0.08, 0.02, 0.08] });
  T(s, "Lưu ý trung thực: bảng trên đo trên tập mô phỏng (chưa kiểm chứng cảm biến thật ESP32_01); số trong ngoặc là số điểm / 1.065 điểm.", 0.6, 3.2, 12.13, 0.26, { fontSize: 10.2, color: MUTED, italic: true });
  fitImage(s, BD("c1_so_sanh_3_mo_hinh.png"), 2468, 880, 0.6, 3.5, 12.13, 3.25, { frame: WHITE });
  s.addNotes("Trên cùng tập test Phú Hòa gồm 213 cửa sổ, tức 1.065 điểm dự báo. Persistence có MAE 2,82 độ. Mô hình nền chưa tinh chỉnh chỉ tốt hơn một chút, 2,69 độ. Sau fine-tune, MAE còn 1,90 độ, RMSE 2,52, R² 0,6132. Với ngưỡng sai số 1 độ C, 35,02 phần trăm điểm dự báo đạt; với ngưỡng 2 độ C là 64,04 phần trăm. Em nhấn mạnh đây là tỷ lệ đạt ngưỡng, không phải độ chính xác.");

  // ===== 20. Theo mốc dự báo =====
  s = content("Sai số và tỷ lệ đạt ngưỡng theo mốc +1h … +5h", "KẾT QUẢ THỰC NGHIỆM", SEC[2]);
  fitImage(s, BD("c6_nguong_va_mae_theo_moc.png"), 1367, 649, 0.6, 1.42, 5.96, 2.83, { frame: WHITE });
  fitImage(s, BD("c7_du_bao_vs_thuc_te_nho.png"), 1368, 649, 6.77, 1.42, 5.96, 2.83, { frame: WHITE });
  const rows20 = [
    ["Mốc (213 mẫu mô phỏng/mốc)", "MAE (°C)", "RMSE (°C)", "R²", "≤ 1 °C", "≤ 1,5 °C", "≤ 2 °C"].map(hd),
    ["+1 giờ", "1,22", "1,64", "0,8333", "52,58 % (112)", "68,54 % (146)", "82,16 % (175)"].map(rowOpt(LOR, true, NAVY)),
    ["+2 giờ", "1,72", "2,26", "0,6861", "38,97 % (83)", "56,34 % (120)", "67,14 % (143)"].map(rowOpt(WHITE)),
    ["+3 giờ", "2,05", "2,65", "0,5738", "32,86 % (70)", "46,95 % (100)", "58,22 % (124)"].map(rowOpt("F7FAFD")),
    ["+4 giờ", "2,17", "2,82", "0,5171", "29,11 % (62)", "45,07 % (96)", "59,15 % (126)"].map(rowOpt(WHITE)),
    ["+5 giờ", "2,37", "2,99", "0,4611", "21,60 % (46)", "37,56 % (80)", "53,52 % (114)"].map(rowOpt("F7FAFD")),
    ["Tổng thể 5 giờ", "1,90", "2,52", "0,6132", "35,02 % (373)", "50,89 % (542)", "64,04 % (682)"].map(rowOpt(LBLUE, true, NAVY)),
  ];
  s.addTable(rows20, { x: 0.6, y: 4.42, w: 12.13, colW: [2.5, 1.45, 1.45, 1.3, 1.81, 1.81, 1.81], rowH: 0.31, fontFace: BODY, fontSize: 11.5, valign: "middle", border: { type: "solid", pt: 0.75, color: LINE }, margin: [0.02, 0.08, 0.02, 0.08] });
  s.addNotes("Sai số tăng dần theo mốc dự báo, đúng với bản chất dự báo chuỗi thời gian. Mốc +1 giờ tốt nhất: MAE 1,22 độ, R² 0,8333, 52,58 phần trăm điểm có sai số không quá 1 độ và 82,16 phần trăm không quá 2 độ. Đến mốc +5 giờ, tỷ lệ trong 1 độ còn 21,60 phần trăm. Biểu đồ bên phải cho thấy đường dự báo +1 giờ bám sát đường thực tế, trong khi Persistence bị trễ pha.");

  // ===== 21. Website =====
  pres.addSection({ title: SEC[3] });
  s = content("Website công khai “/” và trang quản trị “/admin”", "ỨNG DỤNG", SEC[3]);
  fitImage(s, A("web_cong_khai_dau.png"), 2160, 1350, 0.6, 1.45, 5.96, 3.73, { frame: WHITE });
  fitImage(s, A("admin_dau.png"), 2160, 1350, 6.77, 1.45, 5.96, 3.73, { frame: WHITE });
  [["Trang công khai “/”", ["Bản đồ vệ tinh Esri giữ nhãn Hoàng Sa – Trường Sa, 5 màu NOAA, nhãn trạm mô phỏng", "Thời tiết từ trạm đo (bán kính 3 km), chọn 5 mốc dự báo LSTM (+1h…+5h)", "Lịch sử, biểu đồ, xuất CSV và cảnh báo theo đợt (chỉ trạm thật)"]],
    ["Trang quản trị “/admin”", ["Đăng nhập phiên + CSRF; quản lý thiết bị và mục Người dùng (tài khoản Telegram/Zalo)", "Chẩn đoán phần cứng, lịch sử, xuất CSV và thẻ tiến độ dữ liệu trạm thật", "Bảng chỉ số LSTM (ghi rõ dữ liệu mô phỏng, chưa kiểm chứng trên cảm biến thật)"]]].forEach(([t, items], i) => {
    const cx = 0.6 + i * 6.17;
    T(s, t, cx, 5.32, 5.96, 0.34, { fontSize: 14, bold: true, color: NAVY });
    T(s, bullets(items, { gap: 3 }), cx, 5.7, 5.96, 1.15, { fontSize: 11, color: INK });
  });
  s.addNotes("Đây là giao diện website. Bên trái là trang công khai: bản đồ vệ tinh Esri giữ nhãn Hoàng Sa, Trường Sa, tô 5 màu theo thang NOAA và gắn nhãn rõ trạm mô phỏng; hiển thị thời tiết trực tiếp từ trạm đo trong bán kính 3 km, bộ chọn 5 mốc dự báo LSTM từ +1 đến +5 giờ, lịch sử và cảnh báo theo đợt. Phần tìm đường đã đưa riêng lên app di động. Bên phải là trang quản trị sau khi đăng nhập: quản lý thiết bị, mục Người dùng quản lý tài khoản Telegram/Zalo, chẩn đoán phần cứng, thẻ theo dõi dữ liệu trạm thật và bảng chỉ số LSTM.");

  // ===== 22. Flutter =====
  s = content("Ứng dụng di động đa nền tảng Flutter", "ỨNG DỤNG", SEC[3]);
  const apps = [["app_mo_dau.png", "Thời tiết"], ["app_ban_do.png", "Bản đồ điểm đo"], ["app_canh_bao.png", "Cảnh báo"], ["app_cai_dat.png", "Cài đặt"], ["app_tro_ly_tra_loi.png", "Trợ lý giọng nói"]];
  apps.forEach(([f, t], i) => {
    const cx = 1.06 + i * 2.31;
    fitImage(s, A(f), 1030, 2230, cx, 1.42, 1.96, 4.25, { frame: "C9D6E3" });
    T(s, t, cx - 0.15, 5.76, 2.26, 0.32, { fontSize: 12.5, bold: true, color: NAVY, align: "center" });
  });
  ["4 tab · 5 màu NOAA", "Tài khoản SĐT", "Sáng/Tối · VI/EN", "Tìm đường tránh nóng", "Thông báo nền Android", "«Xin chào trợ lý»"].forEach((t, i) => {
    const cx = 0.6 + i * 2.045;
    rect(s, cx, 6.25, 1.9, 0.48, i % 2 ? LTEAL : LBLUE, { round: 0.08 });
    T(s, t, cx, 6.25, 1.9, 0.48, { fontSize: 10.5, bold: true, color: i % 2 ? TEAL : BLUE, align: "center", valign: "middle" });
  });
  s.addNotes("Ứng dụng viết bằng Flutter nên chạy được trên Android, Web và iOS. Có bốn tab: Thời tiết (với chọn 5 mốc dự báo +1h đến +5h), Bản đồ (kèm tìm đường tránh nóng và dẫn đường xe máy), Cảnh báo (gộp theo đợt, chỉ trạm thật), Cài đặt (có thẻ Tài khoản ở trên cùng để đăng ký/đăng nhập bằng số điện thoại cho Telegram/Zalo). Hỗ trợ Sáng, Tối, song ngữ Việt Anh, thông báo nền Android và gọi trợ lý bằng câu Xin chào trợ lý hoặc Hey trợ lý.");

  // ===== 23. Tìm đường =====
  s = content("Tìm đường tránh nóng (trên App) và dẫn đường từng bước", "ỨNG DỤNG", SEC[3]);
  const mp = fitImage(s, A("web_tim_duong_ban_do_cat.png"), 1108, 717, 0.6, 1.42, 5.6, 3.62, { frame: WHITE });
  T(s, "Minh họa 3 tuyến Valhalla xe máy; tính năng tìm & dẫn đường hiện đặt riêng trên App Flutter.", 0.6, mp.y + mp.h + 0.1, 5.6, 0.3, { fontSize: 10, italic: true, color: MUTED });
  card(s, 0.6, 5.55, 5.6, 1.2);
  formula(s, "f_diem_tuyen", 0.8, 5.6, 0.5);
  T(s, "E = phút phơi nhiễm nóng bức (đã bỏ trọng số mưa 40 %). Nóng: 0 khi HI < 32 °C, 0,35 + 0,65·(HI − 32)/9 khi HI ≥ 32 (tối đa 1 ở 41 °C).", 0.8, 6.15, 5.25, 0.56, { fontSize: 10.2, color: INK });
  const rt = [
    ["FaRoute", "Valhalla tìm tối đa 3 tuyến xe máy", "Tuyến mặc định, tuyến ngắn nhất, tuyến tránh cao tốc, trạm thu phí, phà; chọn tuyến trên App"],
    ["FaSliders", "Chia đoạn theo thời gian di chuyển", "Số đoạn = min(24, max(1, ⌈km/2⌉, ⌈giây/300⌉)): mỗi đoạn ≤ 2 km hoặc 5 phút"],
    ["FaTemperatureHigh", "HI từ trạm IoT & báo mưa thực tế", "Ưu tiên trạm thật ≤ 2 km (số đo ≤ 15 phút → LSTM 1–5 h), sau đó mới trạm mô phỏng; KHÔNG Open-Meteo. Trạm thật báo mưa → thông báo"],
    ["FaBullseye", "Xếp hạng chỉ theo nóng bức", "S nhỏ nhất → Đề xuất; E nhỏ nhất → Ít nóng nhất; ngắn nhất → Ngắn nhất. Thiếu dữ liệu → nêu rõ lý do & tỉ lệ đoạn có số liệu"],
    ["FaMotorcycle", "Dẫn đường từng bước trên App", "Icon xe máy + cờ đích, đọc hướng dẫn giọng nói; lệch tuyến 2 lần → tự tìm lại; giờ khởi hành tối đa +5 giờ"],
  ];
  for (let i = 0; i < rt.length; i++) {
    const y = 1.42 + i * 1.07;
    card(s, 6.45, y, 6.28, 0.97);
    await badge(s, rt[i][0], 6.6, y + 0.21, 0.55, i === 3 ? ORANGE : (i % 2 ? TEAL : BLUE));
    T(s, rt[i][1], 7.3, y + 0.07, 5.3, 0.3, { fontSize: 12.2, bold: true, color: NAVY });
    T(s, rt[i][2], 7.3, y + 0.38, 5.3, 0.57, { fontSize: 10.5, color: MUTED });
  }
  s.addNotes("Tính năng mở rộng trên ứng dụng Flutter: tìm đường tránh nóng và dẫn đường từng bước cho xe máy. Valhalla trả tối đa ba tuyến. Mỗi tuyến chia đoạn tối đa 2 km hoặc 5 phút và lấy chỉ số nóng bức đúng giờ xe đi qua: luôn ưu tiên trạm thật ESP32 trong bán kính 2 km (số đo hiện tại rồi dự báo LSTM 1 đến 5 giờ), chỉ dùng trạm mô phỏng khi không có trạm thật, không còn dùng Open-Meteo. Xếp hạng tuyến chỉ tính theo mức phơi nhiễm nóng bức (60 phần trăm), thời gian (25 phần trăm) và quãng đường (15 phần trăm); cảm biến mưa của trạm thật quanh tuyến chỉ dùng để hiện thông báo mưa thực tế, không dự báo mưa.");

  // ===== 24. Trợ lý giọng nói =====
  s = content("Trợ lý giọng nói AI: kiến trúc lai bộ luật + Gemini", "ỨNG DỤNG", SEC[3]);
  const va = [["FaMicrophone", "Gọi «Xin chào trợ lý»", "hoặc «Hey trợ lý» / nút mic"], ["FaWaveSquare", "Nhận giọng nói", "speech_to_text trên máy"], ["FaPaperPlane", "Gửi /api/assistant", "kèm ngữ cảnh (không gửi SĐT/token)"]];
  for (let i = 0; i < 3; i++) {
    const cx = 0.6 + i * 3.2;
    card(s, cx, 1.45, 2.95, 0.88);
    await badge(s, va[i][0], cx + 0.15, 1.6, 0.56, BLUE);
    T(s, va[i][1], cx + 0.82, 1.5, 2.05, 0.4, { fontSize: 11.8, bold: true, color: NAVY, valign: "middle" });
    T(s, va[i][2], cx + 0.82, 1.88, 2.05, 0.35, { fontSize: 10.2, color: MUTED });
    if (i < 2) arrow(s, cx + 2.97, 1.89, cx + 3.18, 1.89, BLUE, { width: 2 });
  }
  card(s, 0.6, 2.58, 4.5, 1.8, { fill: LBLUE, line: BLUE });
  T(s, "1. Bộ luật tiếng Việt (chạy trước)", 0.8, 2.66, 4.2, 0.34, { fontSize: 12.5, bold: true, color: BLUE });
  T(s, bullets(["Từ chối câu ngoài phạm vi, việc ngoài app", "Chưa rõ ý → hỏi lại (intent, confirm_route, confirm_weather, plan_time, confirm_origin)", "Mở Cài đặt khi nhờ bật cảnh báo Telegram/Zalo"], { gap: 3 }), 0.8, 3.04, 4.15, 1.3, { fontSize: 10.6, color: INK });
  card(s, 5.4, 2.58, 4.5, 1.8, { fill: LOR, line: ORANGE });
  T(s, "2. Gemini API (gemini-3.5-flash-lite)", 5.6, 2.66, 4.2, 0.34, { fontSize: 12.2, bold: true, color: ORANGE });
  T(s, bullets(["REST API (gói miễn phí), đầu ra JSON theo schema, 78 câu mẫu nghiệp vụ", "Mọi đề xuất qua _enforce kiểm tra; lỗi / 429 tự dùng bộ luật", "Đánh giá thật 284 câu: 78/78 mẫu (100 %), tổng 253/284 (89,1 %)"], { gap: 3 }), 5.6, 3.04, 4.15, 1.3, { fontSize: 10.6, color: INK });
  arrow(s, 5.1, 3.48, 5.38, 3.48, NAVY, { width: 2 });
  T(s, "8 thao tác điều khiển app", 0.6, 4.54, 5, 0.28, { fontSize: 12, bold: true, color: NAVY });
  ["rain_route", "weather_at", "open_tab", "locate_me", "nav_start", "nav_stop", "reroute", "answer"].forEach((t, i) => {
    const cx = 0.6 + (i % 4) * 2.34, cy = 4.88 + Math.floor(i / 4) * 0.42;
    rect(s, cx, cy, 2.2, 0.34, WHITE, { round: 0.05, line: LINE });
    T(s, t, cx, cy, 2.2, 0.34, { fontFace: MONO, fontSize: 10.5, bold: true, color: TEAL, align: "center", valign: "middle" });
  });
  rect(s, 0.6, 5.85, 9.3, 0.9, LTEAL, { round: 0.06 });
  s.addImage({ data: await icon("FaVolumeHigh", TEAL), x: 0.78, y: 6.12, w: 0.36, h: 0.36 });
  T(s, "Giọng đọc máy chủ: Edge TTS (vi-VN-HoaiMyNeural), mất mạng tự chuyển Piper offline. Giới hạn 20 câu/phút; tự tắt sau 12 s im lặng; quên ngữ cảnh sau 5 phút.", 1.25, 5.85, 8.55, 0.9, { fontSize: 11.2, color: NAVY, valign: "middle" });
  fitImage(s, A("app_tro_ly_tra_loi.png"), 1030, 2230, 10.15, 1.42, 2.58, 5.33, { frame: "C9D6E3" });
  s.addNotes("Trợ lý giọng nói dùng kiến trúc lai giữa bộ luật tiếng Việt và Gemini API (mặc định gemini-3.5-flash-lite, gói miễn phí). Câu nói đi qua bộ luật trước để từ chối câu ngoài phạm vi và hỏi lại khi chưa rõ ý; không bao giờ gửi số điện thoại hay token tài khoản ra ngoài. Sau đó Gemini đề xuất thao tác dưới dạng JSON theo schema kèm 78 câu mẫu nghiệp vụ, và lớp _enforce trên máy chủ kiểm tra lại để tránh bịa số đo hay thực hiện sai điều kiện. Đánh giá thực tế trên 284 câu với Gemini thật đạt 78/78 câu mẫu (100 phần trăm) và tổng 253/284 câu đúng (89,1 phần trăm); nếu lỗi mạng hoặc 429 thì tự chuyển về bộ luật (284/284). Giọng đọc dùng Edge TTS, mất mạng chuyển sang Piper offline.");

  // ===== 25. Cảnh báo =====
  s = content("Thang 5 mức NOAA và cảnh báo đa kênh theo tài khoản", "ỨNG DỤNG", SEC[3]);
  card(s, 0.6, 1.45, 7.55, 5.3);
  const X = (t) => 0.95 + (t - 20) * (6.85 / 40);
  T(s, "Thang NOAA / NWS (5 mức — thống nhất toàn hệ thống)", 0.85, 1.58, 7.1, 0.34, { fontSize: 13, bold: true, color: NAVY });
  const noaa = [[20, 27, "0D9488", "An toàn"], [27, 32, "CA8A04", "Thận trọng"], [32, 41, "EA580C", "Rất thận trọng"], [41, 54, "DC2626", "Nguy hiểm"], [54, 60, "9F1239", "Cực kỳ nguy hiểm"]];
  noaa.forEach(([a, b, c, t]) => {
    rect(s, X(a), 2.0, X(b) - X(a), 0.5, c, { line: WHITE, lw: 1 });
    T(s, t, X(a) - 0.04, 2.54, X(b) - X(a) + 0.08, 0.44, { fontSize: 9.5, color: INK, align: "center" });
  });
  T(s, "Ngưỡng kích hoạt cảnh báo trong HeatWatch", 0.85, 3.18, 7.1, 0.34, { fontSize: 13, bold: true, color: NAVY });
  const triggers = [[20, 32, "0D9488", "Theo dõi bình thường"], [32, 41, "EA580C", "Tab Cảnh báo · Chuông · App nền"], [41, 60, "DC2626", "Đẩy Bot Telegram & Zalo (mặc định)"]];
  triggers.forEach(([a, b, c, t]) => {
    rect(s, X(a), 3.6, X(b) - X(a), 0.5, c, { line: WHITE, lw: 1 });
    T(s, t, X(a) + 0.04, 3.6, X(b) - X(a) - 0.08, 0.5, { fontSize: 9.6, bold: true, color: WHITE, align: "center", valign: "middle" });
  });
  [27, 32, 41, 54].forEach((t) => {
    if (t === 32 || t === 41) [[1.93, 0.64], [3.53, 0.64]].forEach(([y0, h0]) => s.addShape(S.LINE, { x: X(t), y: y0, w: 0, h: h0, line: { color: NAVY, width: 1.5, dashType: "dash" } }));
    T(s, `${t}`, X(t) - 0.3, 4.18, 0.6, 0.26, { fontSize: 10.5, bold: t === 32 || t === 41, color: t === 32 || t === 41 ? NAVY : MUTED, align: "center" });
  });
  T(s, "°C", 7.45, 4.18, 0.5, 0.26, { fontSize: 10.5, color: MUTED });
  T(s, bullets(["Một nguồn chuẩn duy nhất (backend/heat_levels.py) dùng chung cho ESP32, Web (5 màu), App, trợ lý và bot", "Tab Cảnh báo, chuông và thông báo nền kích hoạt từ 32 °C (Rất thận trọng), gộp các bản tin liên tiếp thành đợt", "Telegram/Zalo gửi mặc định từ 41 °C (Nguy hiểm), đổi được qua ALERT_HEAT_INDEX trong .env"], { gap: 8 }), 0.85, 4.62, 7.1, 2.0, { fontSize: 12.2, color: INK });
  const ch = [
    ["FaBolt", "SSE thời gian thực", "Web/App nhận số đo ngay; SSE bỏ qua trạm mô phỏng trừ khi đang xem đúng trạm đó"],
    ["FaMobileScreen", "Thông báo nền Android", "Workmanager kiểm tra định kỳ (từ 32 °C, chỉ trạm thật); cùng trạm giãn cách 60 phút"],
    ["FaTelegram", "Tài khoản & Telegram / Zalo", "Đăng ký SĐT + mật khẩu (token 30 ngày), liên kết mã 6 số, quên MK qua bot/admin; giãn cách 30 phút"],
    ["FaShieldHalved", "Trung thực nguồn cảnh báo", "Chỉ trạm thật kích hoạt bot; cảm biến bụi chưa hiệu chuẩn (DUST_CALIBRATED=0) không gửi cảnh báo bụi"],
  ];
  for (let i = 0; i < ch.length; i++) {
    const y = 1.45 + i * 1.34;
    card(s, 8.4, y, 4.33, 1.22);
    await badge(s, ch[i][0], 8.55, y + 0.2, 0.55, i === 2 ? ORANGE : (i % 2 ? TEAL : BLUE));
    T(s, ch[i][1], 9.25, y + 0.1, 3.35, 0.3, { fontSize: 12.2, bold: true, color: NAVY });
    T(s, ch[i][2], 9.25, y + 0.41, 3.35, 0.77, { fontSize: 10.6, color: MUTED });
  }
  s.addNotes("Hệ thống áp dụng thống nhất thang 5 mức chuẩn NOAA từ một nguồn duy nhất trong backend/heat_levels.py cho cả ESP32, Web, App, trợ lý và bot: dưới 27 là An toàn, 27 đến 32 Thận trọng, 32 đến 41 Rất thận trọng, 41 đến 54 Nguy hiểm và từ 54 trở lên Cực kỳ nguy hiểm. Tab Cảnh báo, chuông và thông báo nền Android kích hoạt từ 32 độ và gộp bản tin liên tiếp thành đợt. Riêng bot Telegram và Zalo yêu cầu đăng nhập tài khoản số điện thoại, gửi mặc định từ 41 độ kèm tên trạm, tọa độ và giờ đo; chỉ trạm thật mới gửi bot và không cảnh báo bụi khi chưa hiệu chuẩn.");

  // ===== 26. Kết quả triển khai =====
  pres.addSection({ title: SEC[4] });
  s = content("Kết quả triển khai thực nghiệm và kiểm thử tự động", "KẾT QUẢ VÀ KẾT LUẬN", SEC[4]);
  const st = [
    ["6/6", "module hoạt động: SHT31, OLED, 4G, GPS, mưa, bụi", TEAL],
    ["31/31", "CSQ: cường độ sóng 4G tối đa", BLUE],
    ["19", "vệ tinh GPS · HDOP 0,6", TEAL],
    ["89,1 %", "trợ lý Gemini thật (253/284; 78/78 mẫu)", BLUE],
    ["410", "test backend Python đạt (18 bộ test)", ORANGE],
    ["272", "test Flutter đạt (+2 bỏ qua, analyze sạch)", ORANGE],
  ];
  st.forEach(([v, l, c], i) => {
    const cx = 0.6 + (i % 3) * 2.68, cy = 1.45 + Math.floor(i / 3) * 1.72;
    card(s, cx, cy, 2.52, 1.58);
    T(s, v, cx + 0.1, cy + 0.12, 2.32, 0.72, { fontFace: HEAD, fontSize: 30, bold: true, color: c, align: "center", valign: "middle" });
    T(s, l, cx + 0.15, cy + 0.88, 2.22, 0.62, { fontSize: 10.6, color: MUTED, align: "center" });
  });
  card(s, 0.6, 4.98, 7.88, 1.77, { fill: LBLUE, line: LBLUE });
  T(s, bullets(["Trợ lý Gemini (gemini-3.5-flash-lite): 100 % đúng trên 78 câu mẫu nghiệp vụ; bộ luật dự phòng đạt 284/284", "Kiểm thử tự động đầy đủ tài khoản SĐT, thang 5 mức NOAA, tìm đường tránh nóng, trạm mô phỏng & kịch bản biên", "Đã nạp firmware thang NOAA lên ESP32_01, kiểm tra Web/Admin/App bản web trên Chrome và build APK release"], { gap: 8 }), 0.85, 5.1, 7.45, 1.55, { fontSize: 11.8, color: NAVY });
  fitImage(s, A("admin_chan_doan_cat.png"), 1166, 1235, 8.75, 1.45, 3.98, 4.6, { frame: WHITE });
  T(s, "Hộp thoại chẩn đoán trạm ESP32_01 trên trang quản trị (CSQ 31/31, 19 vệ tinh GPS).", 8.75, 6.2, 3.98, 0.55, { fontSize: 10, italic: true, color: MUTED, align: "center" });
  s.addNotes("Trạm thật ESP32_01 chạy ổn định cả 6 module, đã nạp firmware mới theo thang 5 mức NOAA, sóng 4G đạt CSQ 31 trên 31, GPS bắt 19 vệ tinh với HDOP 0,6. Về kiểm thử tự động, toàn bộ hệ thống đạt 410 test backend (18 bộ test) và 272 test Flutter, flutter analyze không báo lỗi. Đánh giá trực tiếp trợ lý dùng Gemini thật (gemini-3.5-flash-lite) đạt 78 trên 78 câu mẫu nghiệp vụ và tổng 253 trên 284 câu đúng (89,1 phần trăm).");

  // ===== 27. Đối chiếu đề cương =====
  s = content("Đối chiếu kết quả đạt được với đề cương", "KẾT QUẢ VÀ KẾT LUẬN", SEC[4]);
  const stCell = (t, c) => ({ text: t, options: { bold: true, color: WHITE, fill: { color: c }, align: "center" } });
  const c27 = (t, o = {}) => ({ text: t, options: { color: INK, ...o } });
  const rows27 = [
    ["", "Nội dung theo đề cương", "Kết quả đạt được", "Đánh giá"].map(hd),
    [c27("01", { bold: true, color: ORANGE, align: "center" }), c27("Thiết bị IoT đo nhiệt độ, độ ẩm tại khu vực đèn tín hiệu"), c27("ESP32_01 ổn định 6/6 module, 4G, GPS, mưa, bụi (ghi rõ chưa hiệu chuẩn), vỏ in 3D"), stCell("Đạt + mở rộng", TEAL)],
    [c27("02", { bold: true, color: ORANGE, align: "center" }), c27("Tính chỉ số nóng bức, mức cảnh báo, hiển thị OLED"), c27("Steadman + Rothfusz và thang 5 mức NOAA đồng bộ từ ESP32 đến Web, App, bot"), stCell("Đạt", BLUE)],
    [c27("03", { bold: true, color: ORANGE, align: "center" }), c27("Truyền Internet, lưu MySQL, LSTM dự báo 5 giờ"), c27("4G/MQTT → Flask → MySQL 6 bảng; LSTM v1 đang chạy + nghiên cứu v2 ERA5-Land 5 năm"), stCell("Đạt", BLUE)],
    [c27("04", { bold: true, color: ORANGE, align: "center" }), c27("Website quản lý, theo dõi, dự báo, cảnh báo"), c27("Trang công khai 5 màu NOAA + /admin bảo mật, quản lý người dùng, tiến độ dữ liệu thật"), stCell("Đạt", BLUE)],
    [c27("05", { bold: true, color: ORANGE, align: "center" }), c27("Ứng dụng di động xem điểm đo, dự báo, cảnh báo"), c27("Flutter 4 tab + tìm đường tránh nóng, dẫn đường, trợ lý Gemini, tài khoản Telegram/Zalo"), stCell("Vượt đề cương", ORANGE)],
    [c27("06", { bold: true, color: ORANGE, align: "center" }), c27("Đánh giá MAE, RMSE, R², tỷ lệ ≤ 1 °C; kiểm thử"), c27("MAE 1,90 °C trên tập mô phỏng (Persistence 2,82 °C); 682 test tự động; Gemini 253/284"), stCell("Đạt", BLUE)],
  ];
  s.addTable(rows27, { x: 0.6, y: 1.45, w: 12.13, colW: [0.65, 3.75, 5.93, 1.8], rowH: [0.42, 0.72, 0.72, 0.72, 0.72, 0.72, 0.72], fontFace: BODY, fontSize: 11.8, valign: "middle", border: { type: "solid", pt: 0.75, color: LINE }, fill: { color: WHITE }, margin: [0.03, 0.1, 0.03, 0.1] });
  s.addNotes("Đối chiếu với đề cương, cả sáu nội dung đều đạt. Nội dung 01 đạt và mở rộng thêm mưa, bụi, GPS. Nội dung 02 thống nhất thang 5 mức NOAA toàn hệ thống. Nội dung 05 vượt đề cương với tìm đường tránh nóng, dẫn đường từng bước, trợ lý giọng nói Gemini và tài khoản cảnh báo Telegram, Zalo. Nội dung 06 đạt 682 test tự động (410 backend, 272 Flutter) cùng đánh giá mô hình LSTM và đánh giá thực tế trợ lý Gemini.");

  // ===== 28. Hạn chế & hướng phát triển =====
  s = content("Hạn chế thực tế và hướng phát triển", "KẾT QUẢ VÀ KẾT LUẬN", SEC[4]);
  const lim = [
    ["FaTriangleExclamation", "Hạn chế", ORANGE, ["Tập fine-tune v1 là mô phỏng Open-Meteo + AR(1); trạm thật ESP32_01 chưa chạy đủ 7 ngày liên tục để kiểm định độc lập", "Cảm biến bụi GP2Y1010 chưa hiệu chuẩn (chỉ tham khảo); chưa ghi nhận thử nghiệm thực tế trên điện thoại thật (mic, GPS, nền)", "LSTM đơn biến; mới 1 trạm thật (8 trạm mô phỏng chỉ minh họa, tự dừng khi trạm thật tắt)", "MQTT đang dùng broker công khai; bộ đếm chống dò & mã quên mật khẩu lưu trong RAM Flask"]],
    ["FaSeedling", "Hướng phát triển", TEAL, ["Chạy ESP32_01 liên tục ≥ 7 ngày rồi chấm đối đầu v1 vs v2 bằng evaluate_real_station.py", "Hiệu chuẩn cảm biến bụi, nâng cấp LSTM đa biến (thêm gió, mưa, giờ trong ngày)", "Thiết kế PCB chống nhiễu, pin LiFePO4 + năng lượng mặt trời, vỏ IP65 và nhân rộng trạm thật", "Chuyển bộ đếm tài khoản sang MySQL, triển khai HTTPS và broker MQTT riêng có xác thực TLS"]],
  ];
  for (let i = 0; i < 2; i++) {
    const cx = 0.6 + i * 6.17;
    card(s, cx, 1.45, 5.96, 5.3);
    await badge(s, lim[i][0], cx + 0.25, 1.65, 0.62, lim[i][2]);
    T(s, lim[i][1], cx + 1.05, 1.65, 4.6, 0.62, { fontSize: 17, bold: true, color: NAVY, valign: "middle" });
    s.addShape(S.LINE, { x: cx + 0.25, y: 2.47, w: 5.46, h: 0, line: { color: lim[i][2], width: 1.5 } });
    T(s, bullets(lim[i][3], { gap: 12 }), cx + 0.25, 2.68, 5.5, 3.95, { fontSize: 13.2, color: INK });
  }
  s.addNotes("Em xin nêu thẳng các hạn chế hiện tại. Tập fine-tune của mô hình v1 là dữ liệu mô phỏng Open-Meteo cộng AR(1), còn trạm thật ESP32_01 chưa chạy đủ 7 ngày liên tục để kiểm định độc lập. Cảm biến bụi chưa hiệu chuẩn nên chỉ hiển thị tham khảo; các tính năng micro, dẫn đường GPS và thông báo nền chưa được thử ghi nhận trên điện thoại thật. Ngoài ra MQTT đang dùng broker công khai và bộ đếm đăng nhập sai tạm nằm trong RAM. Hướng phát triển là chạy trạm thật liên tục để chấm lại v1 và v2, hiệu chuẩn bụi, hoàn thiện PCB năng lượng mặt trời và triển khai broker MQTT riêng có TLS cùng HTTPS.");

  // ===== 29. Kết luận =====
  s = pres.addSlide({ masterName: "NEN_TOI", sectionTitle: SEC[4] });
  s.addShape(S.OVAL, { x: 10.6, y: -2.6, w: 4.4, h: 4.4, fill: { color: TEAL, transparency: 84 }, line: { color: TEAL, transparency: 60, width: 1 } });
  T(s, "KẾT LUẬN", 0.75, 0.8, 6, 0.4, { fontSize: 14, bold: true, color: ORANGE, charSpacing: 3 });
  const kl = [
    "Hoàn thành hệ thống end-to-end: trạm ESP32 4G (thang 5 mức NOAA) → Flask/MySQL → Website và ứng dụng Flutter.",
    "LSTM v1 đạt MAE 1,90 °C trên tập đối chứng mô phỏng (Persistence 2,82 °C); tách riêng nghiên cứu LSTM v2 trên 5 năm ERA5-Land.",
    "Mở rộng tìm đường tránh nóng, dẫn đường từng bước, trợ lý giọng nói Gemini (89,1 % trên 284 câu) và tài khoản cảnh báo Telegram/Zalo.",
  ];
  for (let i = 0; i < kl.length; i++) {
    const y = 1.45 + i * 1.32;
    await badge(s, "FaCheck", 0.75, y + 0.05, 0.55, TEAL);
    T(s, kl[i], 1.55, y, 6.5, 1.15, { fontSize: 14.5, color: WHITE });
  }
  T(s, "Em xin chân thành cảm ơn!", 8.6, 2.3, 4.2, 1.4, { fontFace: HEAD, fontSize: 32, bold: true, color: WHITE });
  T(s, "Kính mong nhận được ý kiến đóng góp của Quý Thầy Cô trong Hội đồng.", 8.6, 3.8, 4.1, 0.9, { fontSize: 15, color: SOFT });
  rect(s, 8.6, 4.85, 1.2, 0.06, ORANGE);
  T(s, "Lê Đức Tiến · 2224802010896 · D22CNTT03\nGVHD: ThS. Trần Nhật Nam", 8.6, 5.05, 4.2, 0.7, { fontSize: 12, color: SOFT });
  s.addNotes("Tóm lại, em đã hoàn thành hệ thống từ trạm đo ESP32 4G áp dụng thang 5 mức NOAA đến máy chủ, website và ứng dụng di động; xây dựng mô hình LSTM dự báo 5 giờ và kiểm chứng bổ sung với 5 năm dữ liệu ERA5-Land; cùng các tính năng mở rộng như tìm đường tránh nóng, dẫn đường từng bước, trợ lý giọng nói dùng Gemini API và tài khoản cảnh báo Telegram, Zalo. Em xin chân thành cảm ơn thầy Trần Nhật Nam và Quý Thầy Cô trong Hội đồng đã lắng nghe.");

  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("Đã ghi", OUT);
}

(async () => {
  // Icon dùng qua cache ở slide 14.
  await icon("FaLightbulb", TEAL);
  await icon("FaLightbulb", ORANGE);
  await build();
})().catch((e) => { console.error(e); process.exit(1); });
