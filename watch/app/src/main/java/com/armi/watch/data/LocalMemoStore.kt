package com.armi.watch.data

import android.content.Context

class LocalMemoStore(context: Context) {
    private val prefs = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)

    fun getMemo(nurseCallId: Long): String? {
        return prefs.getString(memoKey(nurseCallId), null)?.takeIf { it.isNotBlank() }
    }

    fun saveMemo(nurseCallId: Long, memo: String) {
        // TODO: 백엔드 메모 API가 추가되면 로컬 저장 대신 서버 저장 구현으로 교체한다.
        prefs.edit()
            .putString(memoKey(nurseCallId), memo.trim())
            .apply()
    }

    private fun memoKey(nurseCallId: Long): String = "nurse_call_memo_$nurseCallId"

    companion object {
        private const val PREFS_NAME = "armi_watch_memos"
    }
}
