package com.example.he_thong_nong_buc

import android.Manifest
import android.app.Activity
import android.content.ActivityNotFoundException
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.location.Location
import android.location.LocationListener
import android.location.LocationManager
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.provider.Settings
import androidx.core.content.FileProvider
import java.io.File
import java.io.FileInputStream
import java.security.MessageDigest
import com.google.android.gms.common.api.ResolvableApiException
import com.google.android.gms.location.LocationCallback
import com.google.android.gms.location.LocationRequest
import com.google.android.gms.location.LocationResult
import com.google.android.gms.location.LocationServices
import com.google.android.gms.location.LocationSettingsRequest
import com.google.android.gms.location.Priority
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.EventChannel
import io.flutter.plugin.common.MethodChannel

class MainActivity : FlutterActivity() {
    private companion object {
        const val GOOD_ACCURACY_M = 15f
        const val REFINE_MS = 15000L
        const val QUICK_REFINE_MS = 2000L
        const val LAST_WAIT_MS = 7000L
        const val MAX_FIX_AGE_MS = 10000L
    }
    private val permissionCode = 4201
    private val settingsCode = 4202
    private val handler = Handler(Looper.getMainLooper())
    private val preferences by lazy { getSharedPreferences("location_flow", MODE_PRIVATE) }
    private var pending: MethodChannel.Result? = null
    private var acquiring = false
    private var refineOver = false
    private var refineMs = REFINE_MS
    private var bestFix: Location? = null
    private var fusedCallback: LocationCallback? = null
    private var deadline: Runnable? = null
    private var platformListener: LocationListener? = null
    private val locationManager by lazy { getSystemService(LOCATION_SERVICE) as LocationManager }

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, "heatwatch/location")
            .setMethodCallHandler { call, result ->
                when (call.method) {
                    "locate" -> {
                        if (pending != null) {
                            result.success(mapOf("status" to "busy"))
                        } else {
                            val automatic = call.argument<Boolean>("automatic") == true
                            refineMs = if (call.argument<Boolean>("quick") == true) QUICK_REFINE_MS else REFINE_MS
                            // Remember only dismissal, never coordinates. A deferred
                            // launch may silently locate if permission/settings were
                            // subsequently enabled, but it never reopens a dialog.
                            if (automatic && preferences.getBoolean("dismissed", false)) {
                                if (hasPermission() && deviceLocationEnabled()) {
                                    pending = result
                                    getFix()
                                } else result.success(mapOf("status" to "deferred"))
                            } else {
                                pending = result
                                ensurePermission(automatic)
                            }
                        }
                    }
                    "openAppSettings" -> {
                        startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:$packageName")))
                        result.success(null)
                    }
                    else -> result.notImplemented()
                }
            }
        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, "heatwatch/system")
            .setMethodCallHandler { call, result ->
                when (call.method) {
                    "openUrl" -> result.success(openUrl(call.argument<String>("url")))
                    "startNavigation" -> result.success(
                        startNavigation(
                            call.argument<String>("title") ?: "HeatWatch",
                            call.argument<String>("text") ?: "",
                            call.argument<Int>("progress") ?: 0,
                            call.argument<String>("stopLabel") ?: "THOÁT DẪN ĐƯỜNG",
                        )
                    )
                    "updateNavigation" -> {
                        NavigationService.instance?.update(
                            call.argument<String>("title") ?: "HeatWatch",
                            call.argument<String>("text") ?: "",
                            call.argument<Int>("progress") ?: 0,
                            call.argument<String>("stopLabel") ?: "THOÁT DẪN ĐƯỜNG",
                        )
                        result.success(null)
                    }
                    "stopNavigation" -> { stopNavigation(); result.success(null) }
                    "getAppVersion" -> result.success(getAppVersionInfo())
                    "installApk" -> result.success(
                        installApk(
                            call.argument<String>("path") ?: "",
                            call.argument<String>("sha256") ?: "",
                        )
                    )
                    else -> result.notImplemented()
                }
            }
        EventChannel(flutterEngine.dartExecutor.binaryMessenger, "heatwatch/navigation_fixes")
            .setStreamHandler(object : EventChannel.StreamHandler {
                override fun onListen(arguments: Any?, events: EventChannel.EventSink) {
                    NavigationService.listener = { location ->
                        events.success(mapOf("latitude" to location.latitude, "longitude" to location.longitude,
                            "accuracy" to location.accuracy.toDouble(), "timestamp" to location.time))
                    }
                    NavigationService.onStopRequested = {
                        handler.post { events.success(mapOf("action" to "stop")) }
                    }
                }
                override fun onCancel(arguments: Any?) { stopNavigation() }
            })
    }

    /** Mở Telegram / Zalo / trình duyệt; false khi máy không có ứng dụng mở được. */
    private fun openUrl(url: String?): Boolean {
        if (url.isNullOrBlank() || !url.startsWith("https://")) return false
        return try {
            startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
            true
        } catch (_: ActivityNotFoundException) { false }
    }

    /** Bật dịch vụ dẫn đường nền; gọi khi người dùng bấm bắt đầu (app đang mở). */
    private fun startNavigation(title: String, text: String, progress: Int = 0, stopLabel: String = "THOÁT DẪN ĐƯỜNG"): Boolean {
        if (!hasPermission()) return false
        val intent = Intent(this, NavigationService::class.java)
            .putExtra(NavigationService.EXTRA_TITLE, title)
            .putExtra(NavigationService.EXTRA_TEXT, text)
            .putExtra(NavigationService.EXTRA_PROGRESS, progress)
            .putExtra(NavigationService.EXTRA_STOP_LABEL, stopLabel)
        return try {
            if (NavigationService.instance != null) {
                NavigationService.instance?.update(title, text, progress, stopLabel)
            } else if (android.os.Build.VERSION.SDK_INT >= 26) startForegroundService(intent)
            else startService(intent)
            true
        } catch (error: Exception) {
            android.util.Log.w("HeatWatchNav", "Không bật được dẫn đường nền", error)
            false
        }
    }

    private fun stopNavigation() {
        NavigationService.listener = null
        NavigationService.onStopRequested = null
        stopService(Intent(this, NavigationService::class.java))
    }

    /** Trả về versionName và versionCode hiện tại của ứng dụng trên Android. */
    private fun getAppVersionInfo(): Map<String, Any> {
        return try {
            val info = if (Build.VERSION.SDK_INT >= 33) {
                packageManager.getPackageInfo(packageName, PackageManager.PackageInfoFlags.of(0))
            } else {
                @Suppress("DEPRECATION")
                packageManager.getPackageInfo(packageName, 0)
            }
            val build = if (Build.VERSION.SDK_INT >= 28) info.longVersionCode else {
                @Suppress("DEPRECATION")
                info.versionCode.toLong()
            }
            mapOf("version" to (info.versionName ?: "1.0.0"), "build" to build.toInt())
        } catch (_: Exception) {
            mapOf("version" to "1.0.0", "build" to 1)
        }
    }

    private fun sha256Of(file: File): String {
        val digest = MessageDigest.getInstance("SHA-256")
        FileInputStream(file).use { input ->
            val buf = ByteArray(64 * 1024)
            while (true) {
                val n = input.read(buf)
                if (n <= 0) break
                digest.update(buf, 0, n)
            }
        }
        return digest.digest().joinToString("") { "%02x".format(it) }
    }

    /** Kiểm tra toàn vẹn SHA-256 và mở trình cài đặt đè APK (giữ nguyên dữ liệu app). */
    private fun installApk(path: String, expectedSha256: String): Map<String, Any> {
        if (path.isBlank()) return mapOf("status" to "error", "message" to "Đường dẫn APK trống.")
        val file = File(path)
        if (!file.isFile) return mapOf("status" to "error", "message" to "Không tìm thấy tệp APK đã tải.")
        if (expectedSha256.isNotBlank()) {
            val actual = try { sha256Of(file) } catch (_: Exception) { "" }
            if (!actual.equals(expectedSha256.trim(), ignoreCase = true)) {
                file.delete()
                return mapOf("status" to "checksum_mismatch", "message" to "Tệp cập nhật bị lỗi khi tải (sai SHA-256).")
            }
        }
        if (Build.VERSION.SDK_INT >= 26 && !packageManager.canRequestPackageInstalls()) {
            val permIntent = Intent(
                Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                Uri.parse("package:$packageName"),
            ).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            try { startActivity(permIntent) } catch (_: Exception) {}
            return mapOf(
                "status" to "permission_needed",
                "message" to "Hãy bật quyền 'Cài đặt ứng dụng không xác định' cho HeatWatch rồi bấm Cài đặt lại.",
            )
        }
        return try {
            val uri = FileProvider.getUriForFile(this, "$packageName.fileprovider", file)
            val intent = Intent(Intent.ACTION_VIEW).apply {
                setDataAndType(uri, "application/vnd.android.package-archive")
                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_GRANT_READ_URI_PERMISSION)
            }
            startActivity(intent)
            mapOf("status" to "launched")
        } catch (err: Exception) {
            mapOf("status" to "error", "message" to "Không mở được trình cài đặt: ${err.message}")
        }
    }

    private fun hasPrecisePermission() =
        checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED

    private fun hasPermission() = checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED ||
        checkSelfPermission(Manifest.permission.ACCESS_COARSE_LOCATION) == PackageManager.PERMISSION_GRANTED

    private fun deviceLocationEnabled(): Boolean {
        val manager = getSystemService(LOCATION_SERVICE) as android.location.LocationManager
        return if (android.os.Build.VERSION.SDK_INT >= 28) manager.isLocationEnabled else
            manager.isProviderEnabled(android.location.LocationManager.GPS_PROVIDER) || manager.isProviderEnabled(android.location.LocationManager.NETWORK_PROVIDER)
    }

    private fun finish(status: String, values: Map<String, Any> = emptyMap()) {
        val response = pending ?: return
        pending = null
        deadline?.let { handler.removeCallbacks(it) }
        deadline = null
        acquiring = false
        bestFix = null
        fusedCallback?.let { LocationServices.getFusedLocationProviderClient(this).removeLocationUpdates(it) }
        fusedCallback = null
        platformListener?.let {
            try { locationManager.removeUpdates(it) } catch (_: SecurityException) { }
        }
        platformListener = null
        response.success(mapOf("status" to status) + values)
    }

    private fun dismissed(status: String) {
        preferences.edit().putBoolean("dismissed", true).apply()
        finish(status)
    }

    private fun ensurePermission(automatic: Boolean) {
        if (hasPermission()) {
            preferences.edit().putBoolean("permanent_denial", false).apply()
            // Chỉ có quyền "Vị trí gần đúng" (lệch khoảng 2 km): xin đổi sang chính
            // xác. Tự định vị lúc mở app chỉ hỏi một lần; bấm Định vị tôi thì hỏi lại.
            if (!hasPrecisePermission() && (!automatic || !preferences.getBoolean("precise_asked", false))) {
                preferences.edit().putBoolean("precise_asked", true).apply()
                requestPermissions(arrayOf(Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION), permissionCode)
                return
            }
            ensureSettings(); return
        }
        // Persist only an observed permanent denial. A one-time permission can
        // expire without a user denial and must remain requestable on retry.
        if (preferences.getBoolean("permanent_denial", false)) {
            dismissed("permission_denied_forever")
            return
        }
        preferences.edit().putBoolean("permission_requested", true).apply()
        requestPermissions(arrayOf(Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION), permissionCode)
    }

    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<out String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode != permissionCode || pending == null) return
        if (hasPermission()) ensureSettings() else {
            val permanent = grantResults.isNotEmpty() && !shouldShowRequestPermissionRationale(Manifest.permission.ACCESS_COARSE_LOCATION) &&
                !shouldShowRequestPermissionRationale(Manifest.permission.ACCESS_FINE_LOCATION)
            preferences.edit().putBoolean("permanent_denial", permanent).apply()
            dismissed(if (permanent) "permission_denied_forever" else "permission_denied")
        }
    }

    private fun ensureSettings() {
        val request = LocationRequest.Builder(Priority.PRIORITY_HIGH_ACCURACY, 1000L).build()
        val settings = LocationSettingsRequest.Builder().addLocationRequest(request).setAlwaysShow(true).build()
        LocationServices.getSettingsClient(this).checkLocationSettings(settings)
            .addOnSuccessListener { if (pending != null) getFix() }
            .addOnFailureListener { error ->
                if (pending == null) return@addOnFailureListener
                if (error is ResolvableApiException) {
                    try { error.startResolutionForResult(this, settingsCode) }
                    catch (_: Exception) { dismissed("services_unavailable") }
                } else dismissed("services_unavailable")
            }
    }

    @Deprecated("Android callback required by Google Play services settings resolution")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode != settingsCode || pending == null) return
        if (resultCode == Activity.RESULT_OK && deviceLocationEnabled()) getFix()
        else dismissed("services_declined")
    }

    @Suppress("MissingPermission")
    private fun getFix() {
        if (pending == null) return
        if (!hasPermission()) { dismissed("permission_denied"); return }
        if (!deviceLocationEnabled()) { dismissed("services_declined"); return }
        preferences.edit().putBoolean("dismissed", false).putBoolean("permanent_denial", false).apply()
        acquiring = true
        bestFix = null
        refineOver = false
        val timeout = Runnable {
            // Hết giờ chờ: trả tọa độ tốt nhất đã nhận; chưa có thì chờ thêm tới hạn cuối.
            val best = bestFix
            refineOver = true
            if (best != null) deliverFix(best) else {
                val last = Runnable { finish("timeout") }
                deadline = last
                handler.postDelayed(last, LAST_WAIT_MS)
            }
        }
        deadline = timeout
        handler.postDelayed(timeout, refineMs)
        // Tọa độ đầu tiên thường tính từ Wi-Fi/trạm sóng, lệch hàng trăm mét. Nghe
        // liên tục cả hai nguồn trong vài giây để GPS kịp khóa rồi mới trả kết quả.
        // Dừng khi đủ chính xác, hết giờ hoặc rời app; không theo dõi nền.
        platformFix()
        val request = LocationRequest.Builder(Priority.PRIORITY_HIGH_ACCURACY, 1000L)
            .setMinUpdateIntervalMillis(500L).setMaxUpdateAgeMillis(0L).build()
        val callback = object : LocationCallback() {
            override fun onLocationResult(result: LocationResult) {
                if (fusedCallback === this) result.locations.forEach { offerFix(it) }
            }
        }
        fusedCallback = callback
        try {
            LocationServices.getFusedLocationProviderClient(this)
                .requestLocationUpdates(request, callback, Looper.getMainLooper())
                .addOnFailureListener { error ->
                    android.util.Log.w("HeatWatchLocation", "Fused updates unavailable; waiting for framework fixes", error)
                }
        } catch (_: SecurityException) { dismissed("permission_denied") }
    }

    /** Giữ tọa độ có sai số nhỏ nhất; đủ chính xác thì trả ngay. */
    private fun offerFix(location: Location) {
        if (pending == null || !acquiring || !location.hasAccuracy()) return
        val ageMs = (SystemClock.elapsedRealtimeNanos() - location.elapsedRealtimeNanos) / 1_000_000L
        if (ageMs > MAX_FIX_AGE_MS) return
        val best = bestFix
        if (best == null || location.accuracy <= best.accuracy) bestFix = location
        // Quyền "gần đúng": chờ thêm cũng không chính xác hơn.
        if (location.accuracy <= GOOD_ACCURACY_M || !hasPrecisePermission()) deliverFix(bestFix ?: location)
        // Đã qua thời gian chờ GPS mà giờ mới có tọa độ đầu tiên: trả luôn.
        else if (refineOver) deliverFix(bestFix ?: location)
    }

    private fun deliverFix(location: Location) {
        finish("success", mapOf("latitude" to location.latitude, "longitude" to location.longitude,
            "accuracy" to location.accuracy.toDouble(), "timestamp" to location.time,
            "precise" to hasPrecisePermission()))
    }

    @Suppress("MissingPermission", "DEPRECATION")
    private fun platformFix() {
        val provider = if (hasPrecisePermission() &&
            locationManager.isProviderEnabled(LocationManager.GPS_PROVIDER)) LocationManager.GPS_PROVIDER else LocationManager.NETWORK_PROVIDER
        if (!locationManager.isProviderEnabled(provider)) return
        val listener = object : LocationListener {
            override fun onLocationChanged(location: Location) {
                if (platformListener === this) offerFix(location)
            }
            override fun onProviderDisabled(provider: String) { }
            override fun onProviderEnabled(provider: String) { }
            override fun onStatusChanged(provider: String?, status: Int, extras: Bundle?) { }
        }
        platformListener = listener
        try { locationManager.requestLocationUpdates(provider, 1000L, 0f, listener, Looper.getMainLooper()) }
        catch (_: Exception) { platformListener = null }
    }

    override fun onStop() {
        // No location acquisition while the application is in the background.
        if (acquiring) finish("interrupted")
        super.onStop()
    }

    override fun onDestroy() {
        if (pending != null) finish("interrupted")
        // Đóng hẳn màn hình (không phải xoay màn hình): phiên dẫn đường trong Dart mất theo.
        if (!isChangingConfigurations) stopNavigation()
        super.onDestroy()
    }
}
