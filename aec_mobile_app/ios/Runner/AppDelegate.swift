import AVFoundation
import CoreImage
import Flutter
import UIKit
import os

/// Bộ đệm vòng PCM 16 kHz an toàn thời gian thực cho `AVAudioSourceNode` (khử hoàn toàn lỗi im loa của `AVAudioPlayerNode` + `VoiceProcessingIO`).
final class LanAudioRingBuffer {
  private let capacity: Int
  private var storage: [Float]
  private var readIdx: Int = 0
  private var writeIdx: Int = 0
  private var count: Int = 0
  private var currSample: Float = 0.0
  private var nextSample: Float = 0.0
  private var readFrac: Double = 0.0
  private var hasPrimed: Bool = false
  private let lock: UnsafeMutablePointer<os_unfair_lock_s>

  init(capacity: Int = 4800) {
    self.capacity = max(512, capacity)
    self.storage = [Float](repeating: 0.0, count: self.capacity)
    self.lock = UnsafeMutablePointer<os_unfair_lock_s>.allocate(capacity: 1)
    self.lock.initialize(to: os_unfair_lock_s())
  }

  deinit {
    lock.deinitialize(count: 1)
    lock.deallocate()
  }

  func clear() {
    os_unfair_lock_lock(lock)
    readIdx = 0
    writeIdx = 0
    count = 0
    currSample = 0.0
    nextSample = 0.0
    readFrac = 0.0
    hasPrimed = false
    os_unfair_lock_unlock(lock)
  }

  func writeInt16LE(_ pcmData: Data) {
    let sampleCount = pcmData.count / 2
    guard sampleCount > 0 else { return }

    os_unfair_lock_lock(lock)
    defer { os_unfair_lock_unlock(lock) }

    // Giữ độ trễ phát ổn định <= ~180 ms: nếu tràn bộ đệm thì bỏ các mẫu cũ nhất
    let maxQueued = min(capacity, 3200)
    if sampleCount >= maxQueued {
      readIdx = 0
      writeIdx = 0
      count = 0
    } else if count + sampleCount > maxQueued {
      let drop = (count + sampleCount) - maxQueued
      readIdx = (readIdx + drop) % capacity
      count -= drop
    }

    pcmData.withUnsafeBytes { rawBuf in
      guard let base = rawBuf.baseAddress?.assumingMemoryBound(to: Int16.self) else { return }
      let startOffset = max(0, sampleCount - maxQueued)
      for i in startOffset..<sampleCount {
        let sample = Float(Int16(littleEndian: base[i])) / 32768.0
        storage[writeIdx] = sample
        writeIdx = (writeIdx + 1) % capacity
        count += 1
      }
    }
  }

  /// Đọc và nội suy tuyến tính từ 16 kHz sang tần số lấy mẫu phần cứng (48 kHz / 24 kHz / 16 kHz).
  func readResampled(into dst: UnsafeMutablePointer<Float>, frameCount: Int, outputSampleRate: Double) {
    let step = 16000.0 / max(8000.0, outputSampleRate)

    os_unfair_lock_lock(lock)
    defer { os_unfair_lock_unlock(lock) }

    for i in 0..<frameCount {
      if !hasPrimed {
        if count >= 2 {
          currSample = storage[readIdx]
          readIdx = (readIdx + 1) % capacity
          nextSample = storage[readIdx]
          readIdx = (readIdx + 1) % capacity
          count -= 2
          readFrac = 0.0
          hasPrimed = true
        } else {
          dst[i] = 0.0
          continue
        }
      }

      while readFrac >= 1.0 {
        readFrac -= 1.0
        currSample = nextSample
        if count > 0 {
          nextSample = storage[readIdx]
          readIdx = (readIdx + 1) % capacity
          count -= 1
        } else {
          nextSample = 0.0
          currSample *= 0.85
          if abs(currSample) < 1e-5 {
            currSample = 0.0
            hasPrimed = false
            readFrac = 0.0
            break
          }
        }
      }

      if !hasPrimed {
        dst[i] = 0.0
      } else {
        let frac = Float(readFrac)
        dst[i] = currSample + (nextSample - currSample) * frac
        readFrac += step
      }
    }
  }
}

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
/// 1. Live Probe Capture (Tab 1 DSP Studio): phát loa + thu micro thật 16 kHz (không qua Hardware AEC) + nghe lại WAV/PCM.
/// 2. Live Hardware Loopback (Tab 2): thu-phát với VoiceProcessingIO + đẩy PCM stream vẽ sóng giọng nói live.
/// 3. Full-Duplex LAN Call Audio & Camera Capture (Tab 3): gọi Video & Thoại 2 chiều với Desktop Python.
@main
@objc class AppDelegate: FlutterAppDelegate, FlutterImplicitEngineDelegate, AVCaptureVideoDataOutputSampleBufferDelegate, AVAudioPlayerDelegate {
  private let channelName = "dgt501.aec/audio"
  private let audioStreamChannelName = "dgt501.aec/audio_stream"
  private let videoStreamChannelName = "dgt501.aec/video_stream"

  private let audioStreamHandler = BinaryEventStreamHandler()
  private let videoStreamHandler = BinaryEventStreamHandler()

  // Live Probe & Clip Playback (Tab 1)
  private var probeEngine: AVAudioEngine?
  private var probeAudioPlayer: AVAudioPlayer?
  private var probeRouteObserver: NSObjectProtocol?
  private var probeInterruptionObserver: NSObjectProtocol?
  private var probeConfigObserver: NSObjectProtocol?
  private var probeAppActiveObserver: NSObjectProtocol?
  private var probeSpeakerphone = true
  private let probeSyncQueue = DispatchQueue(label: "dgt501.aec.probe")
  private var probeCapturedData = Data()
  private var isProbeRecording = false
  private var clipAudioPlayer: AVAudioPlayer?

  // Loopback (Tab 2)
  private var loopbackEngine: AVAudioEngine?
  private var isLoopbackRunning = false

  // LAN Full-Duplex Audio (Tab 3)
  private var lanAudioEngine: AVAudioEngine?
  private var lanSourceNode: AVAudioSourceNode?
  private let lanRingBuffer = LanAudioRingBuffer(capacity: 4800)
  private var lanConfigObserver: NSObjectProtocol?
  private var lanRouteObserver: NSObjectProtocol?
  private var lanInterruptionObserver: NSObjectProtocol?
  private var lanAecEnabled = true
  private var lanSpeakerphone = true
  private var isLanAudioRunning = false
  private var isRebuildingLanAudio = false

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
      let useSpeaker = route == "speakerphone"
      lanSpeakerphone = useSpeaker
      do {
        try configureAudioSession(
          mode: .voiceChat,
          speakerphone: useSpeaker,
          allowBluetooth: !useSpeaker
        )
        result(true)
      } catch {
        result(FlutterError(code: "ROUTE_ERROR", message: error.localizedDescription, details: nil))
      }

    case "startLiveProbeRecording":
      let args = call.arguments as? [String: Any]
      guard let typed = args?["probePcm"] as? FlutterStandardTypedData else {
        result(FlutterError(code: "INVALID_ARGS", message: "Thiếu dữ liệu probePcm.", details: nil))
        return
      }
      let speakerphone = args?["speakerphone"] as? Bool ?? true
      stopAllAudioEngines()
      startLiveProbeRecording(probePcm: typed.data, speakerphone: speakerphone, result: result)

    case "stopLiveProbeRecording":
      stopLiveProbeRecording(result: result)

    case "playPcmClip":
      let args = call.arguments as? [String: Any]
      guard let typed = args?["pcm"] as? FlutterStandardTypedData else {
        result(FlutterError(code: "INVALID_ARGS", message: "Thiếu dữ liệu pcm.", details: nil))
        return
      }
      let speakerphone = args?["speakerphone"] as? Bool ?? true
      playPcmClip(pcmData: typed.data, speakerphone: speakerphone, result: result)

    case "stopPcmClip":
      stopPcmClip()
      result(true)

    case "startLiveLoopback":
      let args = call.arguments as? [String: Any]
      let enableAec = args?["enableAec"] as? Bool ?? true
      let speakerphone = args?["speakerphone"] as? Bool ?? true
      stopAllAudioEngines()
      startVoiceProcessingLoopback(enableAec: enableAec, speakerphone: speakerphone, result: result)

    case "stopLiveLoopback":
      stopVoiceProcessingLoopback()
      result(true)

    case "startLanAudio":
      let args = call.arguments as? [String: Any]
      let enableAec = args?["enableAec"] as? Bool ?? true
      let speakerphone = args?["speakerphone"] as? Bool ?? true
      stopAllAudioEngines()
      startLanAudioEngine(enableAec: enableAec, speakerphone: speakerphone, result: result)

    case "setLanAec":
      let args = call.arguments as? [String: Any]
      let enableAec = args?["enableAec"] as? Bool ?? true
      let speakerphone = args?["speakerphone"] as? Bool ?? true
      if isLanAudioRunning {
        updateLanAecLive(enableAec: enableAec, speakerphone: speakerphone, result: result)
      } else {
        lanAecEnabled = enableAec
        lanSpeakerphone = speakerphone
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
      let args = call.arguments as? [String: Any]
      let frontCamera = args?["frontCamera"] as? Bool ?? true
      startLanCameraCapture(frontCamera: frontCamera, result: result)

    case "stopLanCamera":
      stopLanCamera()
      result(true)

    default:
      result(FlutterMethodNotImplemented)
    }
  }

  private func stopAllAudioEngines() {
    stopPcmClip()
    stopProbeEngine()
    stopVoiceProcessingLoopback()
    stopLanAudio()
  }

  /// Cấu hình AVAudioSession đúng thứ tự chuẩn iOS: setCategory -> preferred params -> setActive(true) -> overrideOutputAudioPort.
  private func configureAudioSession(
    mode: AVAudioSession.Mode,
    speakerphone: Bool,
    preferredSampleRate: Double? = nil,
    preferredBufferDuration: TimeInterval? = nil,
    allowBluetooth: Bool = true
  ) throws {
    let session = AVAudioSession.sharedInstance()
    var options: AVAudioSession.CategoryOptions = []
    if allowBluetooth {
      options.insert(.allowBluetooth)
    }
    if speakerphone {
      options.insert(.defaultToSpeaker)
    }
    try session.setCategory(.playAndRecord, mode: mode, options: options)
    if let sampleRate = preferredSampleRate {
      try session.setPreferredSampleRate(sampleRate)
    }
    if let bufferDuration = preferredBufferDuration {
      try session.setPreferredIOBufferDuration(bufferDuration)
    }
    try session.setActive(true)
    try session.overrideOutputAudioPort(speakerphone ? .speaker : .none)
  }

  /// Đóng gói dữ liệu PCM16 LE 16 kHz thành bộ đệm RIFF/WAV trong bộ nhớ cho AVAudioPlayer.
  private func buildWavData(pcm16Data: Data, sampleRate: UInt32 = 16000, channels: UInt16 = 1) -> Data {
    let bitsPerSample: UInt16 = 16
    let byteRate = sampleRate * UInt32(channels) * UInt32(bitsPerSample / 8)
    let blockAlign = channels * (bitsPerSample / 8)
    let dataSize = UInt32(pcm16Data.count)
    let riffSize = UInt32(36) + dataSize

    var wav = Data(capacity: 44 + pcm16Data.count)
    wav.append(contentsOf: "RIFF".utf8)
    var leRiff = riffSize.littleEndian
    wav.append(Data(bytes: &leRiff, count: 4))
    wav.append(contentsOf: "WAVE".utf8)
    wav.append(contentsOf: "fmt ".utf8)
    var fmtSize = UInt32(16).littleEndian
    wav.append(Data(bytes: &fmtSize, count: 4))
    var audioFormat = UInt16(1).littleEndian
    wav.append(Data(bytes: &audioFormat, count: 2))
    var numCh = channels.littleEndian
    wav.append(Data(bytes: &numCh, count: 2))
    var sr = sampleRate.littleEndian
    wav.append(Data(bytes: &sr, count: 4))
    var br = byteRate.littleEndian
    wav.append(Data(bytes: &br, count: 4))
    var ba = blockAlign.littleEndian
    wav.append(Data(bytes: &ba, count: 2))
    var bps = bitsPerSample.littleEndian
    wav.append(Data(bytes: &bps, count: 2))
    wav.append(contentsOf: "data".utf8)
    var leData = dataSize.littleEndian
    wav.append(Data(bytes: &leData, count: 4))
    wav.append(pcm16Data)
    return wav
  }

  private func runWhenApplicationActive(settleDelay: TimeInterval = 0.0, action: @escaping () -> Void) {
    if let observer = probeAppActiveObserver {
      NotificationCenter.default.removeObserver(observer)
      probeAppActiveObserver = nil
    }
    let invoke = {
      if settleDelay > 0 {
        DispatchQueue.main.asyncAfter(deadline: .now() + settleDelay, execute: action)
      } else {
        action()
      }
    }
    if UIApplication.shared.applicationState == .active {
      invoke()
      return
    }
    var didRun = false
    probeAppActiveObserver = NotificationCenter.default.addObserver(
      forName: UIApplication.didBecomeActiveNotification,
      object: nil,
      queue: .main
    ) { [weak self] _ in
      guard !didRun else { return }
      didRun = true
      if let observer = self?.probeAppActiveObserver {
        NotificationCenter.default.removeObserver(observer)
        self?.probeAppActiveObserver = nil
      }
      invoke()
    }
    DispatchQueue.main.asyncAfter(deadline: .now() + 0.65) { [weak self] in
      guard !didRun else { return }
      didRun = true
      if let observer = self?.probeAppActiveObserver {
        NotificationCenter.default.removeObserver(observer)
        self?.probeAppActiveObserver = nil
      }
      action()
    }
  }

  // MARK: - 0. Live Probe Start/Stop Recording & Clip Playback (Tab 1 DSP Studio)

  private func startLiveProbeRecording(
    probePcm: Data,
    speakerphone: Bool,
    result: @escaping FlutterResult
  ) {
    let session = AVAudioSession.sharedInstance()
    if session.recordPermission != .granted {
      session.requestRecordPermission { [weak self] granted in
        DispatchQueue.main.async {
          guard let self = self else { return }
          if granted {
            // Đợi app trở lại trạng thái .active sau khi popup cấp quyền hệ thống đóng hẳn
            self.runWhenApplicationActive(settleDelay: 0.25) {
              self.beginLiveProbeEngine(probePcm: probePcm, speakerphone: speakerphone, result: result)
            }
          } else {
            result(FlutterError(code: "PERMISSION_DENIED", message: "Chưa cấp quyền Micro trên iPhone. Vào Cài đặt để bật quyền Micro cho AEC Mobile Studio.", details: nil))
          }
        }
      }
      return
    }
    runWhenApplicationActive {
      self.beginLiveProbeEngine(probePcm: probePcm, speakerphone: speakerphone, result: result)
    }
  }

  private func installProbeInputTap(on engine: AVAudioEngine) throws {
    let inputNode = engine.inputNode
    inputNode.removeTap(onBus: 0)
    let inputFormat = inputNode.outputFormat(forBus: 0)
    guard inputFormat.sampleRate > 0, inputFormat.channelCount > 0 else {
      throw NSError(domain: "AEC", code: -13, userInfo: [NSLocalizedDescriptionKey: "Invalid microphone input format"])
    }
    guard let targetInt16Format = AVAudioFormat(
      commonFormat: .pcmFormatInt16,
      sampleRate: 16000,
      channels: 1,
      interleaved: true
    ) else {
      throw NSError(domain: "AEC", code: -10, userInfo: [NSLocalizedDescriptionKey: "Cannot create capture format"])
    }
    let converter = AVAudioConverter(from: inputFormat, to: targetInt16Format)

    inputNode.installTap(onBus: 0, bufferSize: 1024, format: inputFormat) { [weak self] buffer, _ in
      guard let self = self, let conv = converter else { return }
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
      guard convError == nil, outBuf.frameLength > 0, let ptr = outBuf.int16ChannelData else { return }
      let byteCount = Int(outBuf.frameLength) * MemoryLayout<Int16>.size
      let chunk = Data(bytes: ptr[0], count: byteCount)

      self.probeSyncQueue.async {
        if self.isProbeRecording {
          self.probeCapturedData.append(chunk)
        }
      }

      // Đẩy sóng live lên EventChannel để Tab 1 hiện mức âm lượng nhảy theo giọng nói
      DispatchQueue.main.async {
        self.audioStreamHandler.sink?(FlutterStandardTypedData(bytes: chunk))
      }
    }
  }

  private func beginLiveProbeEngine(
    probePcm: Data,
    speakerphone: Bool,
    result: @escaping FlutterResult
  ) {
    stopProbeEngine()
    let sampleCount = probePcm.count / 2
    guard sampleCount > 0 else {
      result(FlutterError(code: "INVALID_ARGS", message: "Tín hiệu probe rỗng.", details: nil))
      return
    }

    do {
      // Tắt Hardware AEC (mode: .default), giữ sample rate phần cứng gốc để không gây sụp/im đường phát lần đầu
      try configureAudioSession(
        mode: .default,
        speakerphone: speakerphone,
        preferredSampleRate: nil,
        preferredBufferDuration: 0.02,
        allowBluetooth: !speakerphone
      )

      probeSpeakerphone = speakerphone
      probeSyncQueue.sync {
        probeCapturedData = Data(capacity: 16000 * 2 * 10)
        isProbeRecording = false
      }

      // 1. Chuẩn bị sẵn AVAudioPlayer (tạo WAV + pre-roll buffer) TRƯỚC khi mở ghi Micro để giảm tối đa độ trễ khởi động
      let session = AVAudioSession.sharedInstance()
      let wavData = buildWavData(pcm16Data: probePcm, sampleRate: 16000, channels: 1)
      let player = try AVAudioPlayer(data: wavData, fileTypeHint: AVFileType.wav.rawValue)
      player.numberOfLoops = -1
      player.volume = 1.0
      player.prepareToPlay()
      probeAudioPlayer = player

      probeRouteObserver = NotificationCenter.default.addObserver(
        forName: AVAudioSession.routeChangeNotification,
        object: session,
        queue: .main
      ) { [weak self] note in
        let rawReason = note.userInfo?[AVAudioSessionRouteChangeReasonKey] as? UInt
        let reason = rawReason.flatMap(AVAudioSession.RouteChangeReason.init(rawValue:))
        if reason != .override {
          self?.ensureProbeAudioActive(restartTapIfNeeded: false)
        }
      }
      probeInterruptionObserver = NotificationCenter.default.addObserver(
        forName: AVAudioSession.interruptionNotification,
        object: session,
        queue: .main
      ) { [weak self] note in
        guard let rawType = note.userInfo?[AVAudioSessionInterruptionTypeKey] as? UInt,
              let type = AVAudioSession.InterruptionType(rawValue: rawType),
              type == .ended else { return }
        self?.ensureProbeAudioActive(restartTapIfNeeded: true)
      }

      // 2. Khởi chạy AVAudioEngine chỉ để thu Micro (chưa gom mẫu cho tới đúng thời điểm loa bắt đầu phát)
      let engine = AVAudioEngine()
      probeEngine = engine
      probeConfigObserver = NotificationCenter.default.addObserver(
        forName: .AVAudioEngineConfigurationChange,
        object: engine,
        queue: .main
      ) { [weak self] _ in
        self?.ensureProbeAudioActive(restartTapIfNeeded: true)
      }
      try installProbeInputTap(on: engine)
      engine.prepare()
      try engine.start()

      // 3. Khẳng định lại loa ngoài, phát âm thanh và bật cờ ghi đồng bộ ngay thời điểm player.play() bắt đầu
      if speakerphone {
        try? session.overrideOutputAudioPort(.speaker)
      }
      if !player.play() {
        try session.setActive(true)
        if speakerphone {
          try? session.overrideOutputAudioPort(.speaker)
        }
        guard player.play() else {
          throw NSError(domain: "AEC", code: -14, userInfo: [NSLocalizedDescriptionKey: "AVAudioPlayer không thể phát tín hiệu ra loa ngoài."])
        }
      }
      probeSyncQueue.sync {
        probeCapturedData.removeAll(keepingCapacity: true)
        isProbeRecording = true
      }
      result(true)
    } catch {
      stopProbeEngine()
      result(FlutterError(code: "PROBE_CAPTURE_ERROR", message: error.localizedDescription, details: nil))
    }
  }

  private func ensureProbeAudioActive(restartTapIfNeeded: Bool) {
    var recording = false
    probeSyncQueue.sync {
      recording = isProbeRecording
    }
    guard recording else { return }

    let session = AVAudioSession.sharedInstance()
    do {
      try session.setActive(true)
      if probeSpeakerphone {
        let onSpeaker = session.currentRoute.outputs.contains { $0.portType == .builtInSpeaker }
        if !onSpeaker {
          try session.overrideOutputAudioPort(.speaker)
        }
      }
      if let engine = probeEngine, !engine.isRunning {
        if restartTapIfNeeded {
          try installProbeInputTap(on: engine)
        }
        engine.prepare()
        try engine.start()
      }
      if let player = probeAudioPlayer, !player.isPlaying {
        player.prepareToPlay()
        player.play()
      }
    } catch {
      // Bỏ qua nếu phiên thu âm đang dừng
    }
  }

  private func stopLiveProbeRecording(result: @escaping FlutterResult) {
    var captured = Data()
    probeSyncQueue.sync {
      isProbeRecording = false
      captured = probeCapturedData
      probeCapturedData = Data()
    }
    stopProbeEngine()
    result(FlutterStandardTypedData(bytes: captured))
  }

  private func stopProbeEngine() {
    probeSyncQueue.sync {
      isProbeRecording = false
    }
    if let observer = probeAppActiveObserver {
      NotificationCenter.default.removeObserver(observer)
      probeAppActiveObserver = nil
    }
    if let observer = probeRouteObserver {
      NotificationCenter.default.removeObserver(observer)
      probeRouteObserver = nil
    }
    if let observer = probeInterruptionObserver {
      NotificationCenter.default.removeObserver(observer)
      probeInterruptionObserver = nil
    }
    if let observer = probeConfigObserver {
      NotificationCenter.default.removeObserver(observer)
      probeConfigObserver = nil
    }
    probeAudioPlayer?.stop()
    probeAudioPlayer = nil
    probeEngine?.inputNode.removeTap(onBus: 0)
    probeEngine?.stop()
    probeEngine = nil
  }

  private func playPcmClip(pcmData: Data, speakerphone: Bool, result: @escaping FlutterResult) {
    stopPcmClip()
    let sampleCount = pcmData.count / 2
    guard sampleCount > 0 else {
      result(true)
      return
    }
    do {
      try configureAudioSession(
        mode: .default,
        speakerphone: speakerphone,
        allowBluetooth: !speakerphone
      )
      let wavData = buildWavData(pcm16Data: pcmData, sampleRate: 16000, channels: 1)
      let player = try AVAudioPlayer(data: wavData, fileTypeHint: AVFileType.wav.rawValue)
      player.delegate = self
      player.volume = 1.0
      player.prepareToPlay()
      guard player.play() else {
        throw NSError(domain: "AEC", code: -15, userInfo: [NSLocalizedDescriptionKey: "Không thể phát đoạn âm thanh qua loa."])
      }
      clipAudioPlayer = player
      result(true)
    } catch {
      stopPcmClip()
      result(FlutterError(code: "CLIP_PLAY_ERROR", message: error.localizedDescription, details: nil))
    }
  }

  private func stopPcmClip() {
    clipAudioPlayer?.delegate = nil
    clipAudioPlayer?.stop()
    clipAudioPlayer = nil
  }

  func audioPlayerDidFinishPlaying(_ player: AVAudioPlayer, successfully flag: Bool) {
    if player === clipAudioPlayer {
      stopPcmClip()
    }
  }

  /// Tách riêng kênh 0 (mono) khi VoiceProcessingIO trên iOS 17/18 trả về nhiều hơn 1 kênh đầu vào
  /// để tránh AVAudioConverter gộp nhầm kênh phụ/tham chiếu vào luồng micro gửi đi.
  static func extractMonoChannel0(
    from buffer: AVAudioPCMBuffer,
    monoFormat: AVAudioFormat
  ) -> AVAudioPCMBuffer? {
    if buffer.format.channelCount == 1 {
      return buffer
    }
    guard buffer.format.commonFormat == .pcmFormatFloat32,
          !buffer.format.isInterleaved,
          let srcChannels = buffer.floatChannelData,
          let monoBuf = AVAudioPCMBuffer(pcmFormat: monoFormat, frameCapacity: buffer.frameLength),
          let dstChannels = monoBuf.floatChannelData else {
      return nil
    }
    let frames = Int(buffer.frameLength)
    monoBuf.frameLength = buffer.frameLength
    if frames > 0 {
      memcpy(dstChannels[0], srcChannels[0], frames * MemoryLayout<Float>.size)
    }
    return monoBuf
  }

  // MARK: - 1. Live Loopback (Tab 2) + Stream PCM để vẽ sóng giọng nói thật

  private func startVoiceProcessingLoopback(
    enableAec: Bool,
    speakerphone: Bool,
    result: @escaping FlutterResult
  ) {
    stopVoiceProcessingLoopback()
    do {
      // Luôn dùng cùng chế độ .voiceChat + VoiceProcessingIO và bật/tắt bằng isVoiceProcessingBypassed
      // để giữ nguyên mức loa & độ lợi micro công bằng khi đối chiếu Bật vs Tắt AEC.
      try configureAudioSession(
        mode: .voiceChat,
        speakerphone: speakerphone,
        preferredSampleRate: 16000,
        preferredBufferDuration: 0.02
      )

      let engine = AVAudioEngine()
      let inputNode = engine.inputNode
      let outputNode = engine.outputNode
      let mainMixer = engine.mainMixerNode

      if #available(iOS 13.0, *) {
        if !inputNode.isVoiceProcessingEnabled {
          try inputNode.setVoiceProcessingEnabled(true)
        }
        if !outputNode.isVoiceProcessingEnabled {
          try outputNode.setVoiceProcessingEnabled(true)
        }
        inputNode.isVoiceProcessingBypassed = !enableAec
        inputNode.isVoiceProcessingAGCEnabled = false
      }

      let inputFormat = inputNode.outputFormat(forBus: 0)
      engine.connect(inputNode, to: mainMixer, format: inputFormat)

      let tapMonoFormat: AVAudioFormat = {
        if inputFormat.channelCount == 1 { return inputFormat }
        return AVAudioFormat(
          commonFormat: .pcmFormatFloat32,
          sampleRate: inputFormat.sampleRate,
          channels: 1,
          interleaved: false
        ) ?? inputFormat
      }()

      if let targetInt16Format = AVAudioFormat(
        commonFormat: .pcmFormatInt16,
        sampleRate: 16000,
        channels: 1,
        interleaved: true
      ), let converter = AVAudioConverter(from: tapMonoFormat, to: targetInt16Format) {
        inputNode.installTap(onBus: 0, bufferSize: 512, format: inputFormat) { [weak self] buffer, _ in
          guard let self = self, self.isLoopbackRunning else { return }
          let sourceBuf = Self.extractMonoChannel0(from: buffer, monoFormat: tapMonoFormat) ?? buffer
          let ratio = 16000.0 / max(1.0, inputFormat.sampleRate)
          let outFrames = AVAudioFrameCount(max(64, Int(Double(sourceBuf.frameLength) * ratio) + 16))
          guard let outBuf = AVAudioPCMBuffer(pcmFormat: targetInt16Format, frameCapacity: outFrames) else {
            return
          }
          var consumed = false
          var convError: NSError?
          converter.convert(to: outBuf, error: &convError) { _, outStatus in
            if consumed {
              outStatus.pointee = .noDataNow
              return nil
            }
            consumed = true
            outStatus.pointee = .haveData
            return sourceBuf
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
      }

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
    isLoopbackRunning = false
    loopbackEngine?.inputNode.removeTap(onBus: 0)
    loopbackEngine?.stop()
    loopbackEngine = nil
  }

  // MARK: - 2. Full-Duplex LAN Audio (Tab 3)

  private func updateLanAecLive(
    enableAec: Bool,
    speakerphone: Bool,
    result: @escaping FlutterResult
  ) {
    if #available(iOS 13.0, *),
       let engine = lanAudioEngine,
       engine.isRunning,
       speakerphone == lanSpeakerphone,
       engine.inputNode.isVoiceProcessingEnabled {
      // Bật/tắt AEC nóng trực tiếp qua isVoiceProcessingBypassed (0 ms, giữ nguyên âm lượng & tuyến loa)
      lanAecEnabled = enableAec
      engine.inputNode.isVoiceProcessingBypassed = !enableAec
      engine.inputNode.isVoiceProcessingAGCEnabled = false
      let active = !engine.inputNode.isVoiceProcessingBypassed
      result(["running": true, "aecEnabled": active, "nsEnabled": active])
      return
    }
    startLanAudioEngine(enableAec: enableAec, speakerphone: speakerphone, result: result)
  }

  private func buildAndStartLanAudioEngine(
    enableAec: Bool,
    speakerphone: Bool,
    clearRingBuffer: Bool
  ) throws {
    teardownLanAudioEngineOnly()

    // Luôn chạy cùng AVAudioSession.mode = .voiceChat + VoiceProcessingIO để 2 trạng thái Bật/Tắt AEC
    // có cùng thanh âm lượng phần cứng & cùng tuyến loa; chỉ bật/tắt khử vọng qua isVoiceProcessingBypassed.
    try configureAudioSession(
      mode: .voiceChat,
      speakerphone: speakerphone,
      preferredSampleRate: nil,
      preferredBufferDuration: 0.02,
      allowBluetooth: !speakerphone
    )

    if clearRingBuffer {
      lanRingBuffer.clear()
    }
    lanAecEnabled = enableAec
    lanSpeakerphone = speakerphone

    let engine = AVAudioEngine()
    let inputNode = engine.inputNode
    let outputNode = engine.outputNode
    let mainMixer = engine.mainMixerNode

    if #available(iOS 13.0, *) {
      if !inputNode.isVoiceProcessingEnabled {
        try inputNode.setVoiceProcessingEnabled(true)
      }
      if !outputNode.isVoiceProcessingEnabled {
        try outputNode.setVoiceProcessingEnabled(true)
      }
      // enableAec = true -> isVoiceProcessingBypassed = false (AEC phần cứng HOẠT ĐỘNG)
      // enableAec = false -> isVoiceProcessingBypassed = true (bỏ qua AEC để đối chiếu tiếng vọng)
      inputNode.isVoiceProcessingBypassed = !enableAec
      // Tắt AGC để không tự khuếch đại micro +20..30 dB gây hút loa máy bên cạnh khi bật AEC
      inputNode.isVoiceProcessingAGCEnabled = false
    }

    // Lấy tần số lấy mẫu phần cứng thực tế SAU khi bật VoiceProcessingIO để AVAudioSourceNode khớp 100%
    let hwOutFormat = outputNode.outputFormat(forBus: 0)
    let hwInFormat = outputNode.inputFormat(forBus: 0)
    let mixerFormat = mainMixer.outputFormat(forBus: 0)
    let outSampleRate: Double = {
      if hwOutFormat.sampleRate > 0 { return hwOutFormat.sampleRate }
      if hwInFormat.sampleRate > 0 { return hwInFormat.sampleRate }
      if mixerFormat.sampleRate > 0 { return mixerFormat.sampleRate }
      let sr = AVAudioSession.sharedInstance().sampleRate
      return sr > 0 ? sr : 48000.0
    }()

    guard let sourceFormat = AVAudioFormat(
      commonFormat: .pcmFormatFloat32,
      sampleRate: outSampleRate,
      channels: 1,
      interleaved: false
    ) else {
      throw NSError(domain: "AEC", code: -1, userInfo: [NSLocalizedDescriptionKey: "Cannot create LAN playback format"])
    }

    let ringBuffer = self.lanRingBuffer
    let sourceNode = AVAudioSourceNode(format: sourceFormat) { _, _, frameCount, audioBufferList -> OSStatus in
      let abl = UnsafeMutableAudioBufferListPointer(audioBufferList)
      guard let firstBuf = abl.first, let rawPtr = firstBuf.mData else {
        return noErr
      }
      let dst = rawPtr.assumingMemoryBound(to: Float.self)
      ringBuffer.readResampled(
        into: dst,
        frameCount: Int(frameCount),
        outputSampleRate: outSampleRate
      )
      if abl.count > 1 {
        let byteCount = Int(frameCount) * MemoryLayout<Float>.size
        for ch in 1..<abl.count {
          if let chPtr = abl[ch].mData {
            memcpy(chPtr, rawPtr, byteCount)
          }
        }
      }
      return noErr
    }

    engine.attach(sourceNode)
    engine.connect(sourceNode, to: mainMixer, format: sourceFormat)
    engine.connect(mainMixer, to: outputNode, format: nil)
    mainMixer.outputVolume = 1.0

    let inputFormat = inputNode.outputFormat(forBus: 0)
    guard inputFormat.sampleRate > 0, inputFormat.channelCount > 0 else {
      throw NSError(domain: "AEC", code: -3, userInfo: [NSLocalizedDescriptionKey: "Invalid LAN mic input format"])
    }
    let tapMonoFormat: AVAudioFormat = {
      if inputFormat.channelCount == 1 { return inputFormat }
      return AVAudioFormat(
        commonFormat: .pcmFormatFloat32,
        sampleRate: inputFormat.sampleRate,
        channels: 1,
        interleaved: false
      ) ?? inputFormat
    }()
    guard let targetInt16Format = AVAudioFormat(
      commonFormat: .pcmFormatInt16,
      sampleRate: 16000,
      channels: 1,
      interleaved: true
    ) else {
      throw NSError(domain: "AEC", code: -2, userInfo: [NSLocalizedDescriptionKey: "Cannot create capture format"])
    }
    let converter = AVAudioConverter(from: tapMonoFormat, to: targetInt16Format)

    inputNode.installTap(onBus: 0, bufferSize: 512, format: inputFormat) { [weak self] buffer, _ in
      guard let self = self, self.isLanAudioRunning, let conv = converter else { return }
      let sourceBuf = Self.extractMonoChannel0(from: buffer, monoFormat: tapMonoFormat) ?? buffer
      let ratio = 16000.0 / max(1.0, inputFormat.sampleRate)
      let outFrames = AVAudioFrameCount(max(64, Int(Double(sourceBuf.frameLength) * ratio) + 16))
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
        return sourceBuf
      }
      guard convError == nil, outBuf.frameLength > 0, let int16Ptr = outBuf.int16ChannelData else {
        return
      }
      // Bù độ lợi mềm +10 dB (có giới hạn tanh chống vỡ tiếng) vì isVoiceProcessingAGCEnabled = false
      // khiến micro iPhone ở khoảng cách gọi video (~40 cm) thường chỉ đạt -44..-50 dB, quá nhỏ cho AEC phía Desktop.
      let sampleCount = Int(outBuf.frameLength)
      let samples = int16Ptr[0]
      let voiceGain: Float = 3.16
      for idx in 0..<sampleCount {
        let normalized = (Float(samples[idx]) / 32768.0) * voiceGain
        let limited = tanhf(normalized)
        let scaled = max(-32767.0, min(32767.0, limited * 32767.0))
        samples[idx] = Int16(scaled)
      }
      let byteCount = sampleCount * MemoryLayout<Int16>.size
      let data = Data(bytes: samples, count: byteCount)
      DispatchQueue.main.async {
        self.audioStreamHandler.sink?(FlutterStandardTypedData(bytes: data))
      }
    }

    engine.prepare()
    try engine.start()

    lanAudioEngine = engine
    lanSourceNode = sourceNode
    isLanAudioRunning = true

    // Chỉ gọi override sang loa ngoài nếu iOS thực sự tụt về loa thoại (không gọi ép thừa làm xáo trộn tham chiếu VPIO)
    let session = AVAudioSession.sharedInstance()
    if speakerphone {
      enforceLanSpeakerRouteIfNeeded()
      DispatchQueue.main.asyncAfter(deadline: .now() + 0.15) { [weak self] in
        guard let self = self, self.isLanAudioRunning, self.lanSpeakerphone else { return }
        self.enforceLanSpeakerRouteIfNeeded()
      }
    }

    lanConfigObserver = NotificationCenter.default.addObserver(
      forName: .AVAudioEngineConfigurationChange,
      object: engine,
      queue: .main
    ) { [weak self] _ in
      self?.recoverLanAudioAfterConfigChange()
    }
    lanRouteObserver = NotificationCenter.default.addObserver(
      forName: AVAudioSession.routeChangeNotification,
      object: session,
      queue: .main
    ) { [weak self] note in
      let rawReason = note.userInfo?[AVAudioSessionRouteChangeReasonKey] as? UInt
      let reason = rawReason.flatMap(AVAudioSession.RouteChangeReason.init(rawValue:))
      if reason != .override {
        self?.enforceLanSpeakerRouteIfNeeded()
      }
    }
    lanInterruptionObserver = NotificationCenter.default.addObserver(
      forName: AVAudioSession.interruptionNotification,
      object: session,
      queue: .main
    ) { [weak self] note in
      guard let rawType = note.userInfo?[AVAudioSessionInterruptionTypeKey] as? UInt,
            let type = AVAudioSession.InterruptionType(rawValue: rawType),
            type == .ended else { return }
      self?.recoverLanAudioAfterConfigChange()
    }
  }

  private func enforceLanSpeakerRouteIfNeeded() {
    guard isLanAudioRunning, lanSpeakerphone else { return }
    let session = AVAudioSession.sharedInstance()
    let outputs = session.currentRoute.outputs
    let hasExternalOutput = outputs.contains {
      $0.portType == .headphones || $0.portType == .bluetoothA2DP || $0.portType == .bluetoothHFP || $0.portType == .bluetoothLE || $0.portType == .usbAudio
    }
    let onSpeaker = outputs.contains { $0.portType == .builtInSpeaker }
    if !hasExternalOutput && !onSpeaker {
      try? session.setActive(true)
      try? session.overrideOutputAudioPort(.speaker)
    }
  }

  private func recoverLanAudioAfterConfigChange() {
    guard isLanAudioRunning, !isRebuildingLanAudio else { return }
    isRebuildingLanAudio = true
    DispatchQueue.main.asyncAfter(deadline: .now() + 0.08) { [weak self] in
      guard let self = self else { return }
      defer { self.isRebuildingLanAudio = false }
      guard self.isLanAudioRunning else { return }
      do {
        try self.buildAndStartLanAudioEngine(
          enableAec: self.lanAecEnabled,
          speakerphone: self.lanSpeakerphone,
          clearRingBuffer: false
        )
      } catch {
        // Thử lại nếu đang dở phiên chuyển đổi tuyến âm thanh
      }
    }
  }

  private func startLanAudioEngine(
    enableAec: Bool,
    speakerphone: Bool,
    result: @escaping FlutterResult
  ) {
    stopLanAudio()
    do {
      try buildAndStartLanAudioEngine(
        enableAec: enableAec,
        speakerphone: speakerphone,
        clearRingBuffer: true
      )
      result(["running": true, "aecEnabled": enableAec, "nsEnabled": enableAec])
    } catch {
      stopLanAudio()
      result(FlutterError(code: "LAN_AUDIO_ERROR", message: error.localizedDescription, details: nil))
    }
  }

  private func scheduleRemoteAudio(pcmData: Data) {
    guard isLanAudioRunning, !pcmData.isEmpty else { return }
    lanRingBuffer.writeInt16LE(pcmData)
    if let engine = lanAudioEngine, !engine.isRunning {
      recoverLanAudioAfterConfigChange()
    }
  }

  private func teardownLanAudioEngineOnly() {
    if let observer = lanConfigObserver {
      NotificationCenter.default.removeObserver(observer)
      lanConfigObserver = nil
    }
    if let observer = lanRouteObserver {
      NotificationCenter.default.removeObserver(observer)
      lanRouteObserver = nil
    }
    if let observer = lanInterruptionObserver {
      NotificationCenter.default.removeObserver(observer)
      lanInterruptionObserver = nil
    }
    lanAudioEngine?.inputNode.removeTap(onBus: 0)
    lanAudioEngine?.stop()
    if let src = lanSourceNode {
      lanAudioEngine?.detach(src)
    }
    lanSourceNode = nil
    lanAudioEngine = nil
  }

  private func stopLanAudio() {
    isLanAudioRunning = false
    isRebuildingLanAudio = false
    teardownLanAudioEngineOnly()
    lanRingBuffer.clear()
  }

  // MARK: - 3. Native Camera Capture (Tab 3 — Cam trước mặc định & hỗ trợ đổi Cam trước/sau)

  private func selectCameraDevice(frontCamera: Bool) -> AVCaptureDevice? {
    let preferredPosition: AVCaptureDevice.Position = frontCamera ? .front : .back
    let discovery = AVCaptureDevice.DiscoverySession(
      deviceTypes: [.builtInWideAngleCamera, .builtInTrueDepthCamera],
      mediaType: .video,
      position: preferredPosition
    )
    if let found = discovery.devices.first {
      return found
    }
    if let direct = AVCaptureDevice.default(.builtInWideAngleCamera, for: .video, position: preferredPosition) {
      return direct
    }
    return AVCaptureDevice.default(for: .video)
  }

  private func startLanCameraCapture(frontCamera: Bool = true, result: @escaping FlutterResult) {
    stopLanCamera()

    let status = AVCaptureDevice.authorizationStatus(for: .video)
    switch status {
    case .denied, .restricted:
      result(FlutterError(code: "CAMERA_PERMISSION_DENIED", message: "Chưa cấp quyền Camera trên iOS. Vào Cài đặt để bật quyền Camera cho AEC Mobile Studio.", details: nil))
      return
    case .notDetermined:
      AVCaptureDevice.requestAccess(for: .video) { [weak self] granted in
        DispatchQueue.main.async {
          guard let self = self else { return }
          if granted {
            self.beginLanCameraSession(frontCamera: frontCamera, result: result)
          } else {
            result(FlutterError(code: "CAMERA_PERMISSION_DENIED", message: "Chưa cấp quyền Camera trên iOS.", details: nil))
          }
        }
      }
      return
    case .authorized:
      beginLanCameraSession(frontCamera: frontCamera, result: result)
    @unknown default:
      beginLanCameraSession(frontCamera: frontCamera, result: result)
    }
  }

  private func beginLanCameraSession(frontCamera: Bool, result: @escaping FlutterResult) {
    stopLanCamera()

    guard let camDevice = selectCameraDevice(frontCamera: frontCamera) else {
      result(FlutterError(code: "NO_CAMERA", message: "Không tìm thấy Camera (iOS Simulator không có camera thật).", details: nil))
      return
    }

    do {
      let session = AVCaptureSession()
      // Tránh AVCaptureSession tự chỉnh lại AVAudioSession đang chạy VoiceProcessingIO của cuộc gọi Online
      session.usesApplicationAudioSession = false
      session.automaticallyConfiguresApplicationAudioSession = false
      session.beginConfiguration()

      // BẮT BUỘC addInput TRƯỚC khi chọn sessionPreset:
      // Trên iPhone 15 Pro Max / iOS mới, đặt .cif352x288 trước sẽ khiến canAddInput(frontCamera) trả về false!
      let input = try AVCaptureDeviceInput(device: camDevice)
      guard session.canAddInput(input) else {
        session.commitConfiguration()
        result(FlutterError(code: "CAMERA_INPUT_ERROR", message: "Không thể gắn nguồn Camera thiết bị vào phiên ghi hình.", details: nil))
        return
      }
      session.addInput(input)

      let preferredPresets: [AVCaptureSession.Preset] = [
        .vga640x480,
        .medium,
        .cif352x288,
        .low,
        .high,
      ]
      for preset in preferredPresets where session.canSetSessionPreset(preset) {
        session.sessionPreset = preset
        break
      }

      let output = AVCaptureVideoDataOutput()
      output.alwaysDiscardsLateVideoFrames = true
      output.videoSettings = [
        kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA,
      ]
      output.setSampleBufferDelegate(self, queue: videoQueue)
      guard session.canAddOutput(output) else {
        session.commitConfiguration()
        result(FlutterError(code: "CAMERA_OUTPUT_ERROR", message: "Không thể gắn luồng xuất khung hình Camera.", details: nil))
        return
      }
      session.addOutput(output)

      if let connection = output.connection(with: .video) {
        if connection.isVideoOrientationSupported {
          connection.videoOrientation = .portrait
        }
        if connection.isVideoMirroringSupported {
          connection.automaticallyAdjustsVideoMirroring = false
          connection.isVideoMirrored = (camDevice.position == .front)
        }
      }

      session.commitConfiguration()
      captureSession = session
      videoQueue.async { [weak self] in
        self?.lastVideoTimestamp = 0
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
