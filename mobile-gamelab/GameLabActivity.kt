package ai.zervx

import android.app.Activity
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Bundle
import android.view.Gravity
import android.view.ViewGroup
import android.widget.Button
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import java.io.File
import java.io.FileOutputStream

/**
 * ZERVX GameLab: local, read-only APK security review.
 * It does not modify games, bypass anti-cheat, or contact game servers.
 */
class GameLabActivity : Activity() {
    private lateinit var output: TextView
    private val purple = 0xFFB36BFF.toInt()
    private val screenBackground = 0xFF090711.toInt()
    private val panel = 0xFF171124.toInt()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        buildUi()
    }

    private fun buildUi() {
        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(22, 28, 22, 22)
            setBackgroundColor(screenBackground)
        }
        val title = TextView(this).apply {
            text = "ZERVX  /  GAMELAB"
            textSize = 25f
            setTextColor(purple)
            gravity = Gravity.CENTER_VERTICAL
        }
        val subtitle = TextView(this).apply {
            text = "ANDROID SECURITY WORKSPACE  •  LOCAL ANALYSIS"
            textSize = 11f
            setTextColor(0xFFB8ADC9.toInt())
            setPadding(0, 8, 0, 22)
        }
        val scan = Button(this).apply {
            text = "SELECT APK  •  RUN SECURITY REVIEW"
            setOnClickListener {
                val intent = Intent(Intent.ACTION_OPEN_DOCUMENT).apply {
                    addCategory(Intent.CATEGORY_OPENABLE)
                    type = "application/vnd.android.package-archive"
                }
                startActivityForResult(intent, REQUEST_APK)
            }
        }
        output = TextView(this).apply {
            text = "READY\n\nChoose an APK you own or are authorized to inspect. ZERVX will review its package metadata, requested permissions, exported components, and basic security flags.\n\nThis is static analysis; findings require manual validation."
            textSize = 14f
            setTextColor(0xFFE9E2F2.toInt())
            setPadding(18, 18, 18, 18)
            setBackgroundColor(panel)
        }
        val scroll = ScrollView(this).apply {
            addView(output, ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT
            ))
        }
        root.addView(title)
        root.addView(subtitle)
        root.addView(scan, LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT
        ).apply { bottomMargin = 18 })
        root.addView(scroll, LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f
        ))
        setContentView(root)
    }

    @Deprecated("Deprecated by Android, retained for compatibility with the project's current dependencies")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode != REQUEST_APK || resultCode != RESULT_OK) return
        val uri = data?.data ?: return
        output.text = "ANALYZING APK…"
        Thread {
            val report = runCatching { analyze(uri) }.getOrElse {
                "SCAN FAILED\n\n${it.javaClass.simpleName}: ${it.message ?: "Unknown error"}"
            }
            runOnUiThread { output.text = report }
        }.start()
    }

    private fun analyze(uri: Uri): String {
        val apk = File(cacheDir, "gamelab-inspect.apk")
        contentResolver.openInputStream(uri).use { input ->
            requireNotNull(input) { "Cannot open selected APK" }
            FileOutputStream(apk).use { output -> input.copyTo(output) }
        }
        try {
            @Suppress("DEPRECATION")
            val info = packageManager.getPackageArchiveInfo(
                apk.absolutePath,
                PackageManager.GET_PERMISSIONS or PackageManager.GET_ACTIVITIES or
                    PackageManager.GET_SERVICES or PackageManager.GET_RECEIVERS or
                    PackageManager.GET_PROVIDERS
            ) ?: error("Android could not read this APK")
            val app = info.applicationInfo
            val permissions = info.requestedPermissions?.toList().orEmpty().sorted()
            val findings = mutableListOf<String>()
            val sensitive = permissions.filter { permission ->
                permission in setOf(
                    "android.permission.READ_SMS", "android.permission.SEND_SMS",
                    "android.permission.RECEIVE_SMS", "android.permission.READ_CONTACTS",
                    "android.permission.RECORD_AUDIO", "android.permission.CAMERA",
                    "android.permission.READ_CALL_LOG", "android.permission.WRITE_CALL_LOG",
                    "android.permission.ACCESS_FINE_LOCATION",
                    "android.permission.ACCESS_BACKGROUND_LOCATION",
                    "android.permission.SYSTEM_ALERT_WINDOW",
                    "android.permission.REQUEST_INSTALL_PACKAGES"
                )
            }
            if (sensitive.isNotEmpty()) findings += "REVIEW: Sensitive permissions requested: ${sensitive.size}"
            if (app != null && (app.flags and android.content.pm.ApplicationInfo.FLAG_DEBUGGABLE) != 0)
                findings += "REVIEW: APK is marked debuggable"
            if (app != null && (app.flags and android.content.pm.ApplicationInfo.FLAG_ALLOW_BACKUP) != 0)
                findings += "INFO: Android backup is enabled"
            val exported = buildList {
                info.activities?.filter { it.exported }?.forEach { add("Activity: ${it.name}") }
                info.services?.filter { it.exported }?.forEach { add("Service: ${it.name}") }
                info.receivers?.filter { it.exported }?.forEach { add("Receiver: ${it.name}") }
                info.providers?.filter { it.exported }?.forEach { add("Provider: ${it.name}") }
            }
            if (exported.isNotEmpty()) findings += "REVIEW: Exported components: ${exported.size} (check access controls)"
            val builder = StringBuilder()
            builder.append("APK SECURITY REVIEW\n")
            builder.append("===================\n")
            builder.append("Package: ${info.packageName}\n")
            builder.append("Version: ${info.versionName ?: "unknown"} (${info.longVersionCode})\n")
            builder.append("Min SDK: ${app?.minSdkVersion ?: "unknown"}  •  Target SDK: ${app?.targetSdkVersion ?: "unknown"}\n\n")
            builder.append("SUMMARY\n")
            if (findings.isEmpty()) builder.append("No basic review flags detected. This does not prove the APK is secure.\n")
            findings.forEach { builder.append("• $it\n") }
            builder.append("\nREQUESTED PERMISSIONS (${permissions.size})\n")
            permissions.forEach { builder.append("• $it\n") }
            builder.append("\nEXPORTED COMPONENTS (${exported.size})\n")
            exported.forEach { builder.append("• $it\n") }
            builder.append("\nLIMITATIONS\n")
            builder.append("Static metadata review only. It does not inspect server-side logic, prove exploitability, or alter the game. Validate findings only on software and systems you are authorized to test.")
            return builder.toString()
        } finally {
            apk.delete()
        }
    }

    companion object { private const val REQUEST_APK = 7401 }
}
