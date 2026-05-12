plugins {
    id("com.android.application")
    id("kotlin-android")
    // The Flutter Gradle Plugin must be applied after the Android and Kotlin Gradle plugins.
    id("dev.flutter.flutter-gradle-plugin")
}

android {
    namespace = "com.example.armi_tablet_ui"
    compileSdk = flutter.compileSdkVersion
    ndkVersion = flutter.ndkVersion

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    kotlinOptions {
        jvmTarget = JavaVersion.VERSION_17.toString()
    }

    defaultConfig {
        // TODO: Specify your own unique Application ID (https://developer.android.com/studio/build/application-id.html).
        applicationId = "com.example.armi_tablet_ui"
        // You can update the following values to match your application needs.
        // For more information, see: https://flutter.dev/to/review-gradle-config.
        minSdk = flutter.minSdkVersion
        targetSdk = flutter.targetSdkVersion
        versionCode = flutter.versionCode
        versionName = flutter.versionName
    }

    buildTypes {
        release {
            // TODO: Add your own signing config for the release build.
            // Signing with the debug keys for now, so `flutter run --release` works.
            signingConfig = signingConfigs.getByName("debug")
        }
    }

    // sherpa-onnx-static-link AAR 에 포함된 libsherpa-onnx-jni.so 와
    // Flutter 플러그인이 이미 패키징한 libonnxruntime.so 간 중복 충돌 방지.
    // static-link 변종은 onnxruntime 이 정적 링크되어 있으므로
    // libonnxruntime.so 를 포함하지 않아 실제로 충돌이 없지만,
    // 향후 안전을 위해 pickFirst 규칙을 명시한다.
    packaging {
        jniLibs {
            pickFirst("**/libonnxruntime.so")
        }
    }
}

dependencies {
    // sherpa-onnx Kotlin/JNI API — onnxruntime 정적 링크 변종 (libonnxruntime.so 미포함)
    // Flutter sherpa_onnx 플러그인의 libonnxruntime.so 와 충돌 없음.
    implementation(fileTree(mapOf("dir" to "libs", "include" to listOf("*.aar", "*.jar"))))
}

flutter {
    source = "../.."
}
