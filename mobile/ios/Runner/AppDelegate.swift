import Flutter
import UIKit
import UserNotifications

@main
@objc class AppDelegate: FlutterAppDelegate, FlutterImplicitEngineDelegate {
  override func application(
    _ application: UIApplication,
    didFinishLaunchingWithOptions launchOptions: [UIApplication.LaunchOptionsKey: Any]?
  ) -> Bool {
    let launched = super.application(application, didFinishLaunchingWithOptions: launchOptions)
    // Before launch ends, so a tap on a notification that starts the app comes to `didReceive` below.
    UNUserNotificationCenter.current().delegate = self
    return launched
  }

  func didInitializeImplicitFlutterEngine(_ engineBridge: FlutterImplicitEngineBridge) {
    GeneratedPluginRegistrant.register(with: engineBridge.pluginRegistry)
    if let registrar = engineBridge.pluginRegistry.registrar(forPlugin: "GrafikomatPhone") {
      PhoneChannel.shared.attach(to: registrar.messenger())
    }
  }

  // Apple's token for this phone; the app sends it to the server after login (docs/mobile.md).
  override func application(
    _ application: UIApplication,
    didRegisterForRemoteNotificationsWithDeviceToken deviceToken: Data
  ) {
    PhoneChannel.shared.tokenArrived(deviceToken.map { String(format: "%02x", $0) }.joined())
    super.application(application, didRegisterForRemoteNotificationsWithDeviceToken: deviceToken)
  }

  override func application(
    _ application: UIApplication,
    didFailToRegisterForRemoteNotificationsWithError error: Error
  ) {
    PhoneChannel.shared.tokenFailed()
    super.application(application, didFailToRegisterForRemoteNotificationsWithError: error)
  }

  // A notification that comes while the app is open is shown too (iOS hides it by default), and the screens read
  // their data again.
  override func userNotificationCenter(
    _ center: UNUserNotificationCenter,
    willPresent notification: UNNotification,
    withCompletionHandler completionHandler: @escaping (UNNotificationPresentationOptions) -> Void
  ) {
    PhoneChannel.shared.received()
    completionHandler([.banner, .list, .sound])
  }

  override func userNotificationCenter(
    _ center: UNUserNotificationCenter,
    didReceive response: UNNotificationResponse,
    withCompletionHandler completionHandler: @escaping () -> Void
  ) {
    PhoneChannel.shared.tapped(response)
    completionHandler()
  }
}

/// The app's own native side on iOS (lib/native/phone.dart): push notifications straight from Apple (the server
/// sends to APNs, so there is no Firebase on the iPhone). Android has the same in MainActivity.kt, plus the SMS code;
/// here the keyboard offers the code from the SMS by itself.
final class PhoneChannel: NSObject {
  static let shared = PhoneChannel()

  private var channel: FlutterMethodChannel?
  /// The app listens: taps go to it at once. Until then (the tap that started the app) they wait here.
  private var listening = false
  private var waitingTaps: [[String: Any]] = []
  /// A tap that started the app comes twice (the notification centre's way and the scene's): it is opened once.
  private var seenTaps = Set<String>()

  func attach(to messenger: FlutterBinaryMessenger) {
    let channel = FlutterMethodChannel(name: "pl.grafikomat.app/phone", binaryMessenger: messenger)
    channel.setMethodCallHandler { [weak self] call, result in
      self?.handle(call, result: result)
    }
    self.channel = channel
    listening = false
  }

  private func handle(_ call: FlutterMethodCall, result: @escaping FlutterResult) {
    switch call.method {
    case "listen":
      listening = true
      let taps = waitingTaps
      waitingTaps.removeAll()
      for tap in taps {
        channel?.invokeMethod("pushTap", arguments: tap)
      }
      result(nil)
    case "pushAvailable":
      result(true)
    case "pushPermission":
      permission { result($0) }
    case "askPushPermission":
      UNUserNotificationCenter.current().requestAuthorization(options: [.alert, .sound]) { _, _ in
        self.permission { result($0) }
      }
    case "registerForPush":
      UIApplication.shared.registerForRemoteNotifications()
      result(nil)
    case "unregisterFromPush":
      UIApplication.shared.unregisterForRemoteNotifications()
      result(nil)
    case "clearDelivered":
      UNUserNotificationCenter.current().removeAllDeliveredNotifications()
      result(nil)
    case "openNotificationSettings":
      openSettings()
      result(nil)
    case "openWebsite":
      // A page of Grafikomat's website in Safari (the manager's screens the app does not have).
      guard let address = call.arguments as? String, let url = URL(string: address),
        url.scheme == "https" || url.scheme == "http"
      else {
        result(false)
        return
      }
      UIApplication.shared.open(url) { opened in result(opened) }
    case "waitForSmsCode", "stopSmsCode":
      result(nil)
    default:
      result(FlutterMethodNotImplemented)
    }
  }

  /// "granted", "denied" (refused, or switched off in Settings) or "notAsked".
  private func permission(_ done: @escaping (String) -> Void) {
    UNUserNotificationCenter.current().getNotificationSettings { settings in
      let state: String
      switch settings.authorizationStatus {
      case .notDetermined:
        state = "notAsked"
      case .denied:
        state = "denied"
      default:
        state = "granted"
      }
      DispatchQueue.main.async { done(state) }
    }
  }

  private func openSettings() {
    let address: String
    if #available(iOS 16.0, *) {
      address = UIApplication.openNotificationSettingsURLString
    } else {
      address = UIApplication.openSettingsURLString
    }
    if let url = URL(string: address) {
      UIApplication.shared.open(url)
    }
  }

  func tokenArrived(_ token: String) {
    DispatchQueue.main.async { self.channel?.invokeMethod("pushToken", arguments: token) }
  }

  func tokenFailed() {
    DispatchQueue.main.async { self.channel?.invokeMethod("pushTokenFailed", arguments: nil) }
  }

  func received() {
    DispatchQueue.main.async {
      if self.listening {
        self.channel?.invokeMethod("pushReceived", arguments: nil)
      }
    }
  }

  /// A tap on a notification: its screen (`path`) and company, kept until the app listens.
  func tapped(_ response: UNNotificationResponse) {
    guard response.actionIdentifier == UNNotificationDefaultActionIdentifier else { return }
    let id = response.notification.request.identifier
    let info = response.notification.request.content.userInfo
    var data: [String: String] = [:]
    for key in ["path", "company_id", "recipient_id"] {
      if let value = info[key] as? String {
        data[key] = value
      }
    }
    let tap: [String: Any] = ["id": id, "data": data]
    DispatchQueue.main.async {
      guard self.seenTaps.insert(id).inserted else { return }
      if self.listening, let channel = self.channel {
        channel.invokeMethod("pushTap", arguments: tap)
      } else {
        self.waitingTaps.append(tap)
      }
    }
  }
}
