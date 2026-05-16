package com.armi.watch

import android.util.Log
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import com.armi.watch.data.ArmiRepository
import com.armi.watch.data.LocalMemoStore
import com.armi.watch.data.model.NurseCallItem
import com.armi.watch.data.model.NurseCallListResponse
import com.armi.watch.data.model.NurseCallSummary
import com.armi.watch.data.model.PRIORITY_EMERGENCY
import com.armi.watch.data.model.STATUS_IN_PROGRESS
import com.armi.watch.data.model.STATUS_PENDING
import com.armi.watch.data.model.STATUS_RESOLVED
import com.armi.watch.data.model.sortNurseCalls
import com.armi.watch.data.network.isConflict
import com.armi.watch.data.network.isUnauthorized
import com.armi.watch.data.network.toUserMessage
import kotlinx.coroutines.Job
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asSharedFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

data class NurseCallUiState(
    val isLoading: Boolean = false,
    val selectedStatus: String = STATUS_PENDING,
    val summary: NurseCallSummary? = null,
    val calls: List<NurseCallItem> = emptyList(),
    val errorMessage: String? = null,
    val isUpdating: Boolean = false,
    val updatingCallId: Long? = null,
    val sessionExpired: Boolean = false,
    val memoText: String? = null,
    val memoErrorMessage: String? = null,
)

sealed interface NurseCallEvent {
    data object NewPendingCall : NurseCallEvent
    data object NewEmergencyCall : NurseCallEvent
    data object ActionSuccess : NurseCallEvent
}

class NurseCallViewModel(
    private val repository: ArmiRepository,
    private val localMemoStore: LocalMemoStore,
) : ViewModel() {
    private val _uiState = MutableStateFlow(NurseCallUiState())
    val uiState: StateFlow<NurseCallUiState> = _uiState.asStateFlow()

    private val _events = MutableSharedFlow<NurseCallEvent>(extraBufferCapacity = 4)
    val events: SharedFlow<NurseCallEvent> = _events.asSharedFlow()

    private val requestMutex = Mutex()
    private var autoRefreshJob: Job? = null
    private var previousPendingIds: Set<Long>? = null

    fun loadPendingCalls() {
        launchLoad(status = STATUS_PENDING)
    }

    fun loadInProgressCalls() {
        launchLoad(status = STATUS_IN_PROGRESS)
    }

    fun refresh() {
        launchLoad(status = _uiState.value.selectedStatus, showLoading = false)
    }

    fun startAutoRefresh(forceRestart: Boolean = false) {
        if (forceRestart) {
            stopAutoRefresh()
        }
        if (autoRefreshJob?.isActive == true) {
            return
        }

        Log.d(TAG_REFRESH, "Auto refresh started: status=${_uiState.value.selectedStatus}")
        autoRefreshJob = viewModelScope.launch {
            runAutoRefreshLoop()
        }
    }

    fun stopAutoRefresh() {
        if (autoRefreshJob != null) {
            Log.d(TAG_REFRESH, "Auto refresh stopped")
        }
        autoRefreshJob?.cancel()
        autoRefreshJob = null
    }

    fun updateStatusFromDetail(
        nurseCallId: Long,
        targetStatus: String,
        currentCall: NurseCallItem,
        onStayDetail: (NurseCallItem) -> Unit,
        onBackToList: () -> Unit,
    ) {
        if (_uiState.value.isUpdating || requestMutex.isLocked) {
            return
        }

        viewModelScope.launch {
            requestMutex.withLock {
                Log.d(TAG_STATUS, "Update clicked: id=$nurseCallId target=$targetStatus")
                _uiState.update {
                    it.copy(
                        isUpdating = true,
                        updatingCallId = nurseCallId,
                        errorMessage = null,
                    )
                }

                try {
                    repository.updateCallStatus(
                        nurseCallId = nurseCallId,
                        status = targetStatus,
                    )

                    val updatedCall = _uiState.value.calls.firstOrNull {
                        it.nurseCallId == nurseCallId
                    }?.copy(nurseCallStatus = targetStatus)
                        ?: currentCall.copy(nurseCallStatus = targetStatus)

                    val refreshed = reloadCurrentStatusCalls()
                    applyResponse(status = _uiState.value.selectedStatus, response = refreshed)

                    Log.d(TAG_STATUS, "Update success: id=$nurseCallId status=$targetStatus")
                    _events.emit(NurseCallEvent.ActionSuccess)

                    if (targetStatus == STATUS_RESOLVED) {
                        onBackToList()
                    } else {
                        onStayDetail(updatedCall)
                    }
                } catch (throwable: Throwable) {
                    Log.e(TAG_STATUS, "Update failed", throwable)
                    if (throwable.isConflict()) {
                        _uiState.update {
                            it.copy(errorMessage = "이미 처리되었거나 변경할 수 없는 상태입니다.")
                        }
                        runCatching { reloadCurrentStatusCalls() }
                            .onSuccess { refreshed ->
                                applyResponse(status = _uiState.value.selectedStatus, response = refreshed)
                            }
                    } else {
                        handleFailure(throwable, resetUpdating = true)
                    }
                } finally {
                    _uiState.update {
                        it.copy(
                            isUpdating = false,
                            updatingCallId = null,
                        )
                    }
                }
            }
        }
    }

    fun loadMemo(nurseCallId: Long) {
        _uiState.update {
            it.copy(
                memoText = localMemoStore.getMemo(nurseCallId),
                memoErrorMessage = null,
            )
        }
    }

    fun saveMemo(nurseCallId: Long, memo: String) {
        localMemoStore.saveMemo(nurseCallId, memo)
        _uiState.update {
            it.copy(
                memoText = memo.trim(),
                memoErrorMessage = null,
            )
        }
    }

    fun setMemoError(message: String) {
        _uiState.update { it.copy(memoErrorMessage = message) }
    }

    fun clearMemoState() {
        _uiState.update {
            it.copy(
                memoText = null,
                memoErrorMessage = null,
            )
        }
    }

    fun clearError() {
        _uiState.update { it.copy(errorMessage = null) }
    }

    fun clearSessionExpired() {
        _uiState.update { it.copy(sessionExpired = false) }
    }

    override fun onCleared() {
        stopAutoRefresh()
        super.onCleared()
    }

    private fun launchLoad(
        status: String,
        showLoading: Boolean = true,
    ) {
        viewModelScope.launch {
            if (requestMutex.isLocked) {
                return@launch
            }
            requestMutex.withLock {
                loadCalls(status = status, showLoading = showLoading)
            }
        }
    }

    private suspend fun runAutoRefreshLoop() {
        // TODO: 화면이 꺼진 상태까지 즉시 알림하려면 polling 대신 FCM 중심 구조로 전환해야 한다.
        while (currentCoroutineContext().isActive) {
            delay(currentRefreshIntervalMillis())
            if (requestMutex.isLocked || _uiState.value.isUpdating) {
                continue
            }
            Log.d(TAG_REFRESH, "Polling tick: status=${_uiState.value.selectedStatus}")
            requestMutex.withLock {
                loadCalls(
                    status = _uiState.value.selectedStatus,
                    showLoading = false,
                )
            }
        }
    }

    private suspend fun loadCalls(
        status: String,
        showLoading: Boolean,
    ) {
        _uiState.update {
            it.copy(
                isLoading = showLoading,
                selectedStatus = status,
                errorMessage = null,
            )
        }

        runCatching {
            when (status) {
                STATUS_IN_PROGRESS -> repository.getInProgressCalls()
                else -> repository.getPendingCalls()
            }
        }.onSuccess { response ->
            applyResponse(status = status, response = response)
        }.onFailure { throwable ->
            Log.e(TAG_REFRESH, "Polling failed", throwable)
            handleFailure(throwable, resetUpdating = false)
        }
    }

    private suspend fun reloadCurrentStatusCalls(): NurseCallListResponse {
        return when (_uiState.value.selectedStatus) {
            STATUS_IN_PROGRESS -> repository.getInProgressCalls()
            else -> repository.getPendingCalls()
        }
    }

    private suspend fun applyResponse(
        status: String,
        response: NurseCallListResponse,
    ) {
        val sortedCalls = sortNurseCalls(response.items)
        sortedCalls.forEach { call ->
            Log.d(
                TAG_CALL,
                "Loaded call id=${call.nurseCallId}, priority=${call.priority}, " +
                    "status=${call.nurseCallStatus}, requestText=${call.requestText}",
            )
        }

        if (status == STATUS_PENDING) {
            val currentPendingIds = response.items.mapTo(linkedSetOf()) { it.nurseCallId }
            val previousIds = previousPendingIds
            if (previousIds != null) {
                val newItems = response.items.filter { it.nurseCallId !in previousIds }
                if (newItems.isNotEmpty()) {
                    val hasEmergency = newItems.any { it.priority == PRIORITY_EMERGENCY }
                    _events.emit(
                        if (hasEmergency) {
                            NurseCallEvent.NewEmergencyCall
                        } else {
                            NurseCallEvent.NewPendingCall
                        },
                    )
                }
            }
            previousPendingIds = currentPendingIds
        } else {
            previousPendingIds = null
        }

        _uiState.update {
            it.copy(
                isLoading = false,
                selectedStatus = status,
                summary = response.summary,
                calls = sortedCalls,
                errorMessage = null,
            )
        }
    }

    private fun handleFailure(throwable: Throwable, resetUpdating: Boolean) {
        val unauthorized = throwable.isUnauthorized()
        if (unauthorized) {
            stopAutoRefresh()
        }
        _uiState.update {
            it.copy(
                isLoading = false,
                isUpdating = if (resetUpdating) false else it.isUpdating,
                updatingCallId = if (resetUpdating) null else it.updatingCallId,
                errorMessage = throwable.toUserMessage(),
                sessionExpired = unauthorized,
            )
        }
    }

    private fun currentRefreshIntervalMillis(): Long {
        return if (_uiState.value.selectedStatus == STATUS_IN_PROGRESS) {
            10_000L
        } else {
            5_000L
        }
    }

    companion object {
        private const val TAG_CALL = "ARMI_WATCH_CALL"
        private const val TAG_STATUS = "ARMI_WATCH_STATUS"
        private const val TAG_REFRESH = "ARMI_WATCH_REFRESH"
    }
}

class NurseCallViewModelFactory(
    private val repository: ArmiRepository,
    private val localMemoStore: LocalMemoStore,
) : ViewModelProvider.Factory {
    @Suppress("UNCHECKED_CAST")
    override fun <T : ViewModel> create(modelClass: Class<T>): T {
        return NurseCallViewModel(repository, localMemoStore) as T
    }
}
