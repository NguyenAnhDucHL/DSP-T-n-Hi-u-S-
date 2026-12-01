import AVFoundation
import Flutter
import UIKit
import XCTest

class RunnerTests: XCTestCase {

  func testAvAudioPlayerAndInputOnlyEngineStartTogether() throws {
    let session = AVAudioSession.sharedInstance()
    try session.setCategory(.playAndRecord, mode: .default, options: [.defaultToSpeaker])
    try session.setActive(true)

    // Tạo 0.25s tín hiệu sin 16 kHz Mono PCM16 đóng gói WAV 44 byte
    let sampleCount = 4000
    var pcm = Data(capacity: sampleCount * 2)
    for i in 0..<sampleCount {
      let s = Int16(sin(2.0 * Double.pi * 440.0 * Double(i) / 16000.0) * 12000.0)
      var le = s.littleEndian
      pcm.append(Data(bytes: &le, count: 2))
    }

    var wav = Data(capacity: 44 + pcm.count)
    wav.append(contentsOf: "RIFF".utf8)
    var riffSize = UInt32(36 + pcm.count).littleEndian
    wav.append(Data(bytes: &riffSize, count: 4))
    wav.append(contentsOf: "WAVE".utf8)
    wav.append(contentsOf: "fmt ".utf8)
    var fmtSize = UInt32(16).littleEndian
    wav.append(Data(bytes: &fmtSize, count: 4))
    var fmt = UInt16(1).littleEndian
    wav.append(Data(bytes: &fmt, count: 2))
    var ch = UInt16(1).littleEndian
    wav.append(Data(bytes: &ch, count: 2))
    var sr = UInt32(16000).littleEndian
    wav.append(Data(bytes: &sr, count: 4))
    var br = UInt32(32000).littleEndian
    wav.append(Data(bytes: &br, count: 4))
    var ba = UInt16(2).littleEndian
    wav.append(Data(bytes: &ba, count: 2))
    var bps = UInt16(16).littleEndian
    wav.append(Data(bytes: &bps, count: 2))
    wav.append(contentsOf: "data".utf8)
    var dataSize = UInt32(pcm.count).littleEndian
    wav.append(Data(bytes: &dataSize, count: 4))
    wav.append(pcm)

    let engine = AVAudioEngine()
    let inputNode = engine.inputNode
    let inputFormat = inputNode.outputFormat(forBus: 0)
    XCTAssertGreaterThan(inputFormat.sampleRate, 0)
    inputNode.installTap(onBus: 0, bufferSize: 1024, format: inputFormat) { _, _ in }
    engine.prepare()
    try engine.start()
    XCTAssertTrue(engine.isRunning)

    let player = try AVAudioPlayer(data: wav, fileTypeHint: AVFileType.wav.rawValue)
    player.numberOfLoops = -1
    player.volume = 1.0
    XCTAssertTrue(player.prepareToPlay())
    XCTAssertTrue(player.play())
    XCTAssertTrue(player.isPlaying)

    player.stop()
    inputNode.removeTap(onBus: 0)
    engine.stop()
  }

}
