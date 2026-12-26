import CoreLocation
import Flutter
import UIKit

@main
@objc class AppDelegate: FlutterAppDelegate, FlutterImplicitEngineDelegate {
  private var location: HeatWatchLocation?

  override func application(
    _ application: UIApplication,
    didFinishLaunchingWithOptions launchOptions: [UIApplication.LaunchOptionsKey: Any]?
  ) -> Bool {
    return super.application(application, didFinishLaunchingWithOptions: launchOptions)
  }

  func didInitializeImplicitFlutterEngine(_ engineBridge: FlutterImplicitEngineBridge) {
    GeneratedPluginRegistrant.register(with: engineBridge.pluginRegistry)
    if let registrar = engineBridge.pluginRegistry.registrar(forPlugin: "HeatWatchLocation") {
      location = HeatWatchLocation(messenger: registrar.messenger())
    }
  }
}

/// Định vị cho iPhone, cùng tên kênh với Android (MainActivity.kt):
/// - heatwatch/location: locate (xin quyền "khi dùng app", lấy 1 tọa độ), openAppSettings
/// - heatwatch/system: openUrl, startNavigation, updateNavigation, stopNavigation
/// - heatwatch/navigation_fixes: tọa độ liên tục khi dẫn đường, kể cả khi tắt màn hình
///   (UIBackgroundModes = location; iPhone hiện chấm xanh khi app dùng vị trí ở nền).
final class HeatWatchLocation: NSObject, CLLocationManagerDelegate, FlutterStreamHandler {
  private let oneShot = CLLocationManager()
  private let navigator = CLLocationManager()
  private var pending: FlutterResult?
  private var deadline: DispatchWorkItem?
  private var sink: FlutterEventSink?
  private var navigating = false
  private let defaults = UserDefaults.standard
  private let dismissedKey = "heatwatch_location_dismissed"

  init(messenger: FlutterBinaryMessenger) {
    super.init()
    oneShot.delegate = self
    oneShot.desiredAccuracy = kCLLocationAccuracyBest
    navigator.delegate = self
    navigator.desiredAccuracy = kCLLocationAccuracyBestForNavigation
    navigator.distanceFilter = 5
    navigator.activityType = .automotiveNavigation
    navigator.pausesLocationUpdatesAutomatically = false

    FlutterMethodChannel(name: "heatwatch/location", binaryMessenger: messenger)
      .setMethodCallHandler { [weak self] call, result in
        guard let self = self else { return }
        switch call.method {
        case "locate":
          let args = call.arguments as? [String: Any]
          self.locate(automatic: (args?["automatic"] as? Bool) ?? false, result: result)
        case "openAppSettings":
          if let url = URL(string: UIApplication.openSettingsURLString) {
            UIApplication.shared.open(url)
          }
          result(nil)
        default:
          result(FlutterMethodNotImplemented)
        }
      }

    FlutterMethodChannel(name: "heatwatch/system", binaryMessenger: messenger)
      .setMethodCallHandler { [weak self] call, result in
        guard let self = self else { return }
        let args = call.arguments as? [String: Any]
        switch call.method {
        case "openUrl":
          guard let text = args?["url"] as? String, text.hasPrefix("https://"),
            let url = URL(string: text)
          else {
            result(false)
            return
          }
          UIApplication.shared.open(url, options: [:]) { ok in result(ok) }
        case "startNavigation":
          result(self.startNavigation())
        case "updateNavigation":
          // iPhone không có thông báo thường trực; chấm xanh báo app đang dùng vị trí.
          result(nil)
        case "stopNavigation":
          self.stopNavigation()
          result(nil)
        default:
          result(FlutterMethodNotImplemented)
        }
      }

    FlutterEventChannel(name: "heatwatch/navigation_fixes", binaryMessenger: messenger)
      .setStreamHandler(self)
  }

  // MARK: Quyền và một tọa độ

  // Dự án nhắm iOS 13: dùng hàm lớp (iOS 14 mới có thuộc tính trên đối tượng).
  private var status: CLAuthorizationStatus { CLLocationManager.authorizationStatus() }

  private var authorized: Bool {
    status == .authorizedWhenInUse || status == .authorizedAlways
  }

  private func locate(automatic: Bool, result: @escaping FlutterResult) {
    if pending != nil {
      result(["status": "busy"])
      return
    }
    if !CLLocationManager.locationServicesEnabled() {
      result(["status": "services_unavailable"])
      return
    }
    switch status {
    case .notDetermined:
      if automatic && defaults.bool(forKey: dismissedKey) {
        result(["status": "deferred"])
        return
      }
      pending = result
      oneShot.requestWhenInUseAuthorization()
    case .denied:
      // iPhone chỉ hỏi quyền một lần; sau đó phải vào Cài đặt.
      defaults.set(true, forKey: dismissedKey)
      result(["status": "permission_denied_forever"])
    case .restricted:
      result(["status": "permission_denied_forever"])
    default:
      pending = result
      requestFix()
    }
  }

  private func requestFix() {
    deadline?.cancel()
    let timeout = DispatchWorkItem { [weak self] in self?.finish(["status": "timeout"]) }
    deadline = timeout
    DispatchQueue.main.asyncAfter(deadline: .now() + 22, execute: timeout)
    oneShot.requestLocation()
  }

  private func finish(_ value: [String: Any]) {
    deadline?.cancel()
    deadline = nil
    guard let result = pending else { return }
    pending = nil
    result(value)
  }

  /// false khi người dùng tắt "Vị trí chính xác" (iOS 14 trở lên).
  private var preciseAllowed: Bool {
    if #available(iOS 14.0, *) { return oneShot.accuracyAuthorization == .fullAccuracy }
    return true
  }

  private func fix(_ location: CLLocation) -> [String: Any] {
    [
      "precise": preciseAllowed,
      "latitude": location.coordinate.latitude,
      "longitude": location.coordinate.longitude,
      "accuracy": max(0, location.horizontalAccuracy),
      "timestamp": Int(location.timestamp.timeIntervalSince1970 * 1000),
    ]
  }

  func locationManager(
    _ manager: CLLocationManager, didChangeAuthorization status: CLAuthorizationStatus
  ) {
    guard manager === oneShot, pending != nil else { return }
    switch status {
    case .notDetermined:
      return  // Hộp hỏi quyền còn đang mở.
    case .authorizedWhenInUse, .authorizedAlways:
      defaults.set(false, forKey: dismissedKey)
      requestFix()
    default:
      defaults.set(true, forKey: dismissedKey)
      finish(["status": "permission_denied"])
    }
  }

  func locationManager(_ manager: CLLocationManager, didUpdateLocations locations: [CLLocation]) {
    guard let last = locations.last, last.horizontalAccuracy >= 0 else { return }
    if manager === oneShot {
      finish(["status": "success"].merging(fix(last)) { _, new in new })
    } else if navigating {
      sink?(fix(last))
    }
  }

  func locationManager(_ manager: CLLocationManager, didFailWithError error: Error) {
    if manager === oneShot {
      let code = (error as? CLError)?.code
      if code == .locationUnknown { return }  // Đang tìm vệ tinh: chờ tiếp tới hạn.
      finish(["status": code == .denied ? "permission_denied" : "unavailable"])
    } else if (error as? CLError)?.code == .denied {
      sink?(FlutterError(code: "permission_denied", message: nil, details: nil))
      stopNavigation()
    }
  }

  // MARK: Dẫn đường nền

  private func startNavigation() -> Bool {
    guard authorized, CLLocationManager.locationServicesEnabled() else { return false }
    navigator.allowsBackgroundLocationUpdates = true
    navigator.showsBackgroundLocationIndicator = true
    navigating = true
    navigator.startUpdatingLocation()
    return true
  }

  private func stopNavigation() {
    navigating = false
    navigator.stopUpdatingLocation()
    navigator.allowsBackgroundLocationUpdates = false
  }

  func onListen(withArguments arguments: Any?, eventSink events: @escaping FlutterEventSink)
    -> FlutterError?
  {
    sink = events
    return nil
  }

  func onCancel(withArguments arguments: Any?) -> FlutterError? {
    sink = nil
    stopNavigation()
    return nil
  }
}
