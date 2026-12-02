package pl.grafikomat.app

import android.Manifest
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.ActivityNotFoundException
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import androidx.core.app.ActivityCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import androidx.core.os.BundleCompat
import com.google.android.gms.auth.api.phone.SmsRetriever
import com.google.android.gms.common.api.CommonStatusCodes
import com.google.android.gms.common.api.Status
import com.google.firebase.FirebaseApp
import com.google.firebase.messaging.FirebaseMessaging
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodCall
import io.flutter.plugin.common.MethodChannel
import java.lang.ref.WeakReference

/**
 * The app's own native side on Android (lib/native/phone.dart), like the Capacitor app's GrafikomatPlugin:
 *
 * - push notifications through Firebase Cloud Messaging: permission (Android 13+), the token, the channel
 *   "Grafik i zmiany", and the tap on a notification, kept until the app listens (the tap that started it);
 * - the login code from an SMS (SMS User Consent API): Android shows the next SMS with a code (from a sender who is
 *   not in the contacts, within 5 minutes) and asks whether Grafikomat may read that one message. The app never gets
 *   the permission to read SMS messages, only this one message after the person taps "Zezwól".
 */
class MainActivity : FlutterActivity() {
    private var channel: MethodChannel? = null

    /** The app listens: taps go to it at once. Until then (the tap that started the app) they wait here. */
    private var listening = false
    private val waitingTaps = mutableListOf<Map<String, Any?>>()
    private var permissionResult: MethodChannel.Result? = null
    private var smsResult: MethodChannel.Result? = null
    private var smsReceiverRegistered = false

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        channel = MethodChannel(flutterEngine.dartExecutor.binaryMessenger, CHANNEL).also {
            it.setMethodCallHandler(::onCall)
        }
        listening = false
        active = WeakReference(this)
    }

    override fun cleanUpFlutterEngine(flutterEngine: FlutterEngine) {
        channel?.setMethodCallHandler(null)
        channel = null
        listening = false
        if (active.get() === this) active = WeakReference(null)
        super.cleanUpFlutterEngine(flutterEngine)
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // A tap that started the app; not again when the activity is only made anew from the same intent.
        if (savedInstanceState == null) takeTap(intent)
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        takeTap(intent)
    }

    override fun onDestroy() {
        finishSms(null, "Aplikacja zamknięta.")
        super.onDestroy()
    }

    private fun onCall(call: MethodCall, result: MethodChannel.Result) {
        when (call.method) {
            "listen" -> {
                listening = true
                val taps = waitingTaps.toList()
                waitingTaps.clear()
                taps.forEach { send("pushTap", it) }
                result.success(null)
            }
            "legacyPreferences" -> {
                val legacy = getSharedPreferences("CapacitorStorage", MODE_PRIVATE)
                result.success(legacy.all.filter { (key, value) ->
                    (key == "grafikomat.session" && value is String) ||
                        (key.startsWith("grafikomat.push-off.") && value == "1")
                })
            }
            "removeLegacyPreference" -> {
                val key = call.arguments as? String
                if (key == "grafikomat.session" || key?.startsWith("grafikomat.push-off.") == true) {
                    result.success(getSharedPreferences("CapacitorStorage", MODE_PRIVATE).edit().remove(key).commit())
                } else {
                    result.success(false)
                }
            }
            "pushAvailable" -> result.success(pushAvailable())
            "pushPermission" -> result.success(permissionState())
            "askPushPermission" -> askPermission(result)
            "registerForPush" -> registerForPush(result)
            "unregisterFromPush" -> unregisterFromPush(result)
            "clearDelivered" -> {
                NotificationManagerCompat.from(this).cancelAll()
                result.success(null)
            }
            "openNotificationSettings" -> {
                openNotificationSettings()
                result.success(null)
            }
            "openWebsite" -> result.success(openWebsite(call.arguments as? String))
            "waitForSmsCode" -> waitForSmsCode(result)
            "stopSmsCode" -> {
                finishSms(null, "Wpisano kod.")
                result.success(null)
            }
            else -> result.notImplemented()
        }
    }

    private fun send(method: String, arguments: Any?) {
        channel?.invokeMethod(method, arguments)
    }

    // Push notifications

    /** The build has the Firebase file of the project (docs/mobile.md); without it there is no push at all. */
    private fun pushAvailable(): Boolean = FirebaseApp.getApps(this).isNotEmpty()

    /** A notification the person tapped: the system's (app closed) and ours (app open) carry the same extras. */
    private fun takeTap(intent: Intent?) {
        if (intent == null || intent.flags and Intent.FLAG_ACTIVITY_LAUNCHED_FROM_HISTORY != 0) return
        val extras = intent.extras ?: return
        val path = extras.getString(EXTRA_PATH) ?: return
        val tap = mapOf(
            "id" to (extras.getString(EXTRA_NOTIFICATION_ID) ?: extras.getString("google.message_id")),
            "data" to mapOf(
                "path" to path,
                "company_id" to extras.getString(EXTRA_COMPANY_ID),
                "recipient_id" to extras.getString("recipient_id"),
            ),
        )
        // Opened once, also if the activity is made again from this intent.
        intent.removeExtra(EXTRA_PATH)
        if (listening) send("pushTap", tap) else waitingTaps.add(tap)
    }

    private fun notificationsAllowed(): Boolean = NotificationManagerCompat.from(this).areNotificationsEnabled()

    private fun channelBlocked(): Boolean = Build.VERSION.SDK_INT >= Build.VERSION_CODES.O &&
        getSystemService(NotificationManager::class.java).getNotificationChannel(PUSH_CHANNEL)?.importance ==
            NotificationManager.IMPORTANCE_NONE

    /** "granted", "denied" (refused, or switched off in the settings) or "notAsked" (Android may ask). */
    private fun permissionState(): String {
        if (notificationsAllowed()) return if (channelBlocked()) "denied" else "granted"
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU &&
            ContextCompat.checkSelfPermission(this, Manifest.permission.POST_NOTIFICATIONS) !=
            PackageManager.PERMISSION_GRANTED &&
            (!askedBefore() || shouldShowRequestPermissionRationale(Manifest.permission.POST_NOTIFICATIONS))
        ) {
            return "notAsked"
        }
        return "denied"
    }

    private fun askedBefore(): Boolean = getPreferences(MODE_PRIVATE).getBoolean(ASKED, false)

    private fun askPermission(result: MethodChannel.Result) {
        if (permissionResult != null || permissionState() != "notAsked") {
            result.success(permissionState())
            return
        }
        permissionResult = result
        getPreferences(MODE_PRIVATE).edit().putBoolean(ASKED, true).apply()
        ActivityCompat.requestPermissions(this, arrayOf(Manifest.permission.POST_NOTIFICATIONS), REQUEST_NOTIFICATIONS)
    }

    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<out String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode != REQUEST_NOTIFICATIONS) return
        val result = permissionResult ?: return
        permissionResult = null
        // Right after the answer: allowed or not, never a second question at once.
        result.success(if (notificationsAllowed() && !channelBlocked()) "granted" else "denied")
    }

    private fun registerForPush(result: MethodChannel.Result) {
        if (!pushAvailable()) {
            result.error("unavailable", "Ta wersja aplikacji nie ma powiadomień push.", null)
            return
        }
        createChannel(this)
        val messaging = FirebaseMessaging.getInstance()
        messaging.isAutoInitEnabled = true
        messaging.token.addOnCompleteListener { task ->
            val token = if (task.isSuccessful) task.result else null
            if (token.isNullOrEmpty()) send("pushTokenFailed", null) else send("pushToken", token)
        }
        result.success(null)
    }

    private fun unregisterFromPush(result: MethodChannel.Result) {
        if (!pushAvailable()) {
            result.success(null)
            return
        }
        val messaging = FirebaseMessaging.getInstance()
        messaging.isAutoInitEnabled = false
        messaging.deleteToken().addOnCompleteListener { result.success(null) }
    }

    private fun openNotificationSettings() {
        val intent = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O && notificationsAllowed() && channelBlocked()) {
            Intent(Settings.ACTION_CHANNEL_NOTIFICATION_SETTINGS)
                .putExtra(Settings.EXTRA_APP_PACKAGE, packageName)
                .putExtra(Settings.EXTRA_CHANNEL_ID, PUSH_CHANNEL)
        } else if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(Settings.EXTRA_APP_PACKAGE, packageName)
        } else {
            Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", packageName, null))
        }
        try {
            startActivity(intent)
        } catch (_: ActivityNotFoundException) {
            // A phone without that screen: the sentence on "Powiadomienia" still says what to do.
        }
    }

    /** A page of Grafikomat's website in the phone's browser (the manager's screens the app does not have). */
    private fun openWebsite(address: String?): Boolean {
        val uri = address?.let(Uri::parse) ?: return false
        if (uri.scheme != "https" && uri.scheme != "http") return false
        return try {
            startActivity(Intent(Intent.ACTION_VIEW, uri).addCategory(Intent.CATEGORY_BROWSABLE))
            true
        } catch (_: ActivityNotFoundException) {
            false
        }
    }

    /** A new token from Firebase (PushMessagingService): the app sends it to the server. */
    fun tokenChanged(token: String) = send("pushToken", token)

    /** A notification came while the app is open (PushMessagingService showed it): the screens read again. */
    fun pushReceived() {
        if (listening) send("pushReceived", null)
    }

    // The login code from an SMS

    private val smsReceiver = object : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) {
            if (intent.action != SmsRetriever.SMS_RETRIEVED_ACTION || smsResult == null) return
            val extras = intent.extras
            val status = extras?.let { BundleCompat.getParcelable(it, SmsRetriever.EXTRA_STATUS, Status::class.java) }
            if (extras == null || status == null || status.statusCode != CommonStatusCodes.SUCCESS) {
                finishSms(null, "Nie przyszedł SMS z kodem.")
                return
            }
            val consent = BundleCompat.getParcelable(extras, SmsRetriever.EXTRA_CONSENT_INTENT, Intent::class.java)
            // Only Google Play services' own consent screen, never another app's activity (intent redirection).
            val target = consent?.resolveActivity(packageManager)
            if (consent == null || target == null || target.packageName != PLAY_SERVICES) {
                finishSms(null, "Nie można odczytać SMS-a.")
                return
            }
            consent.flags = consent.flags and
                (Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_GRANT_WRITE_URI_PERMISSION).inv()
            try {
                @Suppress("DEPRECATION")
                startActivityForResult(consent, REQUEST_SMS)
            } catch (_: ActivityNotFoundException) {
                finishSms(null, "Nie można odczytać SMS-a.")
            }
        }
    }

    private fun waitForSmsCode(result: MethodChannel.Result) {
        finishSms(null, "Czekamy na nowy SMS.")
        smsResult = result
        registerSmsReceiver()
        SmsRetriever.getClient(this)
            .startSmsUserConsent(null)
            .addOnFailureListener { finishSms(null, "Nie można czekać na SMS.", only = result) }
    }

    @Deprecated("The SMS consent screen answers here; FlutterActivity is not a ComponentActivity.")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        @Suppress("DEPRECATION")
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode != REQUEST_SMS) return
        if (resultCode != RESULT_OK || data == null) {
            finishSms(null, "Bez zgody na odczyt SMS-a.")
            return
        }
        val message = data.getStringExtra(SmsRetriever.EXTRA_SMS_MESSAGE).orEmpty()
        finishSms(CODE.find(message)?.groupValues?.get(1), "W SMS-ie nie ma kodu.")
    }

    /** Answer the waiting call with the code, or with the reason there is none; stop listening either way. */
    private fun finishSms(code: String?, reason: String, only: MethodChannel.Result? = null) {
        val result = smsResult ?: return
        if (only != null && only !== result) return
        smsResult = null
        unregisterSmsReceiver()
        if (code != null) result.success(code) else result.error("no_code", reason, null)
    }

    private fun registerSmsReceiver() {
        if (smsReceiverRegistered) return
        // Only Google Play services can send this broadcast (it holds SEND_PERMISSION).
        ContextCompat.registerReceiver(
            this,
            smsReceiver,
            IntentFilter(SmsRetriever.SMS_RETRIEVED_ACTION),
            SmsRetriever.SEND_PERMISSION,
            null,
            ContextCompat.RECEIVER_EXPORTED,
        )
        smsReceiverRegistered = true
    }

    private fun unregisterSmsReceiver() {
        if (!smsReceiverRegistered) return
        try {
            unregisterReceiver(smsReceiver)
        } catch (_: IllegalArgumentException) {
            // Already gone.
        }
        smsReceiverRegistered = false
    }

    companion object {
        const val CHANNEL = "pl.grafikomat.app/phone"

        /** The channel of the backend's notifications (`push.ANDROID_CHANNEL`). */
        const val PUSH_CHANNEL = "grafik"

        /** What the backend puts in a notification (`push.FcmSender.payload`, "data"). */
        const val EXTRA_PATH = "path"
        const val EXTRA_COMPANY_ID = "company_id"
        const val EXTRA_NOTIFICATION_ID = "notification_id"

        private const val ASKED = "grafikomat.push-asked"
        private const val REQUEST_NOTIFICATIONS = 4101
        private const val REQUEST_SMS = 4102
        private const val PLAY_SERVICES = "com.google.android.gms"
        private val CODE = Regex("(?<!\\d)(\\d{6})(?!\\d)")

        /** The open app, for PushMessagingService (it runs while the app is open too). */
        @Volatile
        var active: WeakReference<MainActivity> = WeakReference(null)

        /** "Grafik i zmiany" in the phone's settings; Android keeps the person's choices for it. */
        fun createChannel(context: Context) {
            if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) return
            val channel = NotificationChannel(PUSH_CHANNEL, "Grafik i zmiany", NotificationManager.IMPORTANCE_HIGH)
            channel.description = "Nowy grafik, oddane zmiany i decyzje kierownika"
            channel.lockscreenVisibility = Notification.VISIBILITY_PUBLIC
            context.getSystemService(NotificationManager::class.java).createNotificationChannel(channel)
        }
    }
}
