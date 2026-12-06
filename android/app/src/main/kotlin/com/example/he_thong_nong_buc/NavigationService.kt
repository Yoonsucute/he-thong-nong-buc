package com.example.he_thong_nong_buc

import android.annotation.SuppressLint
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Intent
import android.content.pm.ServiceInfo
import android.location.Location
import android.os.Build
import android.os.IBinder
import android.os.Looper
import com.google.android.gms.location.FusedLocationProviderClient
import com.google.android.gms.location.LocationCallback
import com.google.android.gms.location.LocationRequest
import com.google.android.gms.location.LocationResult
import com.google.android.gms.location.LocationServices
import com.google.android.gms.location.Priority

/**
 * Dẫn đường khi app ở nền: dịch vụ chạy trước (foreground service, loại
 * "location") giữ thông báo "Đang dẫn đường…" và nhận GPS mỗi 2 giây.
 *
 * Chỉ chạy trong lúc dẫn đường do người dùng bấm bắt đầu khi đang mở app, nên
 * quyền vị trí "khi dùng ứng dụng" là đủ, không cần quyền vị trí nền.
 */
class NavigationService : Service() {
    companion object {
        const val CHANNEL_ID = "heatwatch_navigation"
        const val NOTIFICATION_ID = 3802
        const val EXTRA_TITLE = "title"
        const val EXTRA_TEXT = "text"

        /** Nhận từng tọa độ (luồng chính); MainActivity chuyển tiếp sang Dart. */
        @Volatile var listener: ((Location) -> Unit)? = null
        @Volatile var instance: NavigationService? = null
    }

    private lateinit var client: FusedLocationProviderClient
    private var tracking = false
    private val callback = object : LocationCallback() {
        override fun onLocationResult(result: LocationResult) {
            result.lastLocation?.let { location -> listener?.invoke(location) }
        }
    }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onCreate() {
        super.onCreate()
        client = LocationServices.getFusedLocationProviderClient(this)
        instance = this
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        val notification = build(
            intent?.getStringExtra(EXTRA_TITLE) ?: "HeatWatch",
            intent?.getStringExtra(EXTRA_TEXT) ?: "",
        )
        try {
            if (Build.VERSION.SDK_INT >= 29) {
                startForeground(NOTIFICATION_ID, notification, ServiceInfo.FOREGROUND_SERVICE_TYPE_LOCATION)
            } else {
                startForeground(NOTIFICATION_ID, notification)
            }
        } catch (error: Exception) {
            android.util.Log.w("HeatWatchNav", "Không chạy được dẫn đường nền", error)
            stopSelf()
            return START_NOT_STICKY
        }
        if (!tracking) requestUpdates()
        // Hệ thống dừng app thì không tự chạy lại: phiên dẫn đường nằm trong app.
        return START_NOT_STICKY
    }

    @SuppressLint("MissingPermission")
    private fun requestUpdates() {
        val request = LocationRequest.Builder(Priority.PRIORITY_HIGH_ACCURACY, 2000L)
            .setMinUpdateIntervalMillis(1000L)
            .build()
        try {
            client.requestLocationUpdates(request, callback, Looper.getMainLooper())
            tracking = true
        } catch (_: SecurityException) {
            stopSelf()
        }
    }

    /** Cập nhật dòng chữ trên thông báo (chỗ rẽ tiếp theo, quãng đường còn lại). */
    fun update(title: String, text: String) {
        getSystemService(NotificationManager::class.java)?.notify(NOTIFICATION_ID, build(title, text))
    }

    override fun onTaskRemoved(rootIntent: Intent?) {
        // Vuốt tắt app: phiên dẫn đường (ở phía Dart) mất theo, nên dừng luôn.
        stopSelf()
        super.onTaskRemoved(rootIntent)
    }

    override fun onDestroy() {
        if (tracking) client.removeLocationUpdates(callback)
        tracking = false
        if (instance === this) instance = null
        super.onDestroy()
    }

    private fun build(title: String, text: String): Notification {
        val manager = getSystemService(NotificationManager::class.java)
        if (Build.VERSION.SDK_INT >= 26 && manager?.getNotificationChannel(CHANNEL_ID) == null) {
            manager?.createNotificationChannel(
                NotificationChannel(CHANNEL_ID, "Dẫn đường", NotificationManager.IMPORTANCE_LOW).apply {
                    description = "Hiện khi HeatWatch đang dẫn đường"
                    setShowBadge(false)
                },
            )
        }
        val open = PendingIntent.getActivity(
            this, 0,
            Intent(this, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT,
        )
        val builder = if (Build.VERSION.SDK_INT >= 26) Notification.Builder(this, CHANNEL_ID)
        else @Suppress("DEPRECATION") Notification.Builder(this)
        return builder
            .setSmallIcon(R.mipmap.ic_launcher)
            .setContentTitle(title)
            .setContentText(text)
            .setStyle(Notification.BigTextStyle().bigText(text))
            .setContentIntent(open)
            .setOngoing(true)
            .setOnlyAlertOnce(true)
            .setCategory(Notification.CATEGORY_NAVIGATION)
            .build()
    }
}
