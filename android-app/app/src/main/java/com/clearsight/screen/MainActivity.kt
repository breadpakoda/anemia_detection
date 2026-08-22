package com.clearsight.screen

import android.Manifest
import android.app.Activity
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Color
import android.net.Uri
import android.os.Bundle
import android.provider.MediaStore
import android.widget.Toast
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat
import androidx.core.content.FileProvider
import com.clearsight.screen.databinding.ActivityMainBinding
import org.tensorflow.lite.Interpreter
import java.io.File
import java.io.FileInputStream
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.nio.channels.FileChannel
import kotlin.math.max
import kotlin.math.min

class MainActivity : AppCompatActivity() {
    private lateinit var binding: ActivityMainBinding
    private lateinit var interpreter: Interpreter
    private var cameraFile: File? = null

    private val cameraPermission = registerForActivityResult(ActivityResultContracts.RequestPermission()) { allowed ->
        if (allowed) openCamera() else showMessage("Camera permission is required to take a picture.")
    }
    private val cameraResult = registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { result ->
        if (result.resultCode == Activity.RESULT_OK) cameraFile?.let { analyze(BitmapFactory.decodeFile(it.path)) }
    }
    private val uploadResult = registerForActivityResult(ActivityResultContracts.GetContent()) { uri ->
        uri?.let { analyze(MediaStore.Images.Media.getBitmap(contentResolver, it)) }
    }

    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        binding = ActivityMainBinding.inflate(layoutInflater)
        setContentView(binding.root)
        interpreter = Interpreter(loadModel())
        binding.cameraButton.setOnClickListener {
            if (ContextCompat.checkSelfPermission(this, Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED) openCamera()
            else cameraPermission.launch(Manifest.permission.CAMERA)
        }
        binding.uploadButton.setOnClickListener { uploadResult.launch("image/*") }
    }

    private fun openCamera() {
        cameraFile = File.createTempFile("eye_", ".jpg", cacheDir)
        val uri = FileProvider.getUriForFile(this, "$packageName.files", cameraFile!!)
        cameraResult.launch(Intent(MediaStore.ACTION_IMAGE_CAPTURE).apply {
            putExtra(MediaStore.EXTRA_OUTPUT, uri)
            addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION or Intent.FLAG_GRANT_READ_URI_PERMISSION)
        })
    }

    private fun analyze(source: Bitmap) {
        binding.preview.setImageBitmap(source)
        binding.result.text = "Analyzing..."
        Thread {
            val crop = extractConjunctiva(source)
            val probability = predict(crop)
            runOnUiThread {
                binding.preview.setImageBitmap(crop)
                binding.result.text = if (probability < 0.65f) {
                    "Anemia signal detected (${(probability * 100).toInt()}%). Discuss a blood test with a clinician."
                } else {
                    "No strong anemia signal found (${(probability * 100).toInt()}%). This cannot rule out anemia."
                }
            }
        }.start()
    }

    private fun extractConjunctiva(source: Bitmap): Bitmap {
        val width = source.width
        val height = source.height
        val left = (width * 0.08f).toInt()
        val top = (height * 0.15f).toInt()
        val right = (width * 0.92f).toInt()
        val bottom = (height * 0.95f).toInt()
        val roi = Bitmap.createBitmap(source, left, top, right - left, bottom - top)
        val pixels = IntArray(roi.width * roi.height)
        roi.getPixels(pixels, 0, roi.width, 0, 0, roi.width, roi.height)
        val scores = FloatArray(pixels.size)
        val hsv = FloatArray(3)
        for (i in pixels.indices) {
            Color.colorToHSV(pixels[i], hsv)
            val red = Color.red(pixels[i]).toFloat()
            val green = Color.green(pixels[i]).toFloat()
            val blue = Color.blue(pixels[i]).toFloat()
            val hueMatch = hsv[1] >= 0.08f && hsv[2] >= 0.14f && (hsv[0] <= 35f || hsv[0] >= 140f)
            scores[i] = if (hueMatch) red - (green + blue) / 2f else -1000f
        }
        val lowerScores = scores.slice((roi.height * 0.35f).toInt() * roi.width until scores.size).sorted()
        val threshold = max(1f, lowerScores[(lowerScores.size * 0.72f).toInt().coerceAtMost(lowerScores.lastIndex)])
        var minX = roi.width
        var minY = roi.height
        var maxX = 0
        var maxY = 0
        for (y in roi.height / 3 until roi.height) for (x in 0 until roi.width) {
            if (scores[y * roi.width + x] >= threshold) {
                minX = min(minX, x); minY = min(minY, y); maxX = max(maxX, x); maxY = max(maxY, y)
            }
        }
        if (minX >= maxX || minY >= maxY) return Bitmap.createBitmap(roi, 0, roi.height / 2, roi.width, roi.height / 2)
        val padX = max(8, ((maxX - minX) * 0.35f).toInt())
        val padY = max(8, ((maxY - minY) * 0.35f).toInt())
        return Bitmap.createBitmap(roi, max(0, minX - padX), max(0, minY - padY), min(roi.width - max(0, minX - padX), maxX - minX + padX * 2), min(roi.height - max(0, minY - padY), maxY - minY + padY * 2))
    }

    private fun predict(bitmap: Bitmap): Float {
        val resized = Bitmap.createScaledBitmap(bitmap, 224, 224, true)
        val input = ByteBuffer.allocateDirect(224 * 224 * 3 * 4).order(ByteOrder.nativeOrder())
        for (y in 0 until 224) for (x in 0 until 224) {
            val pixel = resized.getPixel(x, y)
            input.putFloat(Color.red(pixel).toFloat()); input.putFloat(Color.green(pixel).toFloat()); input.putFloat(Color.blue(pixel).toFloat())
        }
        input.rewind()
        val output = Array(1) { FloatArray(1) }
        interpreter.run(input, output)
        return output[0][0].coerceIn(0f, 1f)
    }

    private fun loadModel(): ByteBuffer {
        val descriptor = assets.openFd("best_resnet50_finetuned_float16.tflite")
        return FileInputStream(descriptor.fileDescriptor).channel.map(FileChannel.MapMode.READ_ONLY, descriptor.startOffset, descriptor.declaredLength)
    }

    private fun showMessage(message: String) { Toast.makeText(this, message, Toast.LENGTH_LONG).show() }
    override fun onDestroy() { interpreter.close(); super.onDestroy() }
}
