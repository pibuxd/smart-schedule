import java.util.Properties

plugins {
    id("com.android.application")
    // The Flutter Gradle Plugin must be applied after the Android and Kotlin Gradle plugins.
    id("dev.flutter.flutter-gradle-plugin")
}

// Push needs the Firebase file of the project (docs/mobile.md, never committed). A build without it has no push:
// the app checks `FirebaseApp` before registering and hides the switch on "Powiadomienia". A release build (for the
// store) stops without it, unless GRAFIKOMAT_WITHOUT_PUSH=1 says that is meant.
val hasFirebase = file("google-services.json").exists()
if (hasFirebase) {
    apply(plugin = "com.google.gms.google-services")
}

// Release signing with the upload key (docs/mobile.md): android/key.properties (storeFile, storePassword, keyAlias,
// keyPassword), never committed, or the environment variables GRAFIKOMAT_KEYSTORE_FILE, GRAFIKOMAT_KEYSTORE_PASSWORD,
// GRAFIKOMAT_KEY_ALIAS and GRAFIKOMAT_KEY_PASSWORD. Without them a release build is signed with the debug key, which
// is allowed only for explicitly requested local test builds.
val keyProperties = Properties().apply {
    val keyFile = rootProject.file("key.properties")
    if (keyFile.exists()) keyFile.inputStream().use { load(it) }
}
val signingEnv = mapOf(
    "storeFile" to "GRAFIKOMAT_KEYSTORE_FILE",
    "storePassword" to "GRAFIKOMAT_KEYSTORE_PASSWORD",
    "keyAlias" to "GRAFIKOMAT_KEY_ALIAS",
    "keyPassword" to "GRAFIKOMAT_KEY_PASSWORD",
)
fun signingValue(name: String): String? = keyProperties.getProperty(name) ?: System.getenv(signingEnv.getValue(name))
val canSignRelease = signingEnv.keys.all { !signingValue(it).isNullOrBlank() }
val localDebugSigning = System.getenv("GRAFIKOMAT_LOCAL_DEBUG_SIGNING") == "1"

android {
    namespace = "pl.grafikomat.app"
    compileSdk = flutter.compileSdkVersion
    ndkVersion = flutter.ndkVersion

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    defaultConfig {
        // The same id as the Capacitor app, so the store listing and its installs move over (docs/mobile.md).
        applicationId = "pl.grafikomat.app"
        minSdk = flutter.minSdkVersion
        targetSdk = flutter.targetSdkVersion
        // From `version:` in pubspec.yaml (1.0.0+1 = versionName 1.0.0, versionCode 1), or --build-name/--build-number.
        versionCode = flutter.versionCode
        versionName = flutter.versionName
    }

    signingConfigs {
        create("release") {
            if (canSignRelease) {
                storeFile = file(signingValue("storeFile")!!)
                storePassword = signingValue("storePassword")
                keyAlias = signingValue("keyAlias")
                keyPassword = signingValue("keyPassword")
            }
        }
    }

    buildTypes {
        release {
            signingConfig = signingConfigs.getByName(if (canSignRelease) "release" else "debug")
        }
    }
}

// A store build without push would install fine and never get a notification: stop before compiling instead.
tasks.matching { it.name == "preReleaseBuild" }.configureEach {
    doFirst {
        if (!hasFirebase && System.getenv("GRAFIKOMAT_WITHOUT_PUSH") != "1") {
            throw GradleException(
                "Brak android/app/google-services.json: wersja do sklepu nie dostawałaby powiadomień push " +
                    "(docs/mobile.md). Skopiuj plik z Firebase albo ustaw GRAFIKOMAT_WITHOUT_PUSH=1.",
            )
        }
        if (!canSignRelease && !localDebugSigning) {
            throw GradleException(
                "Brak kompletnych danych klucza przesyłania (docs/mobile.md). " +
                    "Tylko do testu lokalnego ustaw GRAFIKOMAT_LOCAL_DEBUG_SIGNING=1.",
            )
        }
    }
}

kotlin {
    compilerOptions {
        jvmTarget = org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17
    }
}

flutter {
    source = "../.."
}

dependencies {
    // Push notifications (MainActivity.kt, PushMessagingService.kt).
    implementation("com.google.firebase:firebase-messaging:26.0.2")
    // The login code from an SMS the person lets the app read (SMS User Consent API), never SMS permissions.
    implementation("com.google.android.gms:play-services-auth-api-phone:18.3.1")
    implementation("androidx.core:core-ktx:1.17.0")
}
