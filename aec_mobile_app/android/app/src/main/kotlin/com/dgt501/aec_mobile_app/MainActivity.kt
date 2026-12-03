package com.dgt501.aec_mobile_app

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.ImageFormat
import android.graphics.Matrix
import android.graphics.Rect
import android.graphics.YuvImage
import android.hardware.camera2.CameraCaptureSession
import android.hardware.camera2.CameraCharacteristics
import android.hardware.camera2.CameraDevice
import android.hardware.camera2.CameraManager
import android.media.AudioAttributes
import android.media.AudioFormat
import android.media.AudioManager
import android.media.AudioRecord
import android.media.AudioTrack
import android.media.Image
import android.media.ImageReader
import android.media.MediaRecorder
import android.media.audiofx.AcousticEchoCanceler
import android.media.audiofx.NoiseSuppressor
import android.os.Build
import android.os.Handler
import android.os.HandlerThread
import android.os.Looper
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.EventChannel
import io.flutter.plugin.common.MethodChannel
import java.io.ByteArrayOutputStream
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.util.concurrent.ArrayBlockingQueue
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicBoolean

/**
 * Cầu nối Native Android cho ứng dụng AEC Mobile Studio (DGT501).
 *
 * Hỗ trợ:
 * 1. Hardware AEC (AcousticEchoCanceler) & NoiseSuppressor trên chip thiết bị.
 * 2. Live Loopback 16 kHz để kiểm chứng trực tiếp trên máy.
 * 3. Full-Duplex LAN Call Audio (16 kHz Mono PCM 16-bit) + chuyển đổi Bật/Tắt AEC nóng.
 * 4. Native Camera2 Capture (320x240 JPEG ~9 fps) cho Video Call qua mạng LAN.
 */
class MainActivity : FlutterActivity() {
    companion object {
        private const val CHANNEL_NAME = "dgt501.aec/audio"
        private const val AUDIO_STREAM_CHANNEL = "dgt501.aec/audio_stream"
        private const val VIDEO_STREAM_CHANNEL = "dgt501.aec/video_stream"
        private const val REQ_RECORD_AUDIO = 5011
        private const val REQ_CAMERA = 5012
        private const val SAMPLE_RATE = 16000
        private const val LAN_FRAME_SAMPLES = 320 // 20 ms @ 16 kHz
        private const val VIDEO_MIN_INTERVAL_MS = 110L // ~9 fps
    }

    private val mainHandler = Handler(Looper.getMainLooper())

    // --- EventChannel Sinks ---
    @Volatile
    private var audioStreamSink: EventChannel.EventSink? = null

    @Volatile
    private var videoStreamSink: EventChannel.EventSink? = null

    // --- Live Probe & Clip Playback (Tab 1) ---
    private val isProbeRecording = AtomicBoolean(false)
    private var probeRecThread: Thread? = null
    private var probePlayThread: Thread? = null
    private val probeCapturedStream = ByteArrayOutputStream()
    private val probeLock = Any()
    private val isClipPlaying = AtomicBoolean(false)
    private var clipThread: Thread? = null

    // --- Live Loopback (Tab 2) ---
    private val isLoopbackRunning = AtomicBoolean(false)
    private var loopbackThread: Thread? = null
    private var activeAec: AcousticEchoCanceler? = null
    private var activeNs: NoiseSuppressor? = null

    // --- LAN Call Full-Duplex Audio (Tab 3) ---
    private val isLanAudioRunning = AtomicBoolean(false)
    private var lanRecThread: Thread? = null
    private var lanPlayThread: Thread? = null
    private var lanAec: AcousticEchoCanceler? = null
    private var lanNs: NoiseSuppressor? = null
    private val remoteAudioQueue = ArrayBlockingQueue<ByteArray>(16)

    // --- LAN Call Camera2 Video (Tab 3) ---
    private val isCameraRunning = AtomicBoolean(false)
    private var cameraThread: HandlerThread? = null
    private var cameraHandler: Handler? = null
    private var cameraDevice: CameraDevice? = null
    private var cameraSession: CameraCaptureSession? = null
    private var imageReader: ImageReader? = null
    private var cameraSensorOrientation = 270
    private var isFrontCamera = true
    private var lastVideoFrameMs = 0L

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        val messenger = flutterEngine.dartExecutor.binaryMessenger

        EventChannel(messenger, AUDIO_STREAM_CHANNEL).setStreamHandler(
            object : EventChannel.StreamHandler {
                override fun onListen(arguments: Any?, events: EventChannel.EventSink?) {
                    audioStreamSink = events
                }

                override fun onCancel(arguments: Any?) {
                    audioStreamSink = null
                }
            }
        )

        EventChannel(messenger, VIDEO_STREAM_CHANNEL).setStreamHandler(
            object : EventChannel.StreamHandler {
                override fun onListen(arguments: Any?, events: EventChannel.EventSink?) {
                    videoStreamSink = events
                }

                override fun onCancel(arguments: Any?) {
                    videoStreamSink = null
                }
            }
        )

        MethodChannel(messenger, CHANNEL_NAME)
            .setMethodCallHandler { call, result ->
                when (call.method) {
                    "getCapabilities" -> {
                        val hasMicPerm = ContextCompat.checkSelfPermission(
                            this,
                            Manifest.permission.RECORD_AUDIO
                        ) == PackageManager.PERMISSION_GRANTED
                        val hasCamPerm = ContextCompat.checkSelfPermission(
                            this,
                            Manifest.permission.CAMERA
                        ) == PackageManager.PERMISSION_GRANTED
                        result.success(
                            mapOf(
                                "platform" to "Android ${Build.VERSION.RELEASE} (API ${Build.VERSION.SDK_INT})",
                                "deviceModel" to "${Build.MANUFACTURER} ${Build.MODEL}",
                                "hardwareAecAvailable" to AcousticEchoCanceler.isAvailable(),
                                "noiseSuppressorAvailable" to NoiseSuppressor.isAvailable(),
                                "micPermissionGranted" to hasMicPerm,
                                "cameraPermissionGranted" to hasCamPerm,
                                "isLiveRunning" to (isLoopbackRunning.get() || isLanAudioRunning.get())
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

                    "requestCameraPermission" -> {
                        val granted = ContextCompat.checkSelfPermission(
                            this,
                            Manifest.permission.CAMERA
                        ) == PackageManager.PERMISSION_GRANTED
                        if (!granted) {
                            ActivityCompat.requestPermissions(
                                this,
                                arrayOf(Manifest.permission.CAMERA),
                                REQ_CAMERA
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

                    "startLiveProbeRecording" -> {
                        val probePcm = call.argument<ByteArray>("probePcm")
                        val speakerphone = call.argument<Boolean>("speakerphone") ?: true
                        if (probePcm == null || probePcm.isEmpty()) {
                            result.error("INVALID_ARGS", "Thiếu dữ liệu probePcm.", null)
                        } else {
                            stopClipPlayback()
                            stopHardwareAecLoopback()
                            stopLanAudio()
                            startLiveProbeRecording(probePcm, speakerphone, result)
                        }
                    }

                    "stopLiveProbeRecording" -> {
                        val bytes = stopLiveProbeRecordingInternal()
                        result.success(bytes)
                    }

                    "playPcmClip" -> {
                        val pcm = call.argument<ByteArray>("pcm")
                        val speakerphone = call.argument<Boolean>("speakerphone") ?: true
                        if (pcm == null || pcm.isEmpty()) {
                            result.success(true)
                        } else {
                            playPcmClipAudio(pcm, speakerphone, result)
                        }
                    }

                    "stopPcmClip" -> {
                        stopClipPlayback()
                        result.success(true)
                    }

                    "startLiveLoopback" -> {
                        val enableAec = call.argument<Boolean>("enableAec") ?: true
                        val enableNs = call.argument<Boolean>("enableNs") ?: true
                        val speakerphone = call.argument<Boolean>("speakerphone") ?: true
                        stopLanAudio()
                        startHardwareAecLoopback(enableAec, enableNs, speakerphone, result)
                    }

                    "stopLiveLoopback" -> {
                        stopHardwareAecLoopback()
                        result.success(true)
                    }

                    "startLanAudio" -> {
                        val enableAec = call.argument<Boolean>("enableAec") ?: true
                        val enableNs = call.argument<Boolean>("enableNs") ?: true
                        val speakerphone = call.argument<Boolean>("speakerphone") ?: true
                        stopHardwareAecLoopback()
                        startLanAudioEngine(enableAec, enableNs, speakerphone, result)
                    }

                    "setLanAec" -> {
                        val enableAec = call.argument<Boolean>("enableAec") ?: true
                        val enableNs = call.argument<Boolean>("enableNs") ?: true
                        val speakerphone = call.argument<Boolean>("speakerphone") ?: true
                        if (isLanAudioRunning.get()) {
                            startLanAudioEngine(enableAec, enableNs, speakerphone, result)
                        } else {
                            result.success(
                                mapOf(
                                    "running" to false,
                                    "aecEnabled" to enableAec,
                                    "nsEnabled" to enableNs
                                )
                            )
                        }
                    }

                    "writeRemoteAudio" -> {
                        val pcm = call.argument<ByteArray>("pcm")
                        if (pcm != null && pcm.isNotEmpty() && isLanAudioRunning.get()) {
                            if (!remoteAudioQueue.offer(pcm)) {
                                remoteAudioQueue.poll()
                                remoteAudioQueue.offer(pcm)
                            }
                        }
                        result.success(true)
                    }

                    "stopLanAudio" -> {
                        stopLanAudio()
                        result.success(true)
                    }

                    "startLanCamera" -> {
                        val frontCamera = call.argument<Boolean>("frontCamera") ?: true
                        startLanCameraCapture(frontCamera, result)
                    }

                    "stopLanCamera" -> {
                        stopLanCamera()
                        result.success(true)
                    }

                    else -> result.notImplemented()
                }
            }
    }

    // =========================================================================
    // 1. LIVE LOOPBACK (TAB 2)
    // =========================================================================

    private fun startHardwareAecLoopback(
        enableAec: Boolean,
        enableNs: Boolean,
        speakerphone: Boolean,
        result: MethodChannel.Result
    ) {
        if (!ensureMicPermission(result)) return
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

            val player = buildAudioTrack(minPlayBuf * 2, voiceUsage = true)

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
                val frame = ShortArray(LAN_FRAME_SAMPLES)
                try {
                    while (isLoopbackRunning.get()) {
                        val read = recorder.read(frame, 0, frame.size)
                        if (read > 0) {
                            player.write(frame, 0, read)
                            val sink = audioStreamSink
                            if (sink != null) {
                                val bytes = ByteArray(read * 2)
                                ByteBuffer.wrap(bytes)
                                    .order(ByteOrder.LITTLE_ENDIAN)
                                    .asShortBuffer()
                                    .put(frame, 0, read)
                                mainHandler.post {
                                    audioStreamSink?.success(bytes)
                                }
                            }
                        }
                    }
                } finally {
                    safeReleaseAudio(recorder, player)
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

    // =========================================================================
    // 2. FULL-DUPLEX LAN CALL AUDIO (TAB 3)
    // =========================================================================

    private fun startLanAudioEngine(
        enableAec: Boolean,
        enableNs: Boolean,
        speakerphone: Boolean,
        result: MethodChannel.Result
    ) {
        if (!ensureMicPermission(result)) return
        stopLanAudio()

        try {
            val audioManager = getSystemService(Context.AUDIO_SERVICE) as AudioManager
            // Khi bật AEC dùng MODE_IN_COMMUNICATION + VOICE_COMMUNICATION để kích hoạt Hardware AEC.
            // Khi tắt AEC dùng AudioSource.MIC + USAGE_MEDIA để tắt triệt để HAL AEC ẩn -> nghe rõ tiếng vọng đối chiếu!
            audioManager.mode = if (enableAec) {
                AudioManager.MODE_IN_COMMUNICATION
            } else {
                AudioManager.MODE_NORMAL
            }
            @Suppress("DEPRECATION")
            audioManager.isSpeakerphoneOn = speakerphone

            val minRecBuf = AudioRecord.getMinBufferSize(
                SAMPLE_RATE,
                AudioFormat.CHANNEL_IN_MONO,
                AudioFormat.ENCODING_PCM_16BIT
            ).coerceAtLeast(1280)

            val minPlayBuf = AudioTrack.getMinBufferSize(
                SAMPLE_RATE,
                AudioFormat.CHANNEL_OUT_MONO,
                AudioFormat.ENCODING_PCM_16BIT
            ).coerceAtLeast(1280)

            val audioSource = if (enableAec) {
                MediaRecorder.AudioSource.VOICE_COMMUNICATION
            } else {
                MediaRecorder.AudioSource.MIC
            }

            val recorder = AudioRecord(
                audioSource,
                SAMPLE_RATE,
                AudioFormat.CHANNEL_IN_MONO,
                AudioFormat.ENCODING_PCM_16BIT,
                minRecBuf * 2
            )

            val player = buildAudioTrack(minPlayBuf * 2, voiceUsage = enableAec)

            if (AcousticEchoCanceler.isAvailable()) {
                lanAec = AcousticEchoCanceler.create(recorder.audioSessionId)?.apply {
                    enabled = enableAec
                }
            }
            if (NoiseSuppressor.isAvailable()) {
                lanNs = NoiseSuppressor.create(recorder.audioSessionId)?.apply {
                    enabled = enableAec && enableNs
                }
            }

            remoteAudioQueue.clear()
            isLanAudioRunning.set(true)
            recorder.startRecording()
            player.play()

            lanRecThread = Thread {
                val frame = ShortArray(LAN_FRAME_SAMPLES)
                try {
                    while (isLanAudioRunning.get()) {
                        val read = recorder.read(frame, 0, frame.size)
                        if (read > 0) {
                            val bytes = ByteArray(read * 2)
                            ByteBuffer.wrap(bytes)
                                .order(ByteOrder.LITTLE_ENDIAN)
                                .asShortBuffer()
                                .put(frame, 0, read)
                            val sink = audioStreamSink
                            if (sink != null) {
                                mainHandler.post {
                                    audioStreamSink?.success(bytes)
                                }
                            }
                        }
                    }
                } finally {
                    try {
                        recorder.stop()
                        recorder.release()
                    } catch (_: Exception) {}
                }
            }.apply {
                name = "LAN-Audio-Record"
                start()
            }

            lanPlayThread = Thread {
                try {
                    while (isLanAudioRunning.get()) {
                        val chunk = remoteAudioQueue.poll(50, TimeUnit.MILLISECONDS) ?: continue
                        player.write(chunk, 0, chunk.size)
                    }
                } catch (_: InterruptedException) {
                    // Dừng luồng phát
                } finally {
                    try {
                        player.stop()
                        player.release()
                    } catch (_: Exception) {}
                }
            }.apply {
                name = "LAN-Audio-Play"
                start()
            }

            result.success(
                mapOf(
                    "running" to true,
                    "aecEnabled" to (lanAec?.enabled ?: false),
                    "nsEnabled" to (lanNs?.enabled ?: false)
                )
            )
        } catch (exc: Exception) {
            stopLanAudio()
            result.error("LAN_AUDIO_ERROR", exc.localizedMessage ?: exc.toString(), null)
        }
    }

    private fun stopLanAudio() {
        isLanAudioRunning.set(false)
        remoteAudioQueue.clear()
        try {
            lanRecThread?.join(350)
        } catch (_: InterruptedException) {}
        try {
            lanPlayThread?.join(350)
        } catch (_: InterruptedException) {}
        lanRecThread = null
        lanPlayThread = null
        lanAec?.release()
        lanAec = null
        lanNs?.release()
        lanNs = null
    }

    private fun buildAudioTrack(bufferSizeBytes: Int, voiceUsage: Boolean): AudioTrack {
        val usage = if (voiceUsage) {
            AudioAttributes.USAGE_VOICE_COMMUNICATION
        } else {
            AudioAttributes.USAGE_MEDIA
        }
        return AudioTrack.Builder()
            .setAudioAttributes(
                AudioAttributes.Builder()
                    .setUsage(usage)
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
            .setBufferSizeInBytes(bufferSizeBytes)
            .setTransferMode(AudioTrack.MODE_STREAM)
            .build()
    }

    // =========================================================================
    // 3. NATIVE CAMERA2 JPEG CAPTURE CHO VIDEO CALL LAN (TAB 3)
    // =========================================================================

    private fun startLanCameraCapture(
        frontCamera: Boolean,
        result: MethodChannel.Result
    ) {
        val granted = ContextCompat.checkSelfPermission(
            this,
            Manifest.permission.CAMERA
        ) == PackageManager.PERMISSION_GRANTED
        if (!granted) {
            ActivityCompat.requestPermissions(
                this,
                arrayOf(Manifest.permission.CAMERA),
                REQ_CAMERA
            )
            result.error("CAMERA_PERMISSION_DENIED", "Chưa cấp quyền Camera (CAMERA).", null)
            return
        }

        stopLanCamera()

        try {
            val manager = getSystemService(Context.CAMERA_SERVICE) as CameraManager
            val cameraId = selectCameraId(manager, preferFront = frontCamera)
            if (cameraId == null) {
                result.error("NO_CAMERA", "Thiết bị không có Camera khả dụng.", null)
                return
            }

            val chars = manager.getCameraCharacteristics(cameraId)
            cameraSensorOrientation = chars.get(CameraCharacteristics.SENSOR_ORIENTATION) ?: 270
            isFrontCamera =
                (chars.get(CameraCharacteristics.LENS_FACING) == CameraCharacteristics.LENS_FACING_FRONT)

            val thread = HandlerThread("LAN-Camera2").apply { start() }
            val handler = Handler(thread.looper)
            cameraThread = thread
            cameraHandler = handler

            val reader = ImageReader.newInstance(320, 240, ImageFormat.YUV_420_888, 2)
            reader.setOnImageAvailableListener({ r ->
                val image = r.acquireLatestImage() ?: return@setOnImageAvailableListener
                try {
                    val now = System.currentTimeMillis()
                    if (isCameraRunning.get() && now - lastVideoFrameMs >= VIDEO_MIN_INTERVAL_MS) {
                        lastVideoFrameMs = now
                        val jpeg = convertYuvImageToJpeg(image, cameraSensorOrientation, isFrontCamera)
                        if (jpeg != null && videoStreamSink != null) {
                            mainHandler.post {
                                videoStreamSink?.success(jpeg)
                            }
                        }
                    }
                } finally {
                    image.close()
                }
            }, handler)
            imageReader = reader
            isCameraRunning.set(true)

            manager.openCamera(
                cameraId,
                object : CameraDevice.StateCallback() {
                    override fun onOpened(camera: CameraDevice) {
                        if (!isCameraRunning.get()) {
                            camera.close()
                            return
                        }
                        cameraDevice = camera
                        val surface = reader.surface
                        try {
                            val reqBuilder =
                                camera.createCaptureRequest(CameraDevice.TEMPLATE_PREVIEW).apply {
                                    addTarget(surface)
                                }
                            @Suppress("DEPRECATION")
                            camera.createCaptureSession(
                                listOf(surface),
                                object : CameraCaptureSession.StateCallback() {
                                    override fun onConfigured(session: CameraCaptureSession) {
                                        if (!isCameraRunning.get()) {
                                            session.close()
                                            return
                                        }
                                        cameraSession = session
                                        try {
                                            session.setRepeatingRequest(reqBuilder.build(), null, handler)
                                        } catch (_: Exception) {}
                                    }

                                    override fun onConfigureFailed(session: CameraCaptureSession) {
                                        stopLanCamera()
                                    }
                                },
                                handler
                            )
                        } catch (_: Exception) {
                            stopLanCamera()
                        }
                    }

                    override fun onDisconnected(camera: CameraDevice) {
                        camera.close()
                        stopLanCamera()
                    }

                    override fun onError(camera: CameraDevice, error: Int) {
                        camera.close()
                        stopLanCamera()
                    }
                },
                handler
            )
            result.success(true)
        } catch (exc: Exception) {
            stopLanCamera()
            result.error("CAMERA_INIT_ERROR", exc.localizedMessage ?: exc.toString(), null)
        }
    }

    private fun selectCameraId(manager: CameraManager, preferFront: Boolean = true): String? {
        val targetFacing = if (preferFront) {
            CameraCharacteristics.LENS_FACING_FRONT
        } else {
            CameraCharacteristics.LENS_FACING_BACK
        }
        val ids = manager.cameraIdList
        for (id in ids) {
            val facing = manager.getCameraCharacteristics(id)
                .get(CameraCharacteristics.LENS_FACING)
            if (facing == targetFacing) {
                return id
            }
        }
        return ids.firstOrNull()
    }

    private fun convertYuvImageToJpeg(
        image: Image,
        sensorOrientation: Int,
        mirrorHorizontal: Boolean
    ): ByteArray? {
        val width = image.width
        val height = image.height
        val nv21 = yuv420888ToNv21(image)
        val yuv = YuvImage(nv21, ImageFormat.NV21, width, height, null)
        val rawOut = ByteArrayOutputStream()
        if (!yuv.compressToJpeg(Rect(0, 0, width, height), 60, rawOut)) {
            return null
        }
        val rawBytes = rawOut.toByteArray()
        if (sensorOrientation == 0 && !mirrorHorizontal) {
            return rawBytes
        }
        val srcBitmap = BitmapFactory.decodeByteArray(rawBytes, 0, rawBytes.size) ?: return rawBytes
        val matrix = Matrix().apply {
            postRotate(sensorOrientation.toFloat())
            if (mirrorHorizontal) {
                postScale(-1f, 1f)
            }
        }
        val rotated = Bitmap.createBitmap(
            srcBitmap, 0, 0, srcBitmap.width, srcBitmap.height, matrix, true
        )
        srcBitmap.recycle()
        val finalOut = ByteArrayOutputStream()
        rotated.compress(Bitmap.CompressFormat.JPEG, 50, finalOut)
        rotated.recycle()
        return finalOut.toByteArray()
    }

    private fun yuv420888ToNv21(image: Image): ByteArray {
        val width = image.width
        val height = image.height
        val ySize = width * height
        val uvSize = width * height / 4
        val nv21 = ByteArray(ySize + uvSize * 2)

        val yPlane = image.planes[0]
        val uPlane = image.planes[1]
        val vPlane = image.planes[2]

        val yBuf = yPlane.buffer
        val yRowStride = yPlane.rowStride
        var dstPos = 0
        for (row in 0 until height) {
            yBuf.position(row * yRowStride)
            yBuf.get(nv21, dstPos, width)
            dstPos += width
        }

        val vBuf = vPlane.buffer
        val uBuf = uPlane.buffer
        val vRowStride = vPlane.rowStride
        val uRowStride = uPlane.rowStride
        val vPixelStride = vPlane.pixelStride
        val uPixelStride = uPlane.pixelStride

        val halfHeight = height / 2
        val halfWidth = width / 2
        for (row in 0 until halfHeight) {
            for (col in 0 until halfWidth) {
                val vIdx = row * vRowStride + col * vPixelStride
                val uIdx = row * uRowStride + col * uPixelStride
                nv21[dstPos++] = vBuf.get(vIdx)
                nv21[dstPos++] = uBuf.get(uIdx)
            }
        }
        return nv21
    }

    private fun stopLanCamera() {
        isCameraRunning.set(false)
        try {
            cameraSession?.close()
        } catch (_: Exception) {}
        cameraSession = null
        try {
            cameraDevice?.close()
        } catch (_: Exception) {}
        cameraDevice = null
        try {
            imageReader?.close()
        } catch (_: Exception) {}
        imageReader = null
        cameraThread?.quitSafely()
        cameraThread = null
        cameraHandler = null
    }

    private fun ensureMicPermission(result: MethodChannel.Result): Boolean {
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
            result.error(
                "PERMISSION_DENIED",
                "Chưa cấp quyền Micro (RECORD_AUDIO). Hãy cấp quyền và thử lại.",
                null
            )
            return false
        }
        return true
    }

    private fun safeReleaseAudio(recorder: AudioRecord, player: AudioTrack) {
        try {
            recorder.stop()
            recorder.release()
        } catch (_: Exception) {}
        try {
            player.stop()
            player.release()
        } catch (_: Exception) {}
    }

    // =========================================================================
    // 0. LIVE PROBE START/STOP RECORDING & CLIP PLAYBACK (TAB 1 DSP STUDIO)
    // =========================================================================

    private fun startLiveProbeRecording(
        probePcm: ByteArray,
        speakerphone: Boolean,
        result: MethodChannel.Result
    ) {
        if (!ensureMicPermission(result)) return
        stopLiveProbeRecordingInternal()

        try {
            val audioManager = getSystemService(Context.AUDIO_SERVICE) as AudioManager
            audioManager.mode = AudioManager.MODE_NORMAL
            @Suppress("DEPRECATION")
            audioManager.isSpeakerphoneOn = speakerphone

            val minRecBuf = AudioRecord.getMinBufferSize(
                SAMPLE_RATE,
                AudioFormat.CHANNEL_IN_MONO,
                AudioFormat.ENCODING_PCM_16BIT
            ).coerceAtLeast(1280)

            val minPlayBuf = AudioTrack.getMinBufferSize(
                SAMPLE_RATE,
                AudioFormat.CHANNEL_OUT_MONO,
                AudioFormat.ENCODING_PCM_16BIT
            ).coerceAtLeast(1280)

            val recorder = AudioRecord(
                MediaRecorder.AudioSource.MIC,
                SAMPLE_RATE,
                AudioFormat.CHANNEL_IN_MONO,
                AudioFormat.ENCODING_PCM_16BIT,
                minRecBuf * 2
            )
            val player = buildAudioTrack(minPlayBuf * 2, voiceUsage = false)

            synchronized(probeLock) {
                probeCapturedStream.reset()
            }
            isProbeRecording.set(true)
            recorder.startRecording()
            player.play()

            probePlayThread = Thread {
                try {
                    var offset = 0
                    val chunkSize = 1280
                    while (isProbeRecording.get()) {
                        val toWrite = minOf(chunkSize, probePcm.size - offset)
                        val written = player.write(probePcm, offset, toWrite)
                        if (written <= 0) break
                        offset += written
                        if (offset >= probePcm.size) {
                            offset = 0 // Lặp liên tục cho đến khi người dùng bấm Dừng
                        }
                    }
                } catch (_: Exception) {
                } finally {
                    try {
                        player.stop()
                        player.release()
                    } catch (_: Exception) {}
                }
            }.apply {
                name = "AEC-Probe-Play"
                start()
            }

            probeRecThread = Thread {
                val chunk = ByteArray(640)
                try {
                    while (isProbeRecording.get()) {
                        val read = recorder.read(chunk, 0, chunk.size)
                        if (read > 0) {
                            synchronized(probeLock) {
                                probeCapturedStream.write(chunk, 0, read)
                            }
                            val sink = audioStreamSink
                            if (sink != null) {
                                val copy = chunk.copyOf(read)
                                mainHandler.post { audioStreamSink?.success(copy) }
                            }
                        }
                    }
                } catch (_: Exception) {
                } finally {
                    try {
                        recorder.stop()
                        recorder.release()
                    } catch (_: Exception) {}
                }
            }.apply {
                name = "AEC-Probe-Record"
                start()
            }

            result.success(true)
        } catch (exc: Exception) {
            stopLiveProbeRecordingInternal()
            result.error("PROBE_CAPTURE_ERROR", exc.localizedMessage ?: exc.toString(), null)
        }
    }

    private fun stopLiveProbeRecordingInternal(): ByteArray {
        isProbeRecording.set(false)
        try {
            probeRecThread?.join(400)
        } catch (_: InterruptedException) {}
        try {
            probePlayThread?.join(400)
        } catch (_: InterruptedException) {}
        probeRecThread = null
        probePlayThread = null
        return synchronized(probeLock) {
            val bytes = probeCapturedStream.toByteArray()
            probeCapturedStream.reset()
            bytes
        }
    }

    private fun playPcmClipAudio(
        pcm: ByteArray,
        speakerphone: Boolean,
        result: MethodChannel.Result
    ) {
        stopClipPlayback()
        isClipPlaying.set(true)
        clipThread = Thread {
            var player: AudioTrack? = null
            try {
                val audioManager = getSystemService(Context.AUDIO_SERVICE) as AudioManager
                audioManager.mode = AudioManager.MODE_NORMAL
                @Suppress("DEPRECATION")
                audioManager.isSpeakerphoneOn = speakerphone

                val minPlayBuf = AudioTrack.getMinBufferSize(
                    SAMPLE_RATE,
                    AudioFormat.CHANNEL_OUT_MONO,
                    AudioFormat.ENCODING_PCM_16BIT
                ).coerceAtLeast(1280)
                player = buildAudioTrack(minPlayBuf * 2, voiceUsage = false)
                player.play()
                var offset = 0
                val chunkSize = 1280
                while (isClipPlaying.get() && offset < pcm.size) {
                    val toWrite = minOf(chunkSize, pcm.size - offset)
                    val written = player.write(pcm, offset, toWrite)
                    if (written <= 0) break
                    offset += written
                }
            } catch (_: Exception) {
            } finally {
                isClipPlaying.set(false)
                try {
                    player?.stop()
                    player?.release()
                } catch (_: Exception) {}
            }
        }.apply {
            name = "AEC-Clip-Play"
            start()
        }
        result.success(true)
    }

    private fun stopClipPlayback() {
        isClipPlaying.set(false)
        try {
            clipThread?.join(250)
        } catch (_: InterruptedException) {}
        clipThread = null
    }

    override fun onDestroy() {
        stopLiveProbeRecordingInternal()
        stopClipPlayback()
        stopHardwareAecLoopback()
        stopLanAudio()
        stopLanCamera()
        super.onDestroy()
    }
}
