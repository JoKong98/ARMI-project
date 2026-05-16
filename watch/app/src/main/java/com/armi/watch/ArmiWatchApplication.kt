package com.armi.watch

import android.app.Application
import com.armi.watch.data.ArmiRepository

class ArmiWatchApplication : Application() {
    val repository: ArmiRepository by lazy {
        ArmiRepository.create(this)
    }
}
