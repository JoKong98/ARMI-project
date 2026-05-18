package com.armi.watch

import android.app.Application
import android.util.Log
import com.armi.watch.data.ArmiRepository
import com.armi.watch.data.LocalMemoStore
import com.google.firebase.FirebaseApp

class ArmiWatchApplication : Application() {
    val repository: ArmiRepository by lazy {
        ArmiRepository.create(this)
    }

    val localMemoStore: LocalMemoStore by lazy {
        LocalMemoStore(this)
    }

    override fun onCreate() {
        super.onCreate()

        val firebaseApp = runCatching {
            FirebaseApp.initializeApp(this)
        }.onFailure { throwable ->
            Log.w(TAG_PUSH, "Firebase initialization failed", throwable)
        }.getOrNull()

        if (firebaseApp == null) {
            Log.w(TAG_PUSH, "Firebase is not configured. Add watch/app/google-services.json")
        } else {
            Log.d(TAG_PUSH, "Firebase initialized for app=${firebaseApp.name}")
        }
    }

    companion object {
        private const val TAG_PUSH = "ARMI_WATCH_PUSH"
    }
}
