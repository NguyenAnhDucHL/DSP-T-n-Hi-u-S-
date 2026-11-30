import AVFoundation
import CoreImage
import Flutter
import UIKit

/// Stream handler chung đẩy dữ liệu nhị phân (PCM audio / JPEG video) lên Flutter EventChannel.
private final class BinaryEventStreamHandler: NSObject, FlutterStreamHandler {
  var sink: FlutterEventSink?

  func onListen(withArguments arguments: Any?, eventSink events: @escaping FlutterEventSink) -> FlutterError? {
    sink = events
    return nil
  }

  func onCancel(withArguments arguments: Any?) -> FlutterError? {
    sink = nil
    return nil
  }
}

/// Cầu nối Native iOS cho ứng dụng AEC Mobile Studio (DGT501).
///
/// Hỗ trợ:
/// 1. Hardware AEC (AVAudioEngine VoiceProcessingIO) ở chế độ Loopback.
/// 2. Full-Duplex LAN Call Audio 16 kHz Mono Int16 PCM + chuyển Bật/Tắt AEC nóng.
/// 3. Native Camera Capture (AVCaptureSession -> JPEG ~9 fps) cho Video Call qua mạng LAN.
@main
@objc class AppDelegate: FlutterAppDelegate, FlutterImplicitEngineDelegate, AVCaptureVideoDataOutputSampleBufferDelegate {
  private let channelName = "dgt501.aec/audio"
  private let audioStreamChannelName = "dgt501.aec/audio_stream"
  private let videoStreamChannelName = "dgt501.aec/video_stream"

  private let audioStreamHandler = BinaryEventStreamHandler()
  private let videoStreamHandler = BinaryEventStreamHandler()

  // Loopback (Tab 2)
  private var loopbackEngine: AVAudioEngine?
  private var isLoopbackRunning = false

  // LAN Full-Duplex Audio (Tab 3)
  private var lanAudioEngine: AVAudioEngine?
  private var lanPlayerNode: AVAudioPlayerNode?
  private var lanPlaybackFormat: AVAudioFormat?
  private var isLanAudioRunning = false

  // LAN Camera Video (Tab 3)
  private var captureSession: AVCaptureSession?
  private let videoQueue = DispatchQueue(label: "dgt501.aec.camera")
  private let ciContext = CIContext()
  private var lastVideoTimestamp: CFTimeInterval = 0

  override func application(
    _ application: UIApplication,
    didFinishLaunchingWithOptions launchOptions: [UIApplication.LaunchOptionsKey: Any]?
  ) -> Bool {
    return super.application(application, didFinishLaunchingWithOptions: launchOptions)
  }

  func didInitializeImplicitFlutterEngine(_ engineBridge: FlutterImplicitEngineBridge) {
    GeneratedPluginRegistrant.register(with: engineBridge.pluginRegistry)
    let messenger = engineBridge.applicationRegistrar.messenger()

    let methodChannel = FlutterMethodChannel(name: channelName, binaryMessenger: messenger)
    methodChannel.setMethodCallHandler { [weak self] call, result in
      self?.handleMethodCall(call, result: result)
    }

    let audioEventChannel = FlutterEventChannel(name: audioStreamChannelName, binaryMessenger: messenger)
    audioEventChannel.setStreamHandler(audioStreamHandler)

    let videoEventChannel = FlutterEventChannel(name: videoStreamChannelName, binaryMessenger: messenger)
    videoEventChannel.setStreamHandler(videoStreamHandler)
  }

  private func handleMethodCall(_ call: FlutterMethodCall, result: @escaping FlutterResult) {
    switch call.method {
    case "getCapabilities":
      let micGranted = AVAudioSession.sharedInstance().recordPermission == .granted
      let camGranted = AVCaptureDevice.authorizationStatus(for: .video) == .authorized
      result([
        "platform": "iOS \(UIDevice.current.systemVersion)",
        "deviceModel": UIDevice.current.model,
        "hardwareAecAvailable": true,
        "noiseSuppressorAvailable": true,
        "micPermissionGranted": micGranted,
        "cameraPermissionGranted": camGranted,
        "isLiveRunning": isLoopbackRunning || isLanAudioRunning,
      ])

    case "requestMicPermission":
      AVAudioSession.sharedInstance().requestRecordPermission { granted in
        DispatchQueue.main.async { result(granted) }
      }

    case "requestCameraPermission":
      AVCaptureDevice.requestAccess(for: .video) { granted in
        DispatchQueue.main.async { result(granted) }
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
      stopLanAudio()
      startVoiceProcessingLoopback(enableAec: enableAec, speakerphone: speakerphone, result: result)

    case "stopLiveLoopback":
      stopVoiceProcessingLoopback()
      result(true)

    case "startLanAudio":
      let args = call.arguments as? [String: Any]
      let enableAec = args?["enableAec"] as? Bool ?? true
      let speakerphone = args?["speakerphone"] as? Bool ?? true
      stopVoiceProcessingLoopback()
      startLanAudioEngine(enableAec: enableAec, speakerphone: speakerphone, result: result)

    case "setLanAec":
      let args = call.arguments as? [String: Any]
      let enableAec = args?["enableAec"] as? Bool ?? true
      let speakerphone = args?["speakerphone"] as? Bool ?? true
      if isLanAudioRunning {
        startLanAudioEngine(enableAec: enableAec, speakerphone: speakerphone, result: result)
      } else {
        result(["running": false, "aecEnabled": enableAec, "nsEnabled": enableAec])
      }

    case "writeRemoteAudio":
      let args = call.arguments as? [String: Any]
      if let typed = args?["pcm"] as? FlutterStandardTypedData {
        scheduleRemoteAudio(pcmData: typed.data)
      }
      result(true)

    case "stopLanAudio":
      stopLanAudio()
      result(true)

    case "startLanCamera":
      startLanCameraCapture(result: result)

    case "stopLanCamera":
      stopLanCamera()
      result(true)

    default:
      result(FlutterMethodNotImplemented)
    }
  }

  // MARK: - 1. Live Loopback (Tab 2)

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

      loopbackEngine = engine
      isLoopbackRunning = true
      result(["running": true, "aecEnabled": enableAec, "nsEnabled": enableAec])
    } catch {
      stopVoiceProcessingLoopback()
      result(FlutterError(code: "AUDIO_INIT_ERROR", message: error.localizedDescription, details: nil))
    }
  }

  private func stopVoiceProcessingLoopback() {
    loopbackEngine?.stop()
    loopbackEngine = nil
    isLoopbackRunning = false
  }

  // MARK: - 2. Full-Duplex LAN Audio (Tab 3)

  private func startLanAudioEngine(
    enableAec: Bool,
    speakerphone: Bool,
    result: @escaping FlutterResult
  ) {
    stopLanAudio()
    do {
      let session = AVAudioSession.sharedInstance()
      try session.setCategory(
        .playAndRecord,
        mode: enableAec ? .voiceChat : .default,
        options: [.defaultToSpeaker, .allowBluetooth]
      )
      try session.setPreferredSampleRate(16000)
      try session.setPreferredIOBufferDuration(0.02)
      try session.overrideOutputAudioPort(speakerphone ? .speaker : .none)
      try session.setActive(true)

      let engine = AVAudioEngine()
      let inputNode = engine.inputNode
      let playerNode = AVAudioPlayerNode()
      engine.attach(playerNode)

      if #available(iOS 13.0, *) {
        try inputNode.setVoiceProcessingEnabled(enableAec)
        if enableAec {
          inputNode.isVoiceProcessingBypassed = false
        }
      }

      guard let playFormat = AVAudioFormat(
        commonFormat: .pcmFormatFloat32,
        sampleRate: 16000,
        channels: 1,
        interleaved: false
      ) else {
        throw NSError(domain: "AEC", code: -1, userInfo: [NSLocalizedDescriptionKey: "Cannot create playback format"])
      }
      engine.connect(playerNode, to: engine.mainMixerNode, format: playFormat)

      let inputFormat = inputNode.outputFormat(forBus: 0)
      guard let targetInt16Format = AVAudioFormat(
        commonFormat: .pcmFormatInt16,
        sampleRate: 16000,
        channels: 1,
        interleaved: true
      ) else {
        throw NSError(domain: "AEC", code: -2, userInfo: [NSLocalizedDescriptionKey: "Cannot create capture format"])
      }
      let converter = AVAudioConverter(from: inputFormat, to: targetInt16Format)

      inputNode.installTap(onBus: 0, bufferSize: 512, format: inputFormat) { [weak self] buffer, _ in
        guard let self = self, self.isLanAudioRunning, let conv = converter else { return }
        let ratio = 16000.0 / max(1.0, inputFormat.sampleRate)
        let outFrames = AVAudioFrameCount(max(64, Int(Double(buffer.frameLength) * ratio) + 16))
        guard let outBuf = AVAudioPCMBuffer(pcmFormat: targetInt16Format, frameCapacity: outFrames) else {
          return
        }
        var consumed = false
        var convError: NSError?
        conv.convert(to: outBuf, error: &convError) { _, outStatus in
          if consumed {
            outStatus.pointee = .noDataNow
            return nil
          }
          consumed = true
          outStatus.pointee = .haveData
          return buffer
        }
        guard convError == nil, outBuf.frameLength > 0, let int16Ptr = outBuf.int16ChannelData else {
          return
        }
        let byteCount = Int(outBuf.frameLength) * MemoryLayout<Int16>.size
        let data = Data(bytes: int16Ptr[0], count: byteCount)
        DispatchQueue.main.async {
          self.audioStreamHandler.sink?(FlutterStandardTypedData(bytes: data))
        }
      }

      try engine.start()
      playerNode.play()

      lanAudioEngine = engine
      lanPlayerNode = playerNode
      lanPlaybackFormat = playFormat
      isLanAudioRunning = true

      result(["running": true, "aecEnabled": enableAec, "nsEnabled": enableAec])
    } catch {
      stopLanAudio()
      result(FlutterError(code: "LAN_AUDIO_ERROR", message: error.localizedDescription, details: nil))
    }
  }

  private func scheduleRemoteAudio(pcmData: Data) {
    guard isLanAudioRunning,
          let player = lanPlayerNode,
          let format = lanPlaybackFormat else { return }

    let sampleCount = pcmData.count / 2
    guard sampleCount > 0 else { return }
    guard let buffer = AVAudioPCMBuffer(
      pcmFormat: format,
      frameCapacity: AVAudioFrameCount(sampleCount)
    ) else { return }
    buffer.frameLength = AVAudioFrameCount(sampleCount)

    guard let floatDst = buffer.floatChannelData?[0] else { return }
    pcmData.withUnsafeBytes { rawBuf in
      guard let base = rawBuf.baseAddress?.assumingMemoryBound(to: Int16.self) else { return }
      for i in 0..<sampleCount {
        let sample = Int16(littleEndian: base[i])
        floatDst[i] = Float(sample) / 32768.0
      }
    }
    player.scheduleBuffer(buffer, completionHandler: nil)
  }

  private func stopLanAudio() {
    isLanAudioRunning = false
    lanAudioEngine?.inputNode.removeTap(onBus: 0)
    lanPlayerNode?.stop()
    lanAudioEngine?.stop()
    lanPlayerNode = nil
    lanAudioEngine = nil
    lanPlaybackFormat = nil
  }

  // MARK: - 3. Native Camera Capture (Tab 3)

  private func startLanCameraCapture(result: @escaping FlutterResult) {
    stopLanCamera()

    let status = AVCaptureDevice.authorizationStatus(for: .video)
    if status == .denied || status == .restricted {
      result(FlutterError(code: "CAMERA_PERMISSION_DENIED", message: "Chưa cấp quyền Camera trên iOS.", details: nil))
      return
    }

    let device = AVCaptureDevice.default(.builtInWideAngleCamera, for: .video, position: .front)
      ?? AVCaptureDevice.default(for: .video)
    guard let camDevice = device else {
      result(FlutterError(code: "NO_CAMERA", message: "Không tìm thấy Camera (iOS Simulator không có camera thật).", details: nil))
      return
    }

    do {
      let session = AVCaptureSession()
      session.beginConfiguration()
      if session.canSetSessionPreset(.cif352x288) {
        session.sessionPreset = .cif352x288
      } else if session.canSetSessionPreset(.vga640x480) {
        session.sessionPreset = .vga640x480
      }

      let input = try AVCaptureDeviceInput(device: camDevice)
      if session.canAddInput(input) {
        session.addInput(input)
      }

      let output = AVCaptureVideoDataOutput()
      output.alwaysDiscardsLateVideoFrames = true
      output.videoSettings = [
        kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA,
      ]
      output.setSampleBufferDelegate(self, queue: videoQueue)
      if session.canAddOutput(output) {
        session.addOutput(output)
      }

      if let connection = output.connection(with: .video), connection.isVideoOrientationSupported {
        connection.videoOrientation = .portrait
      }

      session.commitConfiguration()
      captureSession = session
      videoQueue.async {
        session.startRunning()
      }
      result(true)
    } catch {
      stopLanCamera()
      result(FlutterError(code: "CAMERA_INIT_ERROR", message: error.localizedDescription, details: nil))
    }
  }

  private func stopLanCamera() {
    let session = captureSession
    captureSession = nil
    videoQueue.async {
      session?.stopRunning()
    }
  }

  func captureOutput(
    _ output: AVCaptureOutput,
    didOutput sampleBuffer: CMSampleBuffer,
    from connection: AVCaptureConnection
  ) {
    let now = CACurrentMediaTime()
    guard now - lastVideoTimestamp >= 0.11 else { return }
    lastVideoTimestamp = now

    guard let pixelBuffer = CMSampleBufferGetImageBuffer(sampleBuffer) else { return }
    let ciImage = CIImage(cvPixelBuffer: pixelBuffer)
    let scale = min(1.0, 320.0 / max(1.0, ciImage.extent.width))
    let scaled = scale < 1.0
      ? ciImage.transformed(by: CGAffineTransform(scaleX: scale, y: scale))
      : ciImage

    guard let cgImage = ciContext.createCGImage(scaled, from: scaled.extent) else { return }
    let uiImage = UIImage(cgImage: cgImage)
    guard let jpegData = uiImage.jpegData(compressionQuality: 0.45) else { return }

    DispatchQueue.main.async { [weak self] in
      self?.videoStreamHandler.sink?(FlutterStandardTypedData(bytes: jpegData))
    }
  }
}
