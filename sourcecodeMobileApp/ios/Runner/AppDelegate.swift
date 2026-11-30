import AVFoundation
import Flutter
import UIKit

/// Cầu nối Native iOS cho ứng dụng AEC Mobile Studio (DGT501).
///
/// Sử dụng AVAudioSession (.voiceChat) và AVAudioEngine VoiceProcessingIO
/// để bật/tắt bộ khử tiếng vang phần cứng (Hardware AEC) của Apple.
@main
@objc class AppDelegate: FlutterAppDelegate, FlutterImplicitEngineDelegate {
  private let channelName = "dgt501.aec/audio"
  private var audioEngine: AVAudioEngine?
  private var isLoopbackRunning = false

  override func application(
    _ application: UIApplication,
    didFinishLaunchingWithOptions launchOptions: [UIApplication.LaunchOptionsKey: Any]?
  ) -> Bool {
    return super.application(application, didFinishLaunchingWithOptions: launchOptions)
  }

  func didInitializeImplicitFlutterEngine(_ engineBridge: FlutterImplicitEngineBridge) {
    GeneratedPluginRegistrant.register(with: engineBridge.pluginRegistry)

    let channel = FlutterMethodChannel(
      name: channelName,
      binaryMessenger: engineBridge.applicationRegistrar.messenger()
    )
    channel.setMethodCallHandler { [weak self] call, result in
      self?.handleMethodCall(call, result: result)
    }
  }

  private func handleMethodCall(_ call: FlutterMethodCall, result: @escaping FlutterResult) {
    switch call.method {
    case "getCapabilities":
      let permGranted = AVAudioSession.sharedInstance().recordPermission == .granted
      result([
        "platform": "iOS \(UIDevice.current.systemVersion)",
        "deviceModel": UIDevice.current.model,
        "hardwareAecAvailable": true,
        "noiseSuppressorAvailable": true,
        "micPermissionGranted": permGranted,
        "isLiveRunning": isLoopbackRunning,
      ])

    case "requestMicPermission":
      AVAudioSession.sharedInstance().requestRecordPermission { granted in
        DispatchQueue.main.async {
          result(granted)
        }
      }

    case "setAudioRoute":
      let args = call.arguments as? [String: Any]
      let route = args?["route"] as? String ?? "speakerphone"
      do {
        let session = AVAudioSession.sharedInstance()
        try session.setCategory(
          .playAndRecord,
          mode: .voiceChat,
          options: [.defaultToSpeaker, .allowBluetooth]
        )
        try session.overrideOutputAudioPort(route == "speakerphone" ? .speaker : .none)
        try session.setActive(true)
        result(true)
      } catch {
        result(FlutterError(code: "ROUTE_ERROR", message: error.localizedDescription, details: nil))
      }

    case "startLiveLoopback":
      let args = call.arguments as? [String: Any]
      let enableAec = args?["enableAec"] as? Bool ?? true
      let speakerphone = args?["speakerphone"] as? Bool ?? true
      startVoiceProcessingLoopback(enableAec: enableAec, speakerphone: speakerphone, result: result)

    case "stopLiveLoopback":
      stopVoiceProcessingLoopback()
      result(true)

    default:
      result(FlutterMethodNotImplemented)
    }
  }

  private func startVoiceProcessingLoopback(
    enableAec: Bool,
    speakerphone: Bool,
    result: @escaping FlutterResult
  ) {
    stopVoiceProcessingLoopback()
    do {
      let session = AVAudioSession.sharedInstance()
      try session.setCategory(
        .playAndRecord,
        mode: .voiceChat,
        options: [.defaultToSpeaker, .allowBluetooth]
      )
      try session.setPreferredSampleRate(16000)
      try session.setPreferredIOBufferDuration(0.02)
      try session.overrideOutputAudioPort(speakerphone ? .speaker : .none)
      try session.setActive(true)

      let engine = AVAudioEngine()
      let inputNode = engine.inputNode
      let mainMixer = engine.mainMixerNode

      if #available(iOS 13.0, *) {
        try inputNode.setVoiceProcessingEnabled(true)
        inputNode.isVoiceProcessingBypassed = !enableAec
      }

      let format = inputNode.inputFormat(forBus: 0)
      engine.connect(inputNode, to: mainMixer, format: format)
      try engine.start()

      audioEngine = engine
      isLoopbackRunning = true
      result([
        "running": true,
        "aecEnabled": enableAec,
        "nsEnabled": enableAec,
      ])
    } catch {
      stopVoiceProcessingLoopback()
      result(FlutterError(code: "AUDIO_INIT_ERROR", message: error.localizedDescription, details: nil))
    }
  }

  private func stopVoiceProcessingLoopback() {
    audioEngine?.stop()
    audioEngine = nil
    isLoopbackRunning = false
  }
}
