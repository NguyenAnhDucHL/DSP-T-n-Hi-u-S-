import AVFoundation
import Flutter
import UIKit
import XCTest
@testable import Runner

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

  func testLanAudioRingBufferAndSourceNodeResampling() throws {
    let session = AVAudioSession.sharedInstance()
    try session.setCategory(.playAndRecord, mode: .voiceChat, options: [.defaultToSpeaker])
    try session.setActive(true)

    let ring = LanAudioRingBuffer(capacity: 4800)
    var pcm = Data(capacity: 256 * 2)
    for i in 0..<256 {
      let s = Int16(sin(2.0 * Double.pi * 440.0 * Double(i) / 16000.0) * 16000.0)
      var le = s.littleEndian
      pcm.append(Data(bytes: &le, count: 2))
    }
    ring.writeInt16LE(pcm)

    var out48k = [Float](repeating: 0.0, count: 768)
    out48k.withUnsafeMutableBufferPointer { ptr in
      ring.readResampled(into: ptr.baseAddress!, frameCount: 768, outputSampleRate: 48000.0)
    }
    let energy = out48k.reduce(0.0) { $0 + Double($1 * $1) } / Double(out48k.count)
    XCTAssertGreaterThan(energy, 0.05, "Ring buffer must output non-silent resampled audio")

    // Đảm bảo AVAudioSourceNode + AVAudioEngine khởi chạy sạch cùng input tap
    let engine = AVAudioEngine()
    let inputNode = engine.inputNode
    let outputNode = engine.outputNode
    let mainMixer = engine.mainMixerNode
    let outRate = max(16000.0, outputNode.inputFormat(forBus: 0).sampleRate)
    let srcFmt = AVAudioFormat(
      commonFormat: .pcmFormatFloat32,
      sampleRate: outRate,
      channels: 1,
      interleaved: false
    )!
    let srcNode = AVAudioSourceNode(format: srcFmt) { _, _, frameCount, ablPtr -> OSStatus in
      let abl = UnsafeMutableAudioBufferListPointer(ablPtr)
      if let data = abl.first?.mData {
        ring.readResampled(
          into: data.assumingMemoryBound(to: Float.self),
          frameCount: Int(frameCount),
          outputSampleRate: outRate
        )
      }
      return noErr
    }
    engine.attach(srcNode)
    engine.connect(srcNode, to: mainMixer, format: srcFmt)
    engine.connect(mainMixer, to: outputNode, format: nil)
    let inFmt = inputNode.outputFormat(forBus: 0)
    inputNode.installTap(onBus: 0, bufferSize: 512, format: inFmt) { _, _ in }
    engine.prepare()
    try engine.start()
    XCTAssertTrue(engine.isRunning)

    inputNode.removeTap(onBus: 0)
    engine.stop()
  }

  func testExtractMonoChannel0DropsAuxiliaryEchoChannels() throws {
    let stereoFmt = AVAudioFormat(
      commonFormat: .pcmFormatFloat32,
      sampleRate: 48000,
      channels: 2,
      interleaved: false
    )!
    let monoFmt = AVAudioFormat(
      commonFormat: .pcmFormatFloat32,
      sampleRate: 48000,
      channels: 1,
      interleaved: false
    )!
    let stereoBuf = AVAudioPCMBuffer(pcmFormat: stereoFmt, frameCapacity: 64)!
    stereoBuf.frameLength = 64
    for i in 0..<64 {
      stereoBuf.floatChannelData![0][i] = 0.25
      stereoBuf.floatChannelData![1][i] = -0.95
    }

    let extracted = try XCTUnwrap(AppDelegate.extractMonoChannel0(from: stereoBuf, monoFormat: monoFmt))
    XCTAssertEqual(extracted.format.channelCount, 1)
    XCTAssertEqual(extracted.frameLength, 64)
    XCTAssertEqual(extracted.floatChannelData![0][0], 0.25, accuracy: 1e-6)
    XCTAssertEqual(extracted.floatChannelData![0][63], 0.25, accuracy: 1e-6)
  }

}
