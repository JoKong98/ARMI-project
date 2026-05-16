package com.armi.watch.ui.screen

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.wear.compose.foundation.lazy.ScalingLazyColumn
import androidx.wear.compose.foundation.lazy.rememberScalingLazyListState
import androidx.wear.compose.material.Card
import androidx.wear.compose.material.CardDefaults
import androidx.wear.compose.material.Chip
import androidx.wear.compose.material.ChipDefaults
import androidx.wear.compose.material.CircularProgressIndicator
import androidx.wear.compose.material.MaterialTheme
import androidx.wear.compose.material.PositionIndicator
import androidx.wear.compose.material.Scaffold
import androidx.wear.compose.material.Text
import androidx.wear.compose.material.TimeText
import androidx.wear.compose.material.Vignette
import androidx.wear.compose.material.VignettePosition
import com.armi.watch.AuthUiState
import com.armi.watch.ui.theme.LocalArmiWatchPalette

private const val DEFAULT_LOGIN_ID = "nurse01"
private const val DEFAULT_PASSWORD = "password"

@Composable
fun LoginScreen(
    uiState: AuthUiState,
    onLogin: (String, String) -> Unit,
) {
    var loginId by rememberSaveable { mutableStateOf(DEFAULT_LOGIN_ID) }
    var password by rememberSaveable { mutableStateOf(DEFAULT_PASSWORD) }
    val listState = rememberScalingLazyListState()
    val palette = LocalArmiWatchPalette.current

    Scaffold(
        modifier = Modifier
            .fillMaxSize()
            .background(palette.background),
        timeText = {
            TimeText(
                timeTextStyle = MaterialTheme.typography.caption1.copy(
                    color = palette.secondaryText,
                ),
            )
        },
        vignette = { Vignette(vignettePosition = VignettePosition.TopAndBottom) },
        positionIndicator = { PositionIndicator(scalingLazyListState = listState) },
    ) {
        ScalingLazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .background(palette.background)
                .padding(horizontal = 14.dp),
            state = listState,
            contentPadding = PaddingValues(top = 24.dp, bottom = 24.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            item {
                Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Text(
                        text = "ARMI Watch",
                        fontSize = 18.sp,
                        fontWeight = FontWeight.Bold,
                        color = palette.primaryText,
                    )
                    Text(
                        text = "의료진 로그인",
                        fontSize = 14.sp,
                        color = palette.secondaryText,
                    )
                }
            }

            item {
                WatchInputField(
                    value = loginId,
                    placeholder = "아이디",
                    onValueChange = { loginId = it },
                    keyboardOptions = KeyboardOptions(
                        keyboardType = KeyboardType.Text,
                        imeAction = ImeAction.Next,
                    ),
                )
            }

            item {
                WatchInputField(
                    value = password,
                    placeholder = "비밀번호",
                    onValueChange = { password = it },
                    keyboardOptions = KeyboardOptions(
                        keyboardType = KeyboardType.Password,
                        imeAction = ImeAction.Done,
                    ),
                    visualTransformation = PasswordVisualTransformation(),
                )
            }

            item {
                Chip(
                    modifier = Modifier.fillMaxWidth(),
                    enabled = !uiState.isLoading,
                    onClick = { onLogin(loginId, password) },
                    colors = ChipDefaults.primaryChipColors(
                        backgroundColor = palette.primaryAction,
                        contentColor = palette.primaryActionText,
                    ),
                    label = {
                        Text(
                            text = if (uiState.isLoading) "로그인 중..." else "로그인",
                            fontSize = 16.sp,
                            fontWeight = FontWeight.SemiBold,
                        )
                    },
                )
            }

            if (uiState.isLoading) {
                item {
                    Box(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(vertical = 8.dp),
                    ) {
                        CircularProgressIndicator(
                            modifier = Modifier.fillMaxWidth(),
                            indicatorColor = palette.primaryAction,
                        )
                    }
                }
            }

            uiState.errorMessage?.let { message ->
                item {
                    Card(
                        onClick = {},
                        backgroundPainter = CardDefaults.cardBackgroundPainter(
                            startBackgroundColor = palette.emergencySurface,
                            endBackgroundColor = palette.emergencySurface,
                        ),
                    ) {
                        Text(
                            text = message,
                            color = palette.emergencyText,
                            fontSize = 13.sp,
                            modifier = Modifier.padding(2.dp),
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun WatchInputField(
    value: String,
    placeholder: String,
    onValueChange: (String) -> Unit,
    keyboardOptions: KeyboardOptions,
    visualTransformation: VisualTransformation = VisualTransformation.None,
) {
    val palette = LocalArmiWatchPalette.current

    BasicTextField(
        value = value,
        onValueChange = onValueChange,
        modifier = Modifier.fillMaxWidth(),
        singleLine = true,
        textStyle = MaterialTheme.typography.body1.copy(
            color = palette.primaryText,
            fontSize = 15.sp,
        ),
        keyboardOptions = keyboardOptions,
        visualTransformation = visualTransformation,
        decorationBox = { innerTextField ->
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .background(
                        color = palette.surface,
                        shape = RoundedCornerShape(18.dp),
                    )
                    .padding(horizontal = 14.dp, vertical = 12.dp)
                    .heightIn(min = 44.dp),
            ) {
                if (value.isBlank()) {
                    Text(
                        text = placeholder,
                        color = palette.secondaryText,
                        fontSize = 14.sp,
                    )
                }
                innerTextField()
            }
        },
    )
}
