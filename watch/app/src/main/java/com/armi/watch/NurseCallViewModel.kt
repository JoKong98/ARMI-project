package com.armi.watch

import android.util.Log
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import com.armi.watch.data.ArmiRepository
import com.armi.watch.data.model.NurseCallItem
import com.armi.watch.data.model.NurseCallSummary
import com.armi.watch.data.model.STATUS_IN_PROGRESS
import com.armi.watch.data.model.STATUS_PENDING
import com.armi.watch.data.model.sortNurseCalls
import com.armi.watch.data.network.isUnauthorized
import com.armi.watch.data.network.toUserMessage
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class NurseCallUiState(
    val isLoading: Boolean = false,
    val selectedStatus: String = STATUS_PENDING,
    val summary: NurseCallSummary? = null,
    val calls: List<NurseCallItem> = emptyList(),
    val errorMessage: String? = null,
    val isUpdating: Boolean = false,
    val updatingCallId: Long? = null,
    val sessionExpired: Boolean = false,
)

class NurseCallViewModel(
    private val repository: ArmiRepository,
) : ViewModel() {
    private val _uiState = MutableStateFlow(NurseCallUiState())
    val uiState: StateFlow<NurseCallUiState> = _uiState.asStateFlow()

    fun loadPendingCalls() {
        loadCalls(status = STATUS_PENDING)
    }

    fun loadInProgressCalls() {
        loadCalls(status = STATUS_IN_PROGRESS)
    }

    fun refresh() {
        loadCalls(status = _uiState.value.selectedStatus, showLoading = false)
    }

    fun updateStatus(
        nurseCallId: Long,
        status: String,
        onSuccess: () -> Unit = {},
    ) {
        if (_uiState.value.isUpdating) {
            return
        }

        viewModelScope.launch {
            _uiState.update {
                it.copy(
                    isUpdating = true,
                    updatingCallId = nurseCallId,
                    errorMessage = null,
                )
            }

            runCatching {
                repository.updateCallStatus(nurseCallId = nurseCallId, status = status)
                when (_uiState.value.selectedStatus) {
                    STATUS_IN_PROGRESS -> repository.getInProgressCalls()
                    else -> repository.getPendingCalls()
                }
            }.onSuccess { response ->
                _uiState.update {
                    it.copy(
                        isLoading = false,
                        isUpdating = false,
                        updatingCallId = null,
                        summary = response.summary,
                        calls = sortNurseCalls(response.items),
                        errorMessage = null,
                    )
                }
                onSuccess()
            }.onFailure { throwable ->
                Log.e(TAG_CALL, "status update failed", throwable)
                handleFailure(throwable, resetUpdating = true)
            }
        }
    }

    fun clearError() {
        _uiState.update { it.copy(errorMessage = null) }
    }

    fun clearSessionExpired() {
        _uiState.update { it.copy(sessionExpired = false) }
    }

    private fun loadCalls(status: String, showLoading: Boolean = true) {
        viewModelScope.launch {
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
                _uiState.update {
                    it.copy(
                        isLoading = false,
                        selectedStatus = status,
                        summary = response.summary,
                        calls = sortNurseCalls(response.items),
                        errorMessage = null,
                    )
                }
            }.onFailure { throwable ->
                Log.e(TAG_CALL, "call load failed", throwable)
                handleFailure(throwable, resetUpdating = false)
            }
        }
    }

    private fun handleFailure(throwable: Throwable, resetUpdating: Boolean) {
        val unauthorized = throwable.isUnauthorized()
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

    companion object {
        private const val TAG_CALL = "ARMI_WATCH_CALL"
    }
}

class NurseCallViewModelFactory(
    private val repository: ArmiRepository,
) : ViewModelProvider.Factory {
    @Suppress("UNCHECKED_CAST")
    override fun <T : ViewModel> create(modelClass: Class<T>): T {
        return NurseCallViewModel(repository) as T
    }
}
