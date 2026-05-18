package com.armi.watch

import android.Manifest
import android.app.Activity
import android.content.ActivityNotFoundException
import android.content.Intent
import android.os.Build
import android.os.Bundle
import android.speech.RecognizerIntent
import android.util.Log
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.viewModels
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.core.content.ContextCompat
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.armi.watch.data.model.NurseCallItem
import com.armi.watch.data.model.STATUS_IN_PROGRESS
import com.armi.watch.push.PushNurseCall
import com.armi.watch.push.registerWatchPushToken
import com.armi.watch.ui.screen.LoginScreen
import com.armi.watch.ui.screen.NurseCallDetailScreen
import com.armi.watch.ui.screen.NurseCallListScreen
import com.armi.watch.ui.theme.ArmiWatchTheme
import com.armi.watch.util.WatchHaptics

class MainActivity : ComponentActivity() {
    private val repository by lazy {
        (application as ArmiWatchApplication).repository
    }

    private val localMemoStore by lazy {
        (application as ArmiWatchApplication).localMemoStore
    }

    private val authViewModel: AuthViewModel by viewModels {
        AuthViewModelFactory(repository)
    }

    private val nurseCallViewModel: NurseCallViewModel by viewModels {
        NurseCallViewModelFactory(repository, localMemoStore)
    }

    private var voiceMemoTargetId: Long? = null
    private var selectedCallId by mutableStateOf<Long?>(null)
    private var selectedCallSnapshot by mutableStateOf<NurseCallItem?>(null)
    private var pendingPushNavigation by mutableStateOf<PushNurseCall?>(null)

    private val voiceMemoLauncher =
        registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { result ->
            val nurseCallId = voiceMemoTargetId
            voiceMemoTargetId = null

            if (nurseCallId == null) {
                return@registerForActivityResult
            }

            if (result.resultCode != Activity.RESULT_OK) {
                nurseCallViewModel.setMemoError("음성 인식에 실패했습니다. 다시 시도해 주세요.")
                return@registerForActivityResult
            }

            val matches = result.data
                ?.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS)
                ?.map { it.trim() }
                ?.filter { it.isNotBlank() }
                .orEmpty()

            val memo = matches.firstOrNull()
            if (memo.isNullOrBlank()) {
                nurseCallViewModel.setMemoError("음성 인식에 실패했습니다. 다시 시도해 주세요.")
                return@registerForActivityResult
            }

            nurseCallViewModel.saveMemo(nurseCallId, memo)
            WatchHaptics.vibrateActionSuccess(this)
        }

    private val notificationPermissionLauncher =
        registerForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
            Log.d(TAG_PUSH, "Notification permission granted=$granted")
        }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        handleLaunchIntent(intent)

        setContent {
            ArmiWatchTheme {
                val authUiState by authViewModel.uiState.collectAsStateWithLifecycle()
                val nurseCallUiState by nurseCallViewModel.uiState.collectAsStateWithLifecycle()
                val lifecycleOwner = LocalLifecycleOwner.current

                val selectedCall = nurseCallUiState.calls.firstOrNull {
                    it.nurseCallId == selectedCallId
                } ?: selectedCallSnapshot
                val isListVisible = authUiState.isLoggedIn && selectedCall == null

                BackHandler(enabled = authUiState.isLoggedIn && selectedCallId != null) {
                    clearSelectedCall()
                    nurseCallViewModel.clearMemoState()
                }

                LaunchedEffect(authUiState.isLoggedIn) {
                    if (authUiState.isLoggedIn) {
                        nurseCallViewModel.loadPendingCalls()
                        requestNotificationPermissionIfNeeded()
                        registerWatchPushToken(applicationContext, repository)
                    } else {
                        clearSelectedCall()
                        pendingPushNavigation = null
                        nurseCallViewModel.stopAutoRefresh()
                        nurseCallViewModel.clearMemoState()
                    }
                }

                LaunchedEffect(authUiState.isLoggedIn, pendingPushNavigation) {
                    val pushCall = pendingPushNavigation ?: return@LaunchedEffect
                    if (!authUiState.isLoggedIn) {
                        return@LaunchedEffect
                    }

                    selectedCallId = pushCall.nurseCallId
                    selectedCallSnapshot = pushCall.toNurseCallItem()
                    nurseCallViewModel.clearError()
                    pendingPushNavigation = null
                }

                LaunchedEffect(selectedCallId) {
                    val currentSelectedCallId = selectedCallId
                    if (currentSelectedCallId == null) {
                        nurseCallViewModel.clearMemoState()
                    } else {
                        nurseCallViewModel.loadMemo(currentSelectedCallId)
                    }
                }

                LaunchedEffect(nurseCallUiState.sessionExpired) {
                    if (nurseCallUiState.sessionExpired) {
                        clearSelectedCall()
                        nurseCallViewModel.clearSessionExpired()
                        authViewModel.logout("로그인 정보가 만료되었습니다.")
                    }
                }

                LaunchedEffect(Unit) {
                    nurseCallViewModel.events.collect { event ->
                        when (event) {
                            NurseCallEvent.NewPendingCall -> WatchHaptics.vibrateNormalCall(this@MainActivity)
                            NurseCallEvent.NewEmergencyCall -> WatchHaptics.vibrateEmergencyCall(this@MainActivity)
                            NurseCallEvent.ActionSuccess -> WatchHaptics.vibrateActionSuccess(this@MainActivity)
                        }
                    }
                }

                LaunchedEffect(isListVisible, nurseCallUiState.selectedStatus) {
                    if (
                        isListVisible &&
                        lifecycleOwner.lifecycle.currentState.isAtLeast(Lifecycle.State.STARTED)
                    ) {
                        nurseCallViewModel.startAutoRefresh(forceRestart = true)
                    } else {
                        nurseCallViewModel.stopAutoRefresh()
                    }
                }

                DisposableEffect(lifecycleOwner, isListVisible) {
                    val observer = LifecycleEventObserver { _, event ->
                        if (!isListVisible) {
                            return@LifecycleEventObserver
                        }
                        when (event) {
                            Lifecycle.Event.ON_START -> nurseCallViewModel.startAutoRefresh(forceRestart = true)
                            Lifecycle.Event.ON_STOP -> nurseCallViewModel.stopAutoRefresh()
                            else -> Unit
                        }
                    }

                    lifecycleOwner.lifecycle.addObserver(observer)
                    onDispose {
                        lifecycleOwner.lifecycle.removeObserver(observer)
                        nurseCallViewModel.stopAutoRefresh()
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
                            memoText = nurseCallUiState.memoText,
                            memoErrorMessage = nurseCallUiState.memoErrorMessage,
                            isUpdating = nurseCallUiState.isUpdating &&
                                nurseCallUiState.updatingCallId == selectedCall.nurseCallId,
                            errorMessage = nurseCallUiState.errorMessage,
                            onBack = {
                                clearSelectedCall()
                                nurseCallViewModel.clearError()
                                nurseCallViewModel.clearMemoState()
                            },
                            onUpdateStatus = { nurseCallId, status ->
                                nurseCallViewModel.updateStatusFromDetail(
                                    nurseCallId = nurseCallId,
                                    targetStatus = status,
                                    currentCall = selectedCall,
                                    onStayDetail = { updatedCall ->
                                        selectedCallId = updatedCall.nurseCallId
                                        selectedCallSnapshot = updatedCall
                                        nurseCallViewModel.loadMemo(updatedCall.nurseCallId)
                                    },
                                    onBackToList = {
                                        clearSelectedCall()
                                        nurseCallViewModel.clearMemoState()
                                    },
                                )
                            },
                            onVoiceMemo = { nurseCallId ->
                                launchVoiceRecognizer(nurseCallId)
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
                            onCallClick = { call ->
                                selectedCallId = call.nurseCallId
                                selectedCallSnapshot = call.copy()
                                nurseCallViewModel.clearError()
                            },
                        )
                    }
                }
            }
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        handleLaunchIntent(intent)
    }

    private fun handleLaunchIntent(intent: Intent?) {
        pendingPushNavigation = PushNurseCall.fromIntent(intent)
    }

    private fun clearSelectedCall() {
        selectedCallId = null
        selectedCallSnapshot = null
    }

    private fun launchVoiceRecognizer(nurseCallId: Long) {
        voiceMemoTargetId = nurseCallId
        val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
            putExtra(RecognizerIntent.EXTRA_LANGUAGE, "ko-KR")
            putExtra(
                RecognizerIntent.EXTRA_LANGUAGE_MODEL,
                RecognizerIntent.LANGUAGE_MODEL_FREE_FORM,
            )
            putExtra(RecognizerIntent.EXTRA_PROMPT, "환자 메모를 말씀해 주세요")
        }

        try {
            voiceMemoLauncher.launch(intent)
        } catch (exception: ActivityNotFoundException) {
            Log.w(TAG_STATUS, "Voice memo launcher unavailable", exception)
            voiceMemoTargetId = null
            nurseCallViewModel.setMemoError("음성 인식 앱을 사용할 수 없습니다.")
        }
    }

    private fun requestNotificationPermissionIfNeeded() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            val granted = ContextCompat.checkSelfPermission(
                this,
                Manifest.permission.POST_NOTIFICATIONS,
            ) == android.content.pm.PackageManager.PERMISSION_GRANTED
            if (!granted) {
                notificationPermissionLauncher.launch(Manifest.permission.POST_NOTIFICATIONS)
            }
        }
    }

    companion object {
        private const val TAG_PUSH = "ARMI_WATCH_PUSH"
        private const val TAG_STATUS = "ARMI_WATCH_STATUS"
    }
}
