package pl.grafikomat.app

import android.app.PendingIntent
import android.content.Intent
import android.os.Handler
import android.os.Looper
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import com.google.firebase.messaging.FirebaseMessagingService
import com.google.firebase.messaging.RemoteMessage

/**
 * Firebase's messages for the app. While the app is closed the system shows a notification itself (with the icon,
 * colour and channel from AndroidManifest.xml) and a tap opens MainActivity with the message's data. While it is
 * open the message comes here: it is shown the same way (like on the iPhone), and the screens read their data again.
 */
class PushMessagingService : FirebaseMessagingService() {
    private val main = Handler(Looper.getMainLooper())

    override fun onNewToken(token: String) {
        main.post { MainActivity.active.get()?.tokenChanged(token) }
    }

    override fun onMessageReceived(message: RemoteMessage) {
        val notification = message.notification ?: return
        show(notification.title ?: "Grafikomat", notification.body.orEmpty(), message.data)
        main.post { MainActivity.active.get()?.pushReceived() }
    }

    private fun show(title: String, body: String, payload: Map<String, String>) {
        val manager = NotificationManagerCompat.from(this)
        if (!manager.areNotificationsEnabled()) return
        MainActivity.createChannel(this)
        val tap = Intent(this, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_CLEAR_TOP
            payload.forEach { (key, value) -> putExtra(key, value) }
        }
        // One notification per notification of the app (the backend's `tag`), so a repeat replaces it.
        val tag = payload[MainActivity.EXTRA_NOTIFICATION_ID]
        val opening = PendingIntent.getActivity(
            this,
            (tag ?: body).hashCode(),
            tap,
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT,
        )
        val shown = NotificationCompat.Builder(this, MainActivity.PUSH_CHANNEL)
            .setSmallIcon(R.drawable.ic_stat_grafikomat)
            .setColor(ContextCompat.getColor(this, R.color.grafikomat_accent))
            .setContentTitle(title)
            .setContentText(body)
            .setStyle(NotificationCompat.BigTextStyle().bigText(body))
            .setPriority(NotificationCompat.PRIORITY_HIGH)
            .setAutoCancel(true)
            .setContentIntent(opening)
            .build()
        try {
            manager.notify(tag, 0, shown)
        } catch (_: SecurityException) {
            // Notifications were switched off a moment ago.
        }
    }
}
