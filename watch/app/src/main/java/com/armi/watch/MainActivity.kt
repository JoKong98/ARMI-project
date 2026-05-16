package com.armi.watch

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.activity.viewModels
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.armi.watch.data.model.NurseCallItem
import com.armi.watch.data.model.STATUS_IN_PROGRESS
import com.armi.watch.ui.screen.LoginScreen
import com.armi.watch.ui.screen.NurseCallDetailScreen
import com.armi.watch.ui.screen.NurseCallListScreen
import com.armi.watch.ui.theme.ArmiWatchTheme

class MainActivity : ComponentActivity() {
    private val repository by lazy {
        (application as ArmiWatchApplication).repository
    }

    private val authViewModel: AuthViewModel by viewModels {
        AuthViewModelFactory(repository)
    }

    private val nurseCallViewModel: NurseCallViewModel by viewModels {
        NurseCallViewModelFactory(repository)
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            ArmiWatchTheme {
                val authUiState by authViewModel.uiState.collectAsStateWithLifecycle()
                val nurseCallUiState by nurseCallViewModel.uiState.collectAsStateWithLifecycle()
                val hapticFeedback = LocalHapticFeedback.current

                var selectedCallId by remember { mutableStateOf<Long?>(null) }
                var selectedCallSnapshot by remember { mutableStateOf<NurseCallItem?>(null) }

                val selectedCall = nurseCallUiState.calls.firstOrNull {
                    it.nurseCallId == selectedCallId
                } ?: selectedCallSnapshot

                BackHandler(enabled = authUiState.isLoggedIn && selectedCallId != null) {
                    selectedCallId = null
                    selectedCallSnapshot = null
                }

                LaunchedEffect(authUiState.isLoggedIn) {
                    if (authUiState.isLoggedIn) {
                        selectedCallId = null
                        selectedCallSnapshot = null
                        nurseCallViewModel.loadPendingCalls()
                    }
                }

                LaunchedEffect(nurseCallUiState.sessionExpired) {
                    if (nurseCallUiState.sessionExpired) {
                        selectedCallId = null
                        selectedCallSnapshot = null
                        nurseCallViewModel.clearSessionExpired()
                        authViewModel.logout("로그인 정보가 만료되었습니다.")
                    }
                }

                when {
                    !authUiState.isLoggedIn -> {
                        LoginScreen(
                            uiState = authUiState,
                            onLogin = { loginId, password ->
                                authViewModel.login(loginId, password)
                            },
                        )
                    }

                    selectedCall != null -> {
                        NurseCallDetailScreen(
                            call = selectedCall,
                            isUpdating = nurseCallUiState.isUpdating &&
                                nurseCallUiState.updatingCallId == selectedCall.nurseCallId,
                            errorMessage = nurseCallUiState.errorMessage,
                            onBack = {
                                selectedCallId = null
                                selectedCallSnapshot = null
                                nurseCallViewModel.clearError()
                            },
                            onUpdateStatus = { nurseCallId, status ->
                                nurseCallViewModel.updateStatus(nurseCallId, status) {
                                    hapticFeedback.performHapticFeedback(HapticFeedbackType.LongPress)
                                    selectedCallId = null
                                    selectedCallSnapshot = null
                                }
                            },
                        )
                    }

                    else -> {
                        NurseCallListScreen(
                            uiState = nurseCallUiState,
                            onSelectStatus = { status ->
                                when (status) {
                                    STATUS_IN_PROGRESS -> nurseCallViewModel.loadInProgressCalls()
                                    else -> nurseCallViewModel.loadPendingCalls()
                                }
                            },
                            onRefresh = { nurseCallViewModel.refresh() },
                            onCallClick = { call ->
                                selectedCallId = call.nurseCallId
                                selectedCallSnapshot = call
                                nurseCallViewModel.clearError()
                            },
                        )
                    }
                }
            }
        }
    }
}
