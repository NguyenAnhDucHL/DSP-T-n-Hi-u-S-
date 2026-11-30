package com.dgt501.aec_mobile_app

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.media.AudioAttributes
import android.media.AudioFormat
import android.media.AudioManager
import android.media.AudioRecord
import android.media.AudioTrack
import android.media.MediaRecorder
import android.media.audiofx.AcousticEchoCanceler
import android.media.audiofx.NoiseSuppressor
import android.os.Build
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel
import java.util.concurrent.atomic.AtomicBoolean

/**
 * Cầu nối Native Android cho ứng dụng AEC Mobile Studio (DGT501).
 *
 * Hỗ trợ:
 * 1. Kiểm tra khả năng Hardware AEC (AcousticEchoCanceler) & NoiseSuppressor trên chip thiết bị.
 * 2. Định tuyến loa ngoài / loa trong (AudioManager.MODE_IN_COMMUNICATION).
 * 3. Thu-phát Loopback thời gian thực 16 kHz qua AudioRecord + AudioTrack gắn Hardware AEC.
 */
class MainActivity : FlutterActivity() {
    companion object {
        private const val CHANNEL_NAME = "dgt501.aec/audio"
        private const val REQ_RECORD_AUDIO = 5011
        private const val SAMPLE_RATE = 16000
    }

    private val isLoopbackRunning = AtomicBoolean(false)
    private var loopbackThread: Thread? = null
    private var activeAec: AcousticEchoCanceler? = null
    private var activeNs: NoiseSuppressor? = null

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)

        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, CHANNEL_NAME)
            .setMethodCallHandler { call, result ->
                when (call.method) {
                    "getCapabilities" -> {
                        val hasMicPerm = ContextCompat.checkSelfPermission(
                            this,
                            Manifest.permission.RECORD_AUDIO
                        ) == PackageManager.PERMISSION_GRANTED
                        result.success(
                            mapOf(
                                "platform" to "Android ${Build.VERSION.RELEASE} (API ${Build.VERSION.SDK_INT})",
                                "deviceModel" to "${Build.MANUFACTURER} ${Build.MODEL}",
                                "hardwareAecAvailable" to AcousticEchoCanceler.isAvailable(),
                                "noiseSuppressorAvailable" to NoiseSuppressor.isAvailable(),
                                "micPermissionGranted" to hasMicPerm,
                                "isLiveRunning" to isLoopbackRunning.get()
                            )
                        )
                    }

                    "requestMicPermission" -> {
                        val granted = ContextCompat.checkSelfPermission(
                            this,
                            Manifest.permission.RECORD_AUDIO
                        ) == PackageManager.PERMISSION_GRANTED
                        if (!granted) {
                            ActivityCompat.requestPermissions(
                                this,
                                arrayOf(Manifest.permission.RECORD_AUDIO),
                                REQ_RECORD_AUDIO
                            )
                        }
                        result.success(granted)
                    }

                    "setAudioRoute" -> {
                        val route = call.argument<String>("route") ?: "speakerphone"
                        val audioManager = getSystemService(Context.AUDIO_SERVICE) as AudioManager
                        audioManager.mode = AudioManager.MODE_IN_COMMUNICATION
                        @Suppress("DEPRECATION")
                        audioManager.isSpeakerphoneOn = (route == "speakerphone")
                        result.success(true)
                    }

                    "startLiveLoopback" -> {
                        val enableAec = call.argument<Boolean>("enableAec") ?: true
                        val enableNs = call.argument<Boolean>("enableNs") ?: true
                        val speakerphone = call.argument<Boolean>("speakerphone") ?: true
                        startHardwareAecLoopback(enableAec, enableNs, speakerphone, result)
                    }

                    "stopLiveLoopback" -> {
                        stopHardwareAecLoopback()
                        result.success(true)
                    }

                    else -> result.notImplemented()
                }
            }
    }

    private fun startHardwareAecLoopback(
        enableAec: Boolean,
        enableNs: Boolean,
        speakerphone: Boolean,
        result: MethodChannel.Result
    ) {
        val granted = ContextCompat.checkSelfPermission(
            this,
            Manifest.permission.RECORD_AUDIO
        ) == PackageManager.PERMISSION_GRANTED

        if (!granted) {
            ActivityCompat.requestPermissions(
                this,
                arrayOf(Manifest.permission.RECORD_AUDIO),
                REQ_RECORD_AUDIO
            )
            result.error("PERMISSION_DENIED", "Chưa cấp quyền Micro (RECORD_AUDIO). Hãy cấp quyền và thử lại.", null)
            return
        }

        stopHardwareAecLoopback()

        try {
            val audioManager = getSystemService(Context.AUDIO_SERVICE) as AudioManager
            audioManager.mode = AudioManager.MODE_IN_COMMUNICATION
            @Suppress("DEPRECATION")
            audioManager.isSpeakerphoneOn = speakerphone

            val minRecBuf = AudioRecord.getMinBufferSize(
                SAMPLE_RATE,
                AudioFormat.CHANNEL_IN_MONO,
                AudioFormat.ENCODING_PCM_16BIT
            ).coerceAtLeast(1024)

            val minPlayBuf = AudioTrack.getMinBufferSize(
                SAMPLE_RATE,
                AudioFormat.CHANNEL_OUT_MONO,
                AudioFormat.ENCODING_PCM_16BIT
            ).coerceAtLeast(1024)

            val recorder = AudioRecord(
                MediaRecorder.AudioSource.VOICE_COMMUNICATION,
                SAMPLE_RATE,
                AudioFormat.CHANNEL_IN_MONO,
                AudioFormat.ENCODING_PCM_16BIT,
                minRecBuf * 2
            )

            val player = AudioTrack.Builder()
                .setAudioAttributes(
                    AudioAttributes.Builder()
                        .setUsage(AudioAttributes.USAGE_VOICE_COMMUNICATION)
                        .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
                        .build()
                )
                .setAudioFormat(
                    AudioFormat.Builder()
                        .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                        .setSampleRate(SAMPLE_RATE)
                        .setChannelMask(AudioFormat.CHANNEL_OUT_MONO)
                        .build()
                )
                .setBufferSizeInBytes(minPlayBuf * 2)
                .setTransferMode(AudioTrack.MODE_STREAM)
                .build()

            if (AcousticEchoCanceler.isAvailable()) {
                activeAec = AcousticEchoCanceler.create(recorder.audioSessionId)?.apply {
                    enabled = enableAec
                }
            }
            if (NoiseSuppressor.isAvailable()) {
                activeNs = NoiseSuppressor.create(recorder.audioSessionId)?.apply {
                    enabled = enableNs
                }
            }

            isLoopbackRunning.set(true)
            recorder.startRecording()
            player.play()

            loopbackThread = Thread {
                val frame = ShortArray(320) // 20 ms ở 16 kHz
                try {
                    while (isLoopbackRunning.get()) {
                        val read = recorder.read(frame, 0, frame.size)
                        if (read > 0) {
                            player.write(frame, 0, read)
                        }
                    }
                } finally {
                    try {
                        recorder.stop()
                        recorder.release()
                    } catch (_: Exception) {}
                    try {
                        player.stop()
                        player.release()
                    } catch (_: Exception) {}
                }
            }.apply {
                name = "AEC-Hardware-Loopback"
                start()
            }

            result.success(
                mapOf(
                    "running" to true,
                    "aecEnabled" to (activeAec?.enabled ?: false),
                    "nsEnabled" to (activeNs?.enabled ?: false)
                )
            )
        } catch (exc: Exception) {
            stopHardwareAecLoopback()
            result.error("AUDIO_INIT_ERROR", exc.localizedMessage ?: exc.toString(), null)
        }
    }

    private fun stopHardwareAecLoopback() {
        isLoopbackRunning.set(false)
        try {
            loopbackThread?.join(300)
        } catch (_: InterruptedException) {}
        loopbackThread = null
        activeAec?.release()
        activeAec = null
        activeNs?.release()
        activeNs = null
    }

    override fun onDestroy() {
        stopHardwareAecLoopback()
        super.onDestroy()
    }
}
