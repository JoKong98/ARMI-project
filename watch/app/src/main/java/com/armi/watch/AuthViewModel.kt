package com.armi.watch

import android.util.Log
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import com.armi.watch.data.ArmiRepository
import com.armi.watch.data.network.toUserMessage
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class AuthUiState(
    val isLoading: Boolean = false,
    val isLoggedIn: Boolean = false,
    val errorMessage: String? = null,
)

class AuthViewModel(
    private val repository: ArmiRepository,
) : ViewModel() {
    private val _uiState = MutableStateFlow(AuthUiState())
    val uiState: StateFlow<AuthUiState> = _uiState.asStateFlow()

    init {
        checkSavedToken()
    }

    fun login(loginId: String, password: String) {
        if (loginId.isBlank() || password.isBlank()) {
            _uiState.update { it.copy(errorMessage = "아이디와 비밀번호를 입력해 주세요.") }
            return
        }

        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, errorMessage = null) }

            runCatching {
                repository.login(loginId = loginId, password = password)
            }.onSuccess {
                _uiState.update {
                    it.copy(
                        isLoading = false,
                        isLoggedIn = true,
                        errorMessage = null,
                    )
                }
            }.onFailure { throwable ->
                Log.e(TAG_AUTH, "login failed", throwable)
                _uiState.update {
                    it.copy(
                        isLoading = false,
                        isLoggedIn = false,
                        errorMessage = throwable.toUserMessage(),
                    )
                }
            }
        }
    }

    fun checkSavedToken() {
        _uiState.update {
            it.copy(
                isLoggedIn = repository.hasSavedToken(),
                errorMessage = null,
            )
        }
    }

    fun logout(message: String? = null) {
        repository.clearSession()
        _uiState.value = AuthUiState(
            isLoading = false,
            isLoggedIn = false,
            errorMessage = message,
        )
    }

    companion object {
        private const val TAG_AUTH = "ARMI_WATCH_AUTH"
    }
}

class AuthViewModelFactory(
    private val repository: ArmiRepository,
) : ViewModelProvider.Factory {
    @Suppress("UNCHECKED_CAST")
    override fun <T : ViewModel> create(modelClass: Class<T>): T {
        return AuthViewModel(repository) as T
    }
}
