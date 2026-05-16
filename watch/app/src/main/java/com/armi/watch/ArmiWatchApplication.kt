package com.armi.watch

import android.app.Application
import com.armi.watch.data.ArmiRepository
import com.armi.watch.data.LocalMemoStore

class ArmiWatchApplication : Application() {
    val repository: ArmiRepository by lazy {
        ArmiRepository.create(this)
    }

    val localMemoStore: LocalMemoStore by lazy {
        LocalMemoStore(this)
    }
}
