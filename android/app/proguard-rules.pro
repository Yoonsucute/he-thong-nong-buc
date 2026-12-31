# JNA (dùng bởi vosk_flutter_fixed) tham chiếu các lớp desktop java.awt không có trên Android.
-dontwarn java.awt.**
-keep class com.sun.jna.** { *; }
-keep class * implements com.sun.jna.** { *; }
-keep class org.vosk.** { *; }
