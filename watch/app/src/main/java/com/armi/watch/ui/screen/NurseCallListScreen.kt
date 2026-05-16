package com.armi.watch.ui.screen

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.wear.compose.foundation.lazy.ScalingLazyColumn
import androidx.wear.compose.foundation.lazy.rememberScalingLazyListState
import androidx.wear.compose.material.Button
import androidx.wear.compose.material.ButtonDefaults
import androidx.wear.compose.material.Card
import androidx.wear.compose.material.CardDefaults
import androidx.wear.compose.material.Chip
import androidx.wear.compose.material.ChipDefaults
import androidx.wear.compose.material.CircularProgressIndicator
import androidx.wear.compose.material.PositionIndicator
import androidx.wear.compose.material.Scaffold
import androidx.wear.compose.material.Text
import androidx.wear.compose.material.TimeText
import androidx.wear.compose.material.Vignette
import androidx.wear.compose.material.VignettePosition
import com.armi.watch.NurseCallUiState
import com.armi.watch.data.model.NurseCallItem
import com.armi.watch.data.model.PRIORITY_EMERGENCY
import com.armi.watch.data.model.STATUS_IN_PROGRESS
import com.armi.watch.data.model.STATUS_PENDING
import com.armi.watch.data.model.formatCreatedAtForList
import com.armi.watch.data.model.locationLabel
import com.armi.watch.data.model.priorityLabel
import com.armi.watch.data.model.statusLabel

@Composable
fun NurseCallListScreen(
    uiState: NurseCallUiState,
    onSelectStatus: (String) -> Unit,
    onRefresh: () -> Unit,
    onCallClick: (NurseCallItem) -> Unit,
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
                    text = "ARMI 호출",
                    fontSize = 18.sp,
                    fontWeight = FontWeight.Bold,
                )
            }

            item {
                Text(
                    text = "대기 ${uiState.summary?.pending ?: 0} · 처리중 ${uiState.summary?.inProgress ?: 0}",
                    fontSize = 13.sp,
                    color = Color(0xFFD0D5DD),
                )
            }

            item {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    StatusButton(
                        text = "대기",
                        selected = uiState.selectedStatus == STATUS_PENDING,
                        onClick = { onSelectStatus(STATUS_PENDING) },
                        modifier = Modifier.weight(1f),
                    )
                    StatusButton(
                        text = "처리중",
                        selected = uiState.selectedStatus == STATUS_IN_PROGRESS,
                        onClick = { onSelectStatus(STATUS_IN_PROGRESS) },
                        modifier = Modifier.weight(1f),
                    )
                }
            }

            item {
                Chip(
                    modifier = Modifier.fillMaxWidth(),
                    onClick = onRefresh,
                    colors = ChipDefaults.secondaryChipColors(),
                    label = { Text(text = "새로고침", fontSize = 14.sp) },
                )
            }

            if (uiState.isLoading && uiState.calls.isEmpty()) {
                item {
                    CircularProgressIndicator(modifier = Modifier.fillMaxWidth())
                }
                item {
                    Text(
                        text = "호출을 불러오는 중...",
                        fontSize = 14.sp,
                        color = Color(0xFFD0D5DD),
                    )
                }
            } else if (uiState.errorMessage != null && uiState.calls.isEmpty()) {
                item {
                    Card(
                        onClick = {},
                        backgroundPainter = CardDefaults.cardBackgroundPainter(
                            startBackgroundColor = Color(0xFF2A1A1A),
                            endBackgroundColor = Color(0xFF2A1A1A),
                        ),
                    ) {
                        Text(
                            text = uiState.errorMessage,
                            color = Color(0xFFFFB4AB),
                            fontSize = 13.sp,
                        )
                    }
                }
                item {
                    Chip(
                        modifier = Modifier.fillMaxWidth(),
                        onClick = onRefresh,
                        colors = ChipDefaults.primaryChipColors(),
                        label = { Text(text = "다시 시도", fontSize = 15.sp) },
                    )
                }
            } else if (uiState.calls.isEmpty()) {
                item {
                    Text(
                        text = "현재 호출 없음",
                        fontSize = 15.sp,
                        color = Color(0xFFD0D5DD),
                    )
                }
            } else {
                items(uiState.calls.size) { index ->
                    NurseCallCard(
                        item = uiState.calls[index],
                        onClick = { onCallClick(uiState.calls[index]) },
                    )
                }
            }
        }
    }
}

@Composable
private fun StatusButton(
    text: String,
    selected: Boolean,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Button(
        modifier = modifier.height(44.dp),
        onClick = onClick,
        shape = RoundedCornerShape(18.dp),
        colors = if (selected) {
            ButtonDefaults.primaryButtonColors()
        } else {
            ButtonDefaults.secondaryButtonColors()
        },
    ) {
        Text(
            text = text,
            fontSize = 13.sp,
            fontWeight = FontWeight.SemiBold,
        )
    }
}

@Composable
private fun NurseCallCard(
    item: NurseCallItem,
    onClick: () -> Unit,
) {
    val backgroundColor = if (item.priority == PRIORITY_EMERGENCY) {
        Color(0xFF3A1418)
    } else {
        Color(0xFF1D2939)
    }

    Card(
        onClick = onClick,
        backgroundPainter = CardDefaults.cardBackgroundPainter(
            startBackgroundColor = backgroundColor,
            endBackgroundColor = backgroundColor,
        ),
    ) {
        androidx.compose.foundation.layout.Column(
            verticalArrangement = Arrangement.spacedBy(2.dp),
            modifier = Modifier.padding(vertical = 2.dp),
        ) {
            Text(
                text = item.priorityLabel(),
                fontSize = 15.sp,
                fontWeight = FontWeight.Bold,
                color = if (item.priority == PRIORITY_EMERGENCY) Color(0xFFFFB4AB) else Color.White,
            )
            Text(
                text = item.locationLabel(),
                fontSize = 14.sp,
            )
            Text(
                text = "${item.patientName} 환자",
                fontSize = 14.sp,
            )
            Text(
                text = "${formatCreatedAtForList(item.createdAt)} · ${item.nurseCallStatus.statusLabel()}",
                fontSize = 12.sp,
                color = Color(0xFFD0D5DD),
            )
        }
    }
}
