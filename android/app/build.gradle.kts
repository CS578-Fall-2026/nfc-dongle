plugins {
    id("com.android.application")
}

android {
    namespace = "org.nextcolor.nfcdongle"
    compileSdk = 34

    defaultConfig {
        applicationId = "org.nextcolor.nfcdongle"
        minSdk = 21
        targetSdk = 34
        versionCode = 1
        versionName = "0.1.0"
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"))
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}
