package com.armi.watch.ui.screen

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.wear.compose.foundation.lazy.ScalingLazyColumn
import androidx.wear.compose.foundation.lazy.rememberScalingLazyListState
import androidx.wear.compose.material.Card
import androidx.wear.compose.material.CardDefaults
import androidx.wear.compose.material.Chip
import androidx.wear.compose.material.ChipDefaults
import androidx.wear.compose.material.MaterialTheme
import androidx.wear.compose.material.PositionIndicator
import androidx.wear.compose.material.Scaffold
import androidx.wear.compose.material.Text
import androidx.wear.compose.material.TimeText
import androidx.wear.compose.material.Vignette
import androidx.wear.compose.material.VignettePosition
import com.armi.watch.data.model.NurseCallItem
import com.armi.watch.data.model.PRIORITY_EMERGENCY
import com.armi.watch.data.model.PRIORITY_HIGH
import com.armi.watch.data.model.STATUS_IN_PROGRESS
import com.armi.watch.data.model.STATUS_PENDING
import com.armi.watch.data.model.STATUS_RESOLVED
import com.armi.watch.data.model.formatCreatedAtForDetail
import com.armi.watch.data.model.locationLabel
import com.armi.watch.data.model.priorityLabel
import com.armi.watch.data.model.statusLabel
import com.armi.watch.ui.theme.LocalArmiWatchPalette

@Composable
fun NurseCallDetailScreen(
    call: NurseCallItem,
    memoText: String?,
    memoErrorMessage: String?,
    isUpdating: Boolean,
    errorMessage: String?,
    onBack: () -> Unit,
    onUpdateStatus: (Long, String) -> Unit,
    onVoiceMemo: (Long) -> Unit,
) {
    val listState = rememberScalingLazyListState()
    val palette = LocalArmiWatchPalette.current
    val accentColor = when (call.priority) {
        PRIORITY_EMERGENCY -> palette.emergencyText
        PRIORITY_HIGH -> palette.highText
        else -> palette.primaryAction
    }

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
                .padding(horizontal = 12.dp),
            state = listState,
            contentPadding = PaddingValues(top = 24.dp, bottom = 24.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            item {
                Text(
                    text = call.priorityLabel(),
                    fontSize = 16.sp,
                    fontWeight = FontWeight.Bold,
                    color = accentColor,
                )
            }

            item {
                Text(
                    text = call.locationLabel(),
                    fontSize = 19.sp,
                    fontWeight = FontWeight.ExtraBold,
                    color = palette.primaryText,
                )
            }

            item {
                Text(
                    text = "${call.patientName} 환자",
                    fontSize = 15.sp,
                    fontWeight = FontWeight.SemiBold,
                    color = palette.primaryText,
                )
            }

            call.requestText?.takeIf { it.isNotBlank() }?.let { requestText ->
                item {
                    Card(
                        onClick = {},
                        backgroundPainter = CardDefaults.cardBackgroundPainter(
                            startBackgroundColor = palette.surface,
                            endBackgroundColor = palette.surface,
                        ),
                    ) {
                        Column(verticalArrangement = Arrangement.spacedBy(5.dp)) {
                            Text(
                                text = "요청",
                                fontSize = 12.sp,
                                color = palette.secondaryText,
                            )
                            Text(
                                text = requestText,
                                fontSize = 14.sp,
                                fontWeight = FontWeight.Medium,
                                color = palette.primaryText,
                            )
                        }
                    }
                }
            }

            item {
                Card(
                    onClick = {},
                    backgroundPainter = CardDefaults.cardBackgroundPainter(
                        startBackgroundColor = palette.surface,
                        endBackgroundColor = palette.surface,
                    ),
                ) {
                    Column(verticalArrangement = Arrangement.spacedBy(5.dp)) {
                        DetailRow(label = "상태", value = call.nurseCallStatus.statusLabel())
                        DetailRow(label = "발생", value = formatCreatedAtForDetail(call.createdAt))
                    }
                }
            }

            item {
                Card(
                    onClick = {},
                    backgroundPainter = CardDefaults.cardBackgroundPainter(
                        startBackgroundColor = palette.surface,
                        endBackgroundColor = palette.surface,
                    ),
                ) {
                    Column(verticalArrangement = Arrangement.spacedBy(5.dp)) {
                        Text(
                            text = "메모",
                            fontSize = 12.sp,
                            color = palette.secondaryText,
                        )
                        Text(
                            text = memoText ?: "아직 저장된 메모가 없습니다.",
                            fontSize = 14.sp,
                            fontWeight = FontWeight.Medium,
                            color = if (memoText.isNullOrBlank()) palette.secondaryText else palette.primaryText,
                        )
                    }
                }
            }

            memoErrorMessage?.let { message ->
                item {
                    ErrorCard(message = message)
                }
            }

            errorMessage?.let { message ->
                item {
                    ErrorCard(message = message)
                }
            }

            when (call.nurseCallStatus) {
                STATUS_PENDING -> {
                    item {
                        ActionChip(
                            text = if (isUpdating) "처리 중..." else "가는중",
                            enabled = !isUpdating,
                            onClick = { onUpdateStatus(call.nurseCallId, STATUS_IN_PROGRESS) },
                            primary = true,
                        )
                    }
                    item {
                        ActionChip(
                            text = if (isUpdating) "처리 중..." else "완료함",
                            enabled = !isUpdating,
                            onClick = { onUpdateStatus(call.nurseCallId, STATUS_RESOLVED) },
                            primary = false,
                        )
                    }
                }

                STATUS_IN_PROGRESS -> {
                    item {
                        ActionChip(
                            text = if (isUpdating) "처리 중..." else "완료함",
                            enabled = !isUpdating,
                            onClick = { onUpdateStatus(call.nurseCallId, STATUS_RESOLVED) },
                            primary = true,
                        )
                    }
                }
            }

            item {
                ActionChip(
                    text = "음성 메모",
                    enabled = !isUpdating,
                    onClick = { onVoiceMemo(call.nurseCallId) },
                    primary = false,
                )
            }

            item {
                Chip(
                    modifier = Modifier.fillMaxWidth(),
                    onClick = onBack,
                    colors = ChipDefaults.secondaryChipColors(
                        backgroundColor = palette.surface,
                        contentColor = palette.primaryText,
                    ),
                    label = { Text(text = "뒤로가기", fontSize = 14.sp) },
                )
            }
        }
    }
}

@Composable
private fun DetailRow(label: String, value: String) {
    val palette = LocalArmiWatchPalette.current

    Column(
        modifier = Modifier.fillMaxWidth(),
    ) {
        Text(
            text = label,
            fontSize = 12.sp,
            color = palette.secondaryText,
        )
        Text(
            text = value,
            fontSize = 15.sp,
            fontWeight = FontWeight.Medium,
            color = palette.primaryText,
        )
    }
}

@Composable
private fun ErrorCard(message: String) {
    val palette = LocalArmiWatchPalette.current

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
        )
    }
}

@Composable
private fun ActionChip(
    text: String,
    enabled: Boolean,
    primary: Boolean,
    onClick: () -> Unit,
) {
    val palette = LocalArmiWatchPalette.current

    Chip(
        modifier = Modifier.fillMaxWidth(),
        enabled = enabled,
        onClick = onClick,
        colors = if (primary) {
            ChipDefaults.primaryChipColors(
                backgroundColor = palette.primaryAction,
                contentColor = palette.primaryActionText,
            )
        } else {
            ChipDefaults.secondaryChipColors(
                backgroundColor = palette.surface,
                contentColor = palette.primaryText,
            )
        },
        shape = RoundedCornerShape(22.dp),
        label = {
            Text(
                text = text,
                fontSize = 16.sp,
                fontWeight = FontWeight.SemiBold,
            )
        },
    )
}
