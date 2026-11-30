import Flutter
import UIKit

class SceneDelegate: FlutterSceneDelegate {
  override func scene(
    _ scene: UIScene,
    willConnectTo session: UISceneSession,
    options connectionOptions: UIScene.ConnectionOptions
  ) {
    super.scene(scene, willConnectTo: session, options: connectionOptions)
    // A tap on a notification that started the app comes here as well as to the notification centre's delegate
    // (AppDelegate); `PhoneChannel` opens it once.
    if let response = connectionOptions.notificationResponse {
      PhoneChannel.shared.tapped(response)
    }
  }
}
