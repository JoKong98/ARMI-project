package com.armi.watch.ui.screen

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.wear.compose.foundation.lazy.ScalingLazyColumn
import androidx.wear.compose.foundation.lazy.rememberScalingLazyListState
import androidx.wear.compose.material.Card
import androidx.wear.compose.material.CardDefaults
import androidx.wear.compose.material.Chip
import androidx.wear.compose.material.ChipDefaults
import androidx.wear.compose.material.PositionIndicator
import androidx.wear.compose.material.Scaffold
import androidx.wear.compose.material.Text
import androidx.wear.compose.material.TimeText
import androidx.wear.compose.material.Vignette
import androidx.wear.compose.material.VignettePosition
import com.armi.watch.data.model.NurseCallItem
import com.armi.watch.data.model.STATUS_CANCELED
import com.armi.watch.data.model.STATUS_IN_PROGRESS
import com.armi.watch.data.model.STATUS_PENDING
import com.armi.watch.data.model.STATUS_RESOLVED
import com.armi.watch.data.model.formatCreatedAtForDetail
import com.armi.watch.data.model.locationLabel
import com.armi.watch.data.model.priorityLabel
import com.armi.watch.data.model.statusLabel

@Composable
fun NurseCallDetailScreen(
    call: NurseCallItem,
    isUpdating: Boolean,
    errorMessage: String?,
    onBack: () -> Unit,
    onUpdateStatus: (Long, String) -> Unit,
) {
    val listState = rememberScalingLazyListState()

    Scaffold(
        modifier = Modifier.fillMaxSize(),
        timeText = { TimeText() },
        vignette = { Vignette(vignettePosition = VignettePosition.TopAndBottom) },
        positionIndicator = { PositionIndicator(scalingLazyListState = listState) },
    ) {
        ScalingLazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .padding(horizontal = 12.dp),
            state = listState,
            contentPadding = PaddingValues(top = 24.dp, bottom = 24.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            item {
                Text(
                    text = call.priorityLabel(),
                    fontSize = 17.sp,
                    fontWeight = FontWeight.Bold,
                    color = if (call.priority == "EMERGENCY") Color(0xFFFFB4AB) else Color.White,
                )
            }

            item {
                Text(
                    text = "${call.patientName} 환자",
                    fontSize = 16.sp,
                    fontWeight = FontWeight.SemiBold,
                )
            }

            item {
                Card(
                    onClick = {},
                    backgroundPainter = CardDefaults.cardBackgroundPainter(
                        startBackgroundColor = Color(0xFF1D2939),
                        endBackgroundColor = Color(0xFF1D2939),
                    ),
                ) {
                    androidx.compose.foundation.layout.Column(
                        verticalArrangement = Arrangement.spacedBy(4.dp),
                    ) {
                        DetailRow(label = "위치", value = call.locationLabel())
                        DetailRow(label = "상태", value = call.nurseCallStatus.statusLabel())
                        DetailRow(label = "발생", value = formatCreatedAtForDetail(call.createdAt))
                    }
                }
            }

            errorMessage?.let { message ->
                item {
                    Card(
                        onClick = {},
                        backgroundPainter = CardDefaults.cardBackgroundPainter(
                            startBackgroundColor = Color(0xFF2A1A1A),
                            endBackgroundColor = Color(0xFF2A1A1A),
                        ),
                    ) {
                        Text(
                            text = message,
                            color = Color(0xFFFFB4AB),
                            fontSize = 13.sp,
                        )
                    }
                }
            }

            when (call.nurseCallStatus) {
                STATUS_PENDING -> {
                    item {
                        ActionChip(
                            text = if (isUpdating) "처리 중..." else "가는중",
                            enabled = !isUpdating,
                            onClick = { onUpdateStatus(call.nurseCallId, STATUS_IN_PROGRESS) },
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
                        )
                    }
                }

                STATUS_RESOLVED, STATUS_CANCELED -> {
                    item {
                        Card(
                            onClick = {},
                            backgroundPainter = CardDefaults.cardBackgroundPainter(
                                startBackgroundColor = Color(0xFF16281D),
                                endBackgroundColor = Color(0xFF16281D),
                            ),
                        ) {
                            Text(
                                text = if (call.nurseCallStatus == STATUS_RESOLVED) {
                                    "완료된 호출입니다."
                                } else {
                                    "취소된 호출입니다."
                                },
                                fontSize = 13.sp,
                                color = Color(0xFFB7F4C7),
                            )
                        }
                    }
                }
            }

            item {
                Chip(
                    modifier = Modifier.fillMaxWidth(),
                    onClick = onBack,
                    colors = ChipDefaults.secondaryChipColors(),
                    label = { Text(text = "뒤로가기", fontSize = 14.sp) },
                )
            }
        }
    }
}

@Composable
private fun DetailRow(label: String, value: String) {
    androidx.compose.foundation.layout.Column(
        modifier = Modifier.fillMaxWidth(),
    ) {
        Text(
            text = label,
            fontSize = 12.sp,
            color = Color(0xFF98A2B3),
        )
        Text(
            text = value,
            fontSize = 15.sp,
            fontWeight = FontWeight.Medium,
        )
    }
}

@Composable
private fun ActionChip(
    text: String,
    enabled: Boolean,
    primary: Boolean = true,
    onClick: () -> Unit,
) {
    Chip(
        modifier = Modifier.fillMaxWidth(),
        enabled = enabled,
        onClick = onClick,
        colors = if (primary) {
            ChipDefaults.primaryChipColors()
        } else {
            ChipDefaults.secondaryChipColors()
        },
        label = {
            Text(
                text = text,
                fontSize = 16.sp,
                fontWeight = FontWeight.SemiBold,
            )
        },
    )
}
